from __future__ import annotations

import argparse
import http.server
import json
import os
import re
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
EXPECTED_KEYS = ["id", "batch", "question_hash", "type", "category", "keywords", "question", "correct_answer", "explanation"]
PREFIX = "/chenjia-bank-quiz"
LIGHT_BG = "rgb(243, 239, 229)"
LIGHT_INK = "rgb(27, 26, 23)"
DARK_BG = "rgb(29, 30, 32)"
DARK_INK = "rgb(238, 237, 232)"

try:
    from pypdf import PdfReader
except Exception:
    PdfReader = None


def normalize(text: str) -> str:
    return "".join(ch.lower() for ch in unicodedata.normalize("NFKC", text) if ch.isalnum())


def row_hay(row: dict) -> str:
    return normalize(" ".join([row["question"], *row["correct_answer"], *row["keywords"]]))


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
        answers = row["correct_answer"]
        if len(answers) == 1:
            lines += [f"**答案：** {answers[0]}", ""]
        else:
            lines += ["**答案：**", ""]
            lines += [f"{i}. {answer}" for i, answer in enumerate(answers, 1)]
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIST), **kwargs)

    def translate_path(self, path: str) -> str:
        parsed = unquote(urlsplit(path).path)
        if parsed == PREFIX or parsed.startswith(PREFIX + "/"):
            parsed = "/" + parsed[len(PREFIX):].lstrip("/")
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
        viewport=viewport or {"width": 1440, "height": 1000},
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
          const btn = document.querySelector('[data-theme-toggle]');
          const light = document.querySelector('.theme-state--light');
          const dark = document.querySelector('.theme-state--dark');
          return {
            attr: root.getAttribute('data-theme'),
            bg: body.backgroundColor,
            ink: body.color,
            stored: localStorage.getItem('bankq-theme'),
            themeBtn: btn ? btn.getAttribute('aria-label') : '',
            lightVisible: light ? getComputedStyle(light).display !== 'none' : false,
            darkVisible: dark ? getComputedStyle(dark).display !== 'none' : false,
            lightText: light ? light.textContent.trim() : '',
            darkText: dark ? dark.textContent.trim() : '',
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
    expected_ids = [row["id"] for row in rows]
    ref_md = MD_REF.read_text(encoding="utf-8")
    runner = Runner()
    srv, base = start_server()
    try:
        with sync_playwright() as p:
            browser = launch(p)
            runner.section("根路径：加载与极简 DOM")
            ctx, page, logs, bad = open_page(browser)
            page.goto(base + "/", wait_until="networkidle")
            page.wait_for_selector(".card")
            page.wait_for_timeout(150)
            runner.check("加载全部题目", page.locator(".card").count() == total, page.locator(".card").count())
            runner.check("数据字段精确且无图片来源字段", all(list(row.keys()) == EXPECTED_KEYS for row in rows), list(rows[0].keys()))
            nums = page.locator(".card__num").all_inner_texts()
            runner.check("编号为 001 起的统一三位编号", nums == expected_ids, nums[:3])
            runner.check("编号范围 001~049", nums[0] == "001" and nums[-1] == "049", f"{nums[0]}~{nums[-1]}")
            page_text = page.locator("body").inner_text()
            runner.check("不渲染题型文字", not any(t in page_text for t in ["单选题", "多选题", "判断题"]))
            hidden_only_cats = sorted({r["category"] for r in rows if not any(normalize(r["category"]) in row_hay(x) for x in rows)})
            runner.check("不渲染隐藏分类名", all(cat not in page_text for cat in hidden_only_cats), hidden_only_cats)
            for sel in [".badge", ".card__cat", ".card__kw", ".card__exp", "details", ".segmented", ".chips", ".status__count", ".hints", ".foot"]:
                runner.check(f"不存在 {sel}", page.locator(sel).count() == 0)
            markup = page.content()
            runner.check("卡片无图片元素", page.locator(".card img").count() == 0)
            runner.check("全部卡片只含题号/题干/答案", page.locator(".card__q").count() == total and page.locator(".card__a").count() == total)
            runner.check("顶部 5 个操作按钮", page.locator(".topbar .actions .tool").count() == 5, page.locator(".topbar .actions .tool").count())
            runner.check("搜索框存在", page.locator('input[name="q"]').count() == 1)
            page.screenshot(path=str(out / "01-light-all.png"))

            runner.section("主题切换、首屏与持久化")
            t0 = computed_theme(page)
            runner.check("浅色初始属性与配色", t0["attr"] == "light" and t0["bg"] == LIGHT_BG and t0["ink"] == LIGHT_INK, t0)
            runner.check("浅色显示太阳/浅色状态", t0["lightVisible"] and not t0["darkVisible"] and "浅色" in t0["lightText"], t0)
            runner.check("主题按钮名称含当前/目标语义", "浅色" in t0["themeBtn"] and "深色" in t0["themeBtn"], t0["themeBtn"])
            page.locator("[data-theme-toggle]").click()
            page.wait_for_timeout(160)
            t1 = computed_theme(page)
            runner.check("点击后立即切为深色", t1["attr"] == "dark" and t1["bg"] == DARK_BG and t1["ink"] == DARK_INK, t1)
            runner.check("深色显示月亮/深色状态", t1["darkVisible"] and not t1["lightVisible"] and "深色" in t1["darkText"], t1)
            runner.check("深色选择写入 localStorage", t1["stored"] == "dark", t1["stored"])
            page.screenshot(path=str(out / "02-dark-all.png"))
            page.reload(wait_until="networkidle")
            page.wait_for_selector(".card")
            t2 = computed_theme(page)
            runner.check("刷新后保持深色", t2["attr"] == "dark" and t2["bg"] == DARK_BG and t2["stored"] == "dark", t2)
            page.locator("[data-theme-toggle]").click()
            page.wait_for_timeout(160)
            t3 = computed_theme(page)
            runner.check("再次点击切回浅色", t3["attr"] == "light" and t3["bg"] == LIGHT_BG and t3["stored"] == "light", t3)
            runner.check("根路径无 console/pageerror/404", not logs and not bad, f"{logs[:2]} {bad[:2]}")

            ctx2, page2, logs2, bad2 = open_page(browser, color_scheme="dark")
            page2.goto(base + "/", wait_until="domcontentloaded")
            early = page2.evaluate("document.documentElement.getAttribute('data-theme')")
            page2.wait_for_selector(".card")
            t4 = computed_theme(page2)
            runner.check("系统深色时首屏即为深色", early == "dark" and t4["attr"] == "dark" and t4["bg"] == DARK_BG, f"early={early} {t4}")
            page2.evaluate("localStorage.setItem('bankq-theme', 'light')")
            page2.reload(wait_until="domcontentloaded")
            early2 = page2.evaluate("document.documentElement.getAttribute('data-theme')")
            page2.wait_for_selector(".card")
            t5 = computed_theme(page2)
            runner.check("已保存浅色覆盖系统深色", early2 == "light" and t5["attr"] == "light" and t5["bg"] == LIGHT_BG, f"early={early2} {t5}")
            runner.check("系统深色场景无错误", not logs2 and not bad2, f"{logs2[:2]} {bad2[:2]}")
            ctx2.close()

            runner.section("搜索、高亮与清空")
            query = "风险 管理"
            expected = select_rows(rows, query)
            runner.check("多关键词组合有命中", 0 < len(expected) < total, len(expected))
            page.fill('input[name="q"]', query)
            page.wait_for_function("n => document.querySelectorAll('.card').length === n", arg=len(expected))
            got_nums = page.locator(".card__num").all_inner_texts()
            runner.check("页面结果与数据过滤一致", got_nums == [r["id"] for r in expected], got_nums[:4])
            runner.check("命中词有 mark 高亮", page.locator("mark").count() > 0, page.locator("mark").count())
            runner.check("搜索条件同步 URL", page.evaluate("new URLSearchParams(location.search).get('q')") == query, page.url)
            page.screenshot(path=str(out / "03-search.png"))

            page.fill('input[name="q"]', "贷款损失准备")
            expected_ans = select_rows(rows, "贷款损失准备")
            page.wait_for_function("n => document.querySelectorAll('.card').length === n", arg=len(expected_ans))
            runner.check("答案内容可被检索并高亮", len(expected_ans) >= 1 and page.locator(".card__a mark").count() >= 1, f"cards={len(expected_ans)} marks={page.locator('.card__a mark').count()}")
            page.fill('input[name="q"]', "国别 风险")
            page.wait_for_timeout(200)
            runner.check("清空按钮出现", page.locator('[aria-label="清空搜索"]').count() == 1)
            page.locator('[aria-label="清空搜索"]').click()
            page.wait_for_function("n => document.querySelectorAll('.card').length === n", arg=total)
            runner.check("一键清空恢复全部题目", page.locator('input[name="q"]').input_value() == "" and page.evaluate("location.search") == "", page.url)
            runner.check("清空后无高亮残留", page.locator("mark").count() == 0, page.locator("mark").count())

            hidden_term = None
            hay_all = [row_hay(r) for r in rows]
            for r in rows:
                token = normalize(r["explanation"])[:12]
                if len(token) >= 8 and not any(token in h for h in hay_all):
                    hidden_term = token
                    break
            if hidden_term is None:
                for cat in sorted({r["category"] for r in rows}):
                    token = normalize(cat)
                    if token and not any(token in h for h in hay_all):
                        hidden_term = token
                        break
            if hidden_term:
                page.fill('input[name="q"]', hidden_term)
                page.wait_for_timeout(250)
                runner.check("解析/分类等隐藏字段不参与搜索", page.locator(".card").count() == 0 and "没有匹配的题目" in page.locator("body").inner_text(), hidden_term)
                page.locator(".well .btn").click()
                page.wait_for_function("n => document.querySelectorAll('.card').length === n", arg=total)
                runner.check("无结果页可一键恢复", page.locator('input[name="q"]').input_value() == "", page.url)
            else:
                runner.check("隐藏字段检索探针", True, "数据中未找到仅存在于隐藏字段的独立词，跳过")

            runner.section("遮罩默背与逐题揭示")
            page.locator('[aria-label="切换遮罩默背"]').click()
            page.wait_for_function("n => document.querySelectorAll('.card__a--hidden').length === n", arg=total)
            runner.check("开启后全部答案遮罩", page.locator(".card__a--hidden").count() == total and page.locator("button.card__a").count() == total)
            blur = page.evaluate("getComputedStyle(document.querySelector('.card__a--hidden .card__a-text')).filter")
            runner.check("遮罩使用模糊效果", "blur" in blur, blur)
            runner.check("遮罩按钮 aria-pressed=true", page.locator('[aria-label="切换遮罩默背"]').get_attribute("aria-pressed") == "true")
            page.screenshot(path=str(out / "04-hidden.png"))
            page.locator("button.card__a").first.click()
            page.wait_for_timeout(160)
            runner.check("点击单题答案逐题揭示", page.locator(".card__a--hidden").count() == total - 1 and page.locator("div.card__a").count() == 1)
            page.screenshot(path=str(out / "05-hidden-revealed.png"))
            page.locator('[aria-label="切换遮罩默背"]').click()
            page.wait_for_timeout(150)
            runner.check("关闭遮罩后全部答案恢复", page.locator(".card__a--hidden").count() == 0)

            runner.section("导出 MD / PDF 与打印")
            md_all = out / "全部题目.md"
            name = download(page, "#export-md", md_all)
            runner.check("导出 MD 文件名正确", name == "银行职员考试题库.md", name)
            md_all_text = md_all.read_text(encoding="utf-8")
            runner.check("无搜索时导出全部且与构建产物逐字一致", md_all_text == ref_md, f"{len(md_all_text)} vs {len(ref_md)}")
            runner.check("导出 MD 仅含编号/题干/答案", all(l.startswith("## ") for l in md_all_text.splitlines() if l.startswith("## ")) and "**答案：**" in md_all_text and not any(k in md_all_text for k in ["题型", "分类", "解析"]))
            filtered_query = "国别 风险"
            filtered_rows = select_rows(rows, filtered_query)
            page.fill('input[name="q"]', filtered_query)
            page.wait_for_function("n => document.querySelectorAll('.card').length === n", arg=len(filtered_rows))
            md_filtered = out / "搜索结果.md"
            name = download(page, "#export-md", md_filtered)
            md_filtered_text = md_filtered.read_text(encoding="utf-8")
            runner.check("搜索状态下导出当前结果", name == "银行职员考试题库.md" and md_filtered_text == markdown_for(filtered_rows), f"ids={[r['id'] for r in filtered_rows]}")
            runner.check("搜索导出编号与页面一致", [l[3:] for l in md_filtered_text.splitlines() if l.startswith("## ")] == page.locator(".card__num").all_inner_texts())
            page.locator('[aria-label="清空搜索"]').click()
            page.wait_for_function("n => document.querySelectorAll('.card').length === n", arg=total)

            pdf_dl = out / "下载.pdf"
            name = download(page, "#export-pdf", pdf_dl)
            pdf_bytes = pdf_dl.read_bytes()
            runner.check("导出 PDF 文件名正确", name == "银行职员考试题库_A4.pdf", name)
            runner.check("导出 PDF 与静态副本逐字节一致", pdf_bytes == PDF_DIST.read_bytes() == PDF_REF.read_bytes(), f"{len(pdf_bytes)} bytes")
            runner.check("导出 PDF 是有效 PDF", pdf_bytes[:5] == b"%PDF-" and len(pdf_bytes) > 50000, f"{pdf_bytes[:8]!r} {len(pdf_bytes)}")
            typ = TYP_REF.read_text(encoding="utf-8")
            rows_in_typ = typ.count("\ntable.cell(align: left + top, breakable: false)")
            runner.check(
                "Typst 表格源每题一行且行不可拆分",
                rows_in_typ == total and typ.count("table.header(") == 1 and typ.count("qcell(") == total + 1 and typ.count("acell(") == total + 1,
                f"rows={rows_in_typ} qcell={typ.count('qcell(')} acell={typ.count('acell(')}",
            )
            if PdfReader is not None:
                reader = PdfReader(str(pdf_dl))
                pdf_text = "\n".join((pg.extract_text() or "") for pg in reader.pages)
                runner.check(
                    "PDF 紧凑表格、页码与题数",
                    2 <= len(reader.pages) <= 3 and "001" in pdf_text and "049" in pdf_text and "共" in pdf_text and all(h in pdf_text for h in ["编号", "题目", "正确答案"]),
                    f"pages={len(reader.pages)}",
                )
                runner.check("PDF 不含题型/分类/解析字段", not any(k in pdf_text for k in ["单选题", "多选题", "判断题", "解析"]))
            else:
                print("  NOTE  pypdf 未安装，跳过 PDF 文本深度校验（字节、Typst 源已校验）")

            page.evaluate("() => { window.__printCalls = 0; window.print = () => { window.__printCalls += 1; }; }")
            page.locator("#print-page").click()
            page.wait_for_timeout(120)
            print_count = page.evaluate("window.__printCalls")
            runner.check("打印按钮调用 window.print()", print_count == 1, print_count)
            page.locator("[data-theme-toggle]").click()
            page.wait_for_timeout(120)
            page.locator('[aria-label="切换遮罩默背"]').click()
            page.wait_for_timeout(120)
            page.emulate_media(media="print")
            page.wait_for_timeout(150)
            ps = page.evaluate(
                """() => {
                  const cs = getComputedStyle(document.body);
                  const top = getComputedStyle(document.querySelector('.topbar'));
                  const card = getComputedStyle(document.querySelector('.card'));
                  const hiddenText = document.querySelector('.card__a--hidden .card__a-text');
                  const ans = getComputedStyle(document.querySelector('.card__a'));
                  const mark = document.querySelector('mark');
                  return {
                    bg: cs.backgroundColor,
                    ink: cs.color,
                    topbar: top.display,
                    breakInside: card.breakInside,
                    filter: hiddenText ? getComputedStyle(hiddenText).filter : 'none',
                    ansBg: ans.backgroundColor,
                    markBg: mark ? getComputedStyle(mark).backgroundColor : 'transparent',
                  };
                }"""
            )
            runner.check("打印强制白底黑字", ps["bg"] == "rgb(255, 255, 255)" and ps["ink"] == "rgb(17, 17, 17)", ps)
            runner.check("打印隐藏顶栏/搜索/按钮", ps["topbar"] == "none" and not page.locator("#print-page").is_visible() and not page.locator('input[name="q"]').is_visible(), ps)
            runner.check("打印解除遮罩模糊", ps["filter"] == "none", ps["filter"])
            runner.check("打印不跨页截断且不铺色块", ps["breakInside"] == "avoid" and ps["ansBg"] == "rgb(255, 255, 255)", ps)
            page.screenshot(path=str(out / "06-print.png"))
            page.emulate_media(media="screen")
            page.wait_for_timeout(120)
            runner.check("交互场景无 console/pageerror/404", not logs and not bad, f"{logs[:2]} {bad[:2]}")
            ctx.close()

            runner.section("移动端布局")
            ctx3, page3, logs3, bad3 = open_page(browser, viewport={"width": 390, "height": 844})
            page3.goto(base + "/", wait_until="networkidle")
            page3.wait_for_selector(".card")
            page3.wait_for_timeout(150)
            overflow = page3.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            runner.check("390px 无横向溢出", overflow <= 1, overflow)
            runner.check("移动端按钮与卡片完整", page3.locator(".topbar .actions .tool").count() == 5 and page3.locator(".card").count() == total)
            page3.screenshot(path=str(out / "07-mobile.png"))
            runner.check("移动端无错误", not logs3 and not bad3, f"{logs3[:2]} {bad3[:2]}")
            ctx3.close()

            runner.section("GitHub Pages 子路径 /chenjia-bank-quiz/")
            ctx4, page4, logs4, bad4 = open_page(browser, color_scheme="dark")
            nested = base + PREFIX + "/"
            page4.goto(nested, wait_until="networkidle")
            page4.wait_for_selector(".card")
            page4.wait_for_timeout(150)
            runner.check("子路径加载全部题目", page4.locator(".card").count() == total, page4.url)
            t6 = computed_theme(page4)
            runner.check("子路径首屏深色与主题切换", t6["attr"] == "dark" and t6["bg"] == DARK_BG)
            page4.screenshot(path=str(out / "08-pages-dark.png"))
            page4.locator("[data-theme-toggle]").click()
            page4.wait_for_timeout(160)
            t7 = computed_theme(page4)
            runner.check("子路径主题即时切换", t7["attr"] == "light" and t7["bg"] == LIGHT_BG)
            page4.fill('input[name="q"]', filtered_query)
            page4.wait_for_function("n => document.querySelectorAll('.card').length === n", arg=len(filtered_rows))
            md_nested = out / "pages-search.md"
            name = download(page4, "#export-md", md_nested)
            runner.check("子路径导出 MD 可用且为当前结果", name == "银行职员考试题库.md" and md_nested.read_text(encoding="utf-8") == markdown_for(filtered_rows))
            page4.locator('[aria-label="清空搜索"]').click()
            page4.wait_for_function("n => document.querySelectorAll('.card').length === n", arg=total)
            pdf_nested = out / "pages.pdf"
            name = download(page4, "#export-pdf", pdf_nested)
            runner.check("子路径导出 PDF 可用", name == "银行职员考试题库_A4.pdf" and pdf_nested.read_bytes() == PDF_DIST.read_bytes())
            page4.evaluate("() => { window.__printCalls = 0; window.print = () => { window.__printCalls += 1; }; }")
            page4.locator("#print-page").click()
            page4.wait_for_timeout(120)
            nested_print_count = page4.evaluate("window.__printCalls")
            runner.check("子路径打印按钮可用", nested_print_count == 1, nested_print_count)
            runner.check("子路径无 console/pageerror/404", not logs4 and not bad4, f"{logs4[:3]} {bad4[:3]}")
            ctx4.close()
            browser.close()
    finally:
        srv.shutdown()
    print(f"\n截图输出：{out}")
    return runner.summary()


if __name__ == "__main__":
    sys.exit(main())
