from __future__ import annotations

import argparse
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "web" / "dist"
DATA = ROOT / "data" / "questions.json"
MD_REF = ROOT / "output" / "银行职员考试题库.md"
PDF_REF = ROOT / "output" / "银行职员考试题库_A4.pdf"
TYP_REF = ROOT / "output" / "银行职员考试题库_A4.typ"
PDF_DIST = DIST / "static" / "银行职员考试题库_A4.pdf"
EXPECTED_KEYS = [
    "id",
    "question_hash",
    "keywords",
    "question",
    "options",
    "correct_keys",
]
FORBIDDEN_UI_WORDS = ["曾误选", "移出错题", "标记错题", "仅看错题", "[错题]"]
PREFIX = "/chenjia-bank-quiz"
LIGHT_BG = "rgb(255, 255, 255)"
LIGHT_INK = "rgb(9, 9, 11)"
DARK_BG = "rgb(10, 10, 11)"
DARK_INK = "rgb(250, 250, 250)"

try:
    from pypdf import PdfReader
except Exception:
    PdfReader = None


def normalize(text: str) -> str:
    return "".join(ch.lower() for ch in unicodedata.normalize("NFKC", text) if ch.isalnum())


def row_hay(row: dict) -> str:
    opt_texts = [o["text"] for o in row["options"]]
    return normalize(" ".join([row["question"], *opt_texts, *row["keywords"]]))


def terms_of(query: str) -> list[str]:
    out = []
    for raw in query.split(" "):
        term = normalize(raw.strip())
        if term:
            out.append(term)
    return out


def select_rows(rows: list[dict], query: str) -> list[dict]:
    terms = terms_of(query)
    if not terms:
        return list(rows)
    return [row for row in rows if all(term in row_hay(row) for term in terms)]


def markdown_for(rows: list[dict]) -> str:
    lines = ["# 银行职员考试题库", ""]
    for row in rows:
        lines += [f"## {row['id']}", "", row["question"], ""]
        ck = set(row["correct_keys"])
        for opt in row["options"]:
            if opt["key"] in ck:
                lines.append(f"- **{opt['key']}. {opt['text']} ✅**")
            else:
                lines.append(f"- {opt['key']}. {opt['text']}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIST), **kwargs)

    def translate_path(self, path: str) -> str:
        parsed = unquote(urlsplit(path).path)
        if parsed == PREFIX or parsed.startswith(PREFIX + "/"):
            parsed = "/" + parsed[len(PREFIX) :].lstrip("/")
        return super().translate_path(parsed)

    def guess_type(self, path: str) -> str:
        ext = os.path.splitext(path)[1].lower()
        mime = {
            ".html": "text/html; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".json": "application/json; charset=utf-8",
            ".wasm": "application/wasm",
            ".pdf": "application/pdf",
            ".svg": "image/svg+xml",
            ".md": "text/markdown; charset=utf-8",
        }
        return mime.get(ext) or super().guess_type(path)

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, fmt: str, *args: object) -> None:
        pass


class Runner:
    def __init__(self) -> None:
        self.results: list[tuple[str, bool, str]] = []

    def check(self, name: str, ok: bool, detail: object = "") -> None:
        self.results.append((name, bool(ok), str(detail)))
        mark = "PASS" if ok else "FAIL"
        suffix = f"  [{detail}]" if detail and not ok else ""
        print(f"  {mark}  {name}{suffix}")

    def section(self, name: str) -> None:
        print(f"\n[{name}]")

    def summary(self) -> int:
        passed = sum(1 for _, ok, _ in self.results if ok)
        failed = [(name, detail) for name, ok, detail in self.results if not ok]
        print(f"\n结果：{passed}/{len(self.results)} 项通过")
        if failed:
            print("失败项：")
            for name, detail in failed:
                print(f"  - {name}: {detail}")
            return 1
        return 0


def start_server() -> tuple[http.server.ThreadingHTTPServer, str]:
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def launch(p):
    try:
        return p.chromium.launch(channel="chrome", headless=True)
    except Exception:
        return p.chromium.launch(headless=True)


def open_page(browser, *, color_scheme: str = "light", viewport: dict | None = None):
    ctx = browser.new_context(
        viewport=viewport or {"width": 1440, "height": 900},
        locale="zh-CN",
        accept_downloads=True,
        color_scheme=color_scheme,
    )
    page = ctx.new_page()
    logs: list[tuple[str, str]] = []
    bad: list[tuple[int, str]] = []
    page.on("console", lambda m: logs.append((m.type, m.text)) if m.type == "error" else None)
    page.on("pageerror", lambda e: logs.append(("pageerror", str(e))))
    page.on("response", lambda r: bad.append((r.status, r.url)) if r.status >= 400 else None)
    return ctx, page, logs, bad


def computed_theme(page) -> dict:
    return page.evaluate(
        """() => {
          const body = getComputedStyle(document.body);
          const root = document.documentElement;
          const card = document.querySelector('.bankq-card');
          const okOpt = document.querySelector('.bankq-opt--correct');
          const light = document.querySelector('.theme-state--light');
          const dark = document.querySelector('.theme-state--dark');
          return {
            attr: root.getAttribute('data-theme'),
            hasDarkClass: root.classList.contains('dark'),
            bg: body.backgroundColor,
            ink: body.color,
            cardBg: card ? getComputedStyle(card).backgroundColor : '',
            okBg: okOpt ? getComputedStyle(okOpt).backgroundColor : '',
            okColor: okOpt ? getComputedStyle(okOpt).color : '',
            stored: localStorage.getItem('bankq-theme'),
            lightVisible: light ? getComputedStyle(light).display !== 'none' : false,
            darkVisible: dark ? getComputedStyle(dark).display !== 'none' : false,
          };
        }"""
    )


def download(page, selector: str, target: Path) -> str:
    with page.expect_download() as info:
        page.locator(selector).click()
    item = info.value
    item.save_as(str(target))
    return item.suggested_filename


def main() -> int:
    ap = argparse.ArgumentParser(description="银行职员考试题库网页全链路验收")
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    out = Path(args.out) if args.out else Path(tempfile.gettempdir()) / "bankq-verify"
    if out.exists():
        shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    rows = json.loads(DATA.read_text(encoding="utf-8"))
    total = len(rows)
    expected_opts = sum(len(r["options"]) for r in rows)
    expected_correct = sum(len(r["correct_keys"]) for r in rows)
    expected_ids = [row["id"] for row in rows]
    ref_md = MD_REF.read_text(encoding="utf-8")
    runner = Runner()
    srv, base = start_server()
    try:
        with sync_playwright() as p:
            browser = launch(p)

            runner.section("根路径：6 字段数据、完整选项与零错题干扰")
            ctx, page, logs, bad = open_page(browser)
            page.goto(base + "/", wait_until="networkidle")
            page.wait_for_selector(".bankq-card")
            page.wait_for_timeout(180)
            runner.check("数据精确为 6 字段 schema 且不含错题字段", all(list(r.keys()) == EXPECTED_KEYS for r in rows), list(rows[0].keys()))
            runner.check("加载全部题目", page.locator(".bankq-card").count() == total, page.locator(".bankq-card").count())
            nums = page.locator(".bankq-num").all_inner_texts()
            runner.check("编号为 001~049 升序", nums == expected_ids, f"{nums[:3]}..{nums[-3:]}")
            runner.check("完整选项全部渲染", page.locator(".bankq-opt").count() == expected_opts, f"{page.locator('.bankq-opt').count()} vs {expected_opts}")
            runner.check("背题模式正确项绿标数准确", page.locator(".bankq-opt[data-state='correct']").count() == expected_correct)
            runner.check("背题模式干扰项无任何红色态", page.locator(".bankq-opt[data-state='wrong']").count() == 0 and page.locator(".bankq-opt--wrong").count() == 0)
            page_text = page.locator("body").inner_text()
            runner.check("页面不含错题相关字样", not any(w in page_text for w in FORBIDDEN_UI_WORDS), [w for w in FORBIDDEN_UI_WORDS if w in page_text])
            runner.check("不渲染题型徽章文字", not any(t in page_text for t in ["单选题", "多选题", "判断题"]))
            runner.check("无图片残留或预览入口", page.locator(".bankq-card img").count() == 0)
            runner.check("顶栏仅保留必要按钮", page.locator(".bankq-action").count() == 4 and page.locator("[data-mode-recite]").count() == 1 and page.locator("[data-mode-quiz]").count() == 1)
            runner.check("未写入 bankq-mistakes 存储", page.evaluate("localStorage.getItem('bankq-mistakes')") is None)
            page.screenshot(path=str(out / "01-light-recite.png"))

            runner.section("Tone UI 黑白模式切换与持久化")
            t0 = computed_theme(page)
            runner.check("浅色初始状态正确", t0["attr"] == "light" and not t0["hasDarkClass"] and t0["bg"] == LIGHT_BG and t0["ink"] == LIGHT_INK and t0["lightVisible"] and not t0["darkVisible"], t0)
            page.locator("[data-theme-toggle]").click()
            page.wait_for_timeout(160)
            t1 = computed_theme(page)
            runner.check("点击立即切为深色", t1["attr"] == "dark" and t1["hasDarkClass"] and t1["bg"] == DARK_BG and t1["ink"] == DARK_INK and t1["darkVisible"] and not t1["lightVisible"] and t1["stored"] == "dark", t1)
            runner.check("深浅色高亮色值有真实切换", t1["cardBg"] != t0["cardBg"] and t1["okBg"] != t0["okBg"] and t1["okColor"] != t0["okColor"], f"{t0['okColor']} -> {t1['okColor']}")
            page.screenshot(path=str(out / "02-dark-recite.png"))
            page.reload(wait_until="networkidle")
            page.wait_for_selector(".bankq-card")
            t2 = computed_theme(page)
            runner.check("刷新后保持深色", t2["attr"] == "dark" and t2["hasDarkClass"] and t2["bg"] == DARK_BG and t2["stored"] == "dark", t2)
            page.locator("[data-theme-toggle]").click()
            page.wait_for_timeout(160)
            t3 = computed_theme(page)
            runner.check("再次点击切回浅色", t3["attr"] == "light" and not t3["hasDarkClass"] and t3["bg"] == LIGHT_BG and t3["stored"] == "light", t3)

            ctx2, page2, logs2, bad2 = open_page(browser, color_scheme="dark")
            page2.goto(base + "/", wait_until="domcontentloaded")
            early = page2.evaluate("document.documentElement.getAttribute('data-theme')")
            page2.wait_for_selector(".bankq-card")
            t4 = computed_theme(page2)
            runner.check("系统深色首屏防闪烁", early == "dark" and t4["attr"] == "dark" and t4["bg"] == DARK_BG, f"early={early} {t4}")
            page2.evaluate("localStorage.setItem('bankq-theme', 'light')")
            page2.reload(wait_until="domcontentloaded")
            early2 = page2.evaluate("document.documentElement.getAttribute('data-theme')")
            page2.wait_for_selector(".bankq-card")
            t5 = computed_theme(page2)
            runner.check("已存浅色覆盖系统深色", early2 == "light" and t5["attr"] == "light" and t5["bg"] == LIGHT_BG, f"early={early2} {t5}")
            runner.check("系统深色场景无报错", not logs2 and not bad2, f"{logs2[:2]} {bad2[:2]}")
            ctx2.close()

            runner.section("全文搜索与选项高亮")
            combo_q = "国别 风险"
            combo_expected = select_rows(rows, combo_q)
            page.fill('input[name="q"]', combo_q)
            page.wait_for_function("n => document.querySelectorAll('.bankq-card').length === n", arg=len(combo_expected))
            runner.check("多关键词 AND 搜索结果准确", page.locator(".bankq-num").all_inner_texts() == [r["id"] for r in combo_expected])
            runner.check("搜索词同步 URL", "q=" in page.url, page.url)

            opt_query = "债券投资"
            opt_expected = select_rows(rows, opt_query)
            page.fill('input[name="q"]', opt_query)
            page.wait_for_function("n => document.querySelectorAll('.bankq-card').length === n", arg=len(opt_expected))
            runner.check("检索覆盖干扰选项并 mark 高亮", len(opt_expected) >= 1 and page.locator(".bankq-opt__text mark").count() >= 1, f"cards={len(opt_expected)} marks={page.locator('.bankq-opt__text mark').count()}")
            page.screenshot(path=str(out / "03-search-option-hit.png"))
            page.locator('[aria-label="清空搜索"]').click()
            page.wait_for_function("n => document.querySelectorAll('.bankq-card').length === n", arg=total)
            runner.check("清空搜索恢复全部题目且无残留高亮", page.locator("mark").count() == 0 and page.locator(".bankq-card").count() == total)

            runner.section("刷题模式、单/多选判分与重做")
            page.locator("[data-mode-quiz]").click()
            page.wait_for_timeout(150)
            runner.check("刷题模式隐藏正解高亮", page.locator(".bankq-opt[data-state='correct']").count() == 0 and page.locator(".bankq-opt[data-state='wrong']").count() == 0)
            page.screenshot(path=str(out / "04-quiz-idle.png"))

            single_q = next(r for r in rows if len(r["correct_keys"]) == 1)
            wrong_key = next(o["key"] for o in single_q["options"] if o["key"] not in single_q["correct_keys"])
            single_card = page.locator(f".bankq-card[data-qid='{single_q['id']}']")
            single_card.locator(f"button[data-opt-key='{wrong_key}']").click()
            page.wait_for_timeout(150)
            runner.check("单选题即点即判并临时红示误选与正解", single_card.locator(".bankq-opt[data-state='correct']").count() == 1 and single_card.locator(".bankq-opt[data-state='wrong']").count() == 1)
            runner.check("答错不写入本地错题本", page.evaluate("localStorage.getItem('bankq-mistakes')") is None)
            single_card.locator("button", has_text="重做").click()
            page.wait_for_timeout(120)
            runner.check("点击重做可清零该题作答状态", single_card.locator("button[data-opt-key]").count() == len(single_q["options"]))

            multi_q = next(r for r in rows if len(r["correct_keys"]) > 1)
            multi_card = page.locator(f".bankq-card[data-qid='{multi_q['id']}']")
            confirm_btn = multi_card.locator("button[data-confirm]")
            runner.check("多选题未选时确认按钮禁用", confirm_btn.is_disabled())
            for k in multi_q["correct_keys"]:
                multi_card.locator(f"button[data-opt-key='{k}']").click()
            page.wait_for_timeout(100)
            runner.check("多选题选中后确认按钮可点", not confirm_btn.is_disabled())
            confirm_btn.click()
            page.wait_for_timeout(150)
            runner.check("多选题确认判分全对变绿", multi_card.locator(".bankq-opt[data-state='correct']").count() == len(multi_q["correct_keys"]) and multi_card.locator(".bankq-opt[data-state='wrong']").count() == 0)
            page.screenshot(path=str(out / "05-quiz-graded.png"))
            page.locator("[data-mode-recite]").click()
            page.wait_for_timeout(120)

            runner.section("导出 MD / Typst PDF 与暗色模式打印")
            md_all = out / "全部题目.md"
            name = download(page, "#export-md", md_all)
            md_text = md_all.read_text(encoding="utf-8")
            runner.check("导出 MD 文件名与构建产物一致", name == "银行职员考试题库.md" and md_text == ref_md)
            runner.check("导出 MD 不含错题相关字样", not any(w in md_text for w in FORBIDDEN_UI_WORDS), [w for w in FORBIDDEN_UI_WORDS if w in md_text])

            page.fill('input[name="q"]', combo_q)
            page.wait_for_function("n => document.querySelectorAll('.bankq-card').length === n", arg=len(combo_expected))
            md_filtered = out / "搜索结果.md"
            name = download(page, "#export-md", md_filtered)
            runner.check("搜索状态下导出当前结果", name == "银行职员考试题库.md" and md_filtered.read_text(encoding="utf-8") == markdown_for(combo_expected))
            page.locator('[aria-label="清空搜索"]').click()
            page.wait_for_function("n => document.querySelectorAll('.bankq-card').length === n", arg=total)

            pdf_dl = out / "下载.pdf"
            name = download(page, "#export-pdf", pdf_dl)
            pdf_bytes = pdf_dl.read_bytes()
            runner.check("导出 PDF 文件名与静态副本逐字节一致", name == "银行职员考试题库_A4.pdf" and pdf_bytes == PDF_DIST.read_bytes() == PDF_REF.read_bytes() and pdf_bytes[:5] == b"%PDF-", f"{len(pdf_bytes)} bytes")
            typ_text = TYP_REF.read_text(encoding="utf-8")
            runner.check("Typst 源每题使用 breakable: false 且共 49 题", "breakable: false" in typ_text and typ_text.count("#qcard(") == total, f"qcards={typ_text.count('#qcard(')}")
            if PdfReader is not None:
                reader = PdfReader(str(pdf_dl))
                pdf_text = "\n".join((pg.extract_text() or "") for pg in reader.pages)
                runner.check(
                    "PDF 页数合理且含首尾题号与正确标注",
                    3 <= len(reader.pages) <= 4 and "001" in pdf_text and "049" in pdf_text and "【正确】" in pdf_text and "共" in pdf_text,
                    f"pages={len(reader.pages)}",
                )
                runner.check("PDF 不含错题相关字样", not any(w in pdf_text for w in FORBIDDEN_UI_WORDS), [w for w in FORBIDDEN_UI_WORDS if w in pdf_text])
            else:
                print("  NOTE  pypdf 未安装，跳过 pypdf 解析")

            page.locator("[data-theme-toggle]").click()
            page.wait_for_timeout(120)
            page.evaluate("() => { window.__printCalls = 0; window.print = () => { window.__printCalls += 1; }; }")
            page.locator("#print-page").click()
            page.wait_for_timeout(120)
            runner.check("打印按钮调用 window.print()", page.evaluate("window.__printCalls") == 1)
            page.emulate_media(media="print")
            page.wait_for_timeout(150)
            ps = page.evaluate(
                """() => {
                  const cs = getComputedStyle(document.body);
                  const header = getComputedStyle(document.querySelector('.bankq-header'));
                  const card = getComputedStyle(document.querySelector('.bankq-card'));
                  const okTag = getComputedStyle(document.querySelector('.bankq-print-tag'));
                  return { bg: cs.backgroundColor, ink: cs.color, header: header.display, breakInside: card.breakInside, okTag: okTag.display };
                }"""
            )
            runner.check("深色模式下打印仍强制白底黑字且隐藏顶栏", ps["bg"] == "rgb(255, 255, 255)" and ps["ink"] == "rgb(9, 9, 11)" and ps["header"] == "none" and ps["breakInside"] == "avoid" and ps["okTag"] != "none", ps)
            page.screenshot(path=str(out / "06-print.png"))
            page.emulate_media(media="screen")
            runner.check("根路径全部交互无 console/pageerror/404", not logs and not bad, f"{logs[:2]} {bad[:2]}")
            ctx.close()

            runner.section("移动端 390px 布局")
            ctx3, page3, logs3, bad3 = open_page(browser, viewport={"width": 390, "height": 844})
            page3.goto(base + "/", wait_until="networkidle")
            page3.wait_for_selector(".bankq-card")
            page3.wait_for_timeout(150)
            overflow = page3.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            input_fs = page3.evaluate("parseFloat(getComputedStyle(document.querySelector('input[name=\"q\"]')).fontSize)")
            runner.check("390px 无横向溢出", overflow <= 1, overflow)
            runner.check("移动端输入框字号 >= 16px 防缩放", input_fs >= 16.0, input_fs)
            page3.screenshot(path=str(out / "07-mobile.png"))
            runner.check("移动端无错误", not logs3 and not bad3, f"{logs3[:2]} {bad3[:2]}")
            ctx3.close()

            runner.section("GitHub Pages 子路径 /chenjia-bank-quiz/")
            ctx4, page4, logs4, bad4 = open_page(browser, color_scheme="dark")
            page4.goto(base + PREFIX + "/", wait_until="networkidle")
            page4.wait_for_selector(".bankq-card")
            page4.wait_for_timeout(150)
            runner.check("子路径加载全部 49 题", page4.locator(".bankq-card").count() == total)
            t6 = computed_theme(page4)
            page4.locator("[data-theme-toggle]").click()
            page4.wait_for_timeout(150)
            t7 = computed_theme(page4)
            runner.check("子路径深浅色切换生效", t6["attr"] == "dark" and t7["attr"] == "light" and t7["bg"] == LIGHT_BG)
            pdf_nested = out / "pages.pdf"
            name = download(page4, "#export-pdf", pdf_nested)
            runner.check("子路径导出 PDF 可用", name == "银行职员考试题库_A4.pdf" and pdf_nested.read_bytes() == PDF_DIST.read_bytes())
            runner.check("子路径无 console/pageerror/404", not logs4 and not bad4, f"{logs4[:2]} {bad4[:2]}")
            ctx4.close()
            browser.close()
    finally:
        srv.shutdown()
    print(f"\n截图输出：{out}")
    return runner.summary()


if __name__ == "__main__":
    sys.exit(main())
