# 银行职员考试题库（完整选项与错题强化版）

以 `data/questions.json` 为唯一权威数据源，由 `tool/` 下的 Blood 构建工具统一完成校验、增量合并、编号、哈希、隐私禁用词扫描以及 Markdown / Typst A4 PDF / 静态网页的生成编排；Python 只保留本地静态服务与 Playwright 验收。

## 产物

| 产物 | 位置 | 技术 |
|---|---|---|
| 题库网页（本地 / GitHub Pages / Cloudflare Pages） | `web/dist/` | Blood 0.0.30 + [blood-web](https://github.com/anomalyco/blood-web)（锁定 `aaac6b06`）+ Tone UI v1.3（`web/styles/tone-blood.css` 纯 CSS 双主题令牌） |
| Markdown 题单 | `output/银行职员考试题库.md` | Blood 生成（编号 + `[错题]`、题干、全部选项、`✅` / `❌（曾误选）`） |
| A4 完整题单 PDF | `output/银行职员考试题库_A4.pdf`（Typst 源 `output/银行职员考试题库_A4.typ`） | Blood 生成 `.typ` 后调用 Typst CLI（`typst compile`）；黑白打印友好，短选项双列网格，每题 `block(breakable: false)` 防跨页拆分，当前 49 题共 **3 页** |
| 网页用 PDF 副本 | `web/public/static/银行职员考试题库_A4.pdf`、`web/dist/static/银行职员考试题库_A4.pdf` | 由 Blood 构建流程同步复制 |
| Blood 构建工具 | 源码 `tool/`，可执行文件 `tool/target/bankq_tool.exe` | Blood 0.0.30 |

修改 `data/questions.json` 后重跑构建，以上文档、PDF 与网页同步更新。

## 网页功能

- **极简去噪**：顶栏仅保留标题、搜索框、`全部 / 仅看错题(N)`、`背题 / 刷题`、`导出 MD`、`导出 PDF`、`打印`、`浅色 / 深色`；卡片仅展示 `编号`、`错题` 角标（错题时）、`题干` 与 `全部完整选项`。不渲染题型徽章、分类标签、多余横幅或原图预览入口。
- **背题模式（默认）**：正确选项以柔和绿底 + 绿边 + 粗体 + 右侧 `✓` 突出；干扰项完整保留并以弱化浅灰辅助排除法记忆；原错题（`is_mistake: true`）或本地刷题新增错题在卡片右上角显示 `错题` 角标，原误选项轻标 `曾误选`。
- **刷题模式**：未作答前隐藏正解高亮、`错题` 角标、`曾误选` 与错题红框；单选/判断题即点即判，多选题选中后点「确认」判分；答错自动加入本地错题集（`localStorage` 键 `bankq-mistakes` 持久化），每题支持手动「标记错题 / 移出错题」与「重做」。
- **全文检索与筛选叠加**：空格分隔多个关键词（AND 匹配），检索覆盖**题干 + 全部选项文字 + 隐藏 `keywords`**，忽略大小写、全角/半角、标点与空白差异；命中词在题干与选项中以 `<mark>` 高亮。`Ctrl+K` / `Cmd+K` 聚焦搜索，`Esc` 清空；搜索词与筛选状态同步至网址 `?q=...&mistakes=1`。
- **三大导出与打印**：
  - **导出 MD**：按当前视图（含搜索与「仅看错题」筛选、本地错题状态）通过 `Blob` 动态生成并下载 `银行职员考试题库.md`，格式与 `output/银行职员考试题库.md` 一致。
  - **导出 PDF**：直接下载 `web/dist/static/银行职员考试题库_A4.pdf`（3 页 A4 黑白打印友好完整题单）。
  - **打印**：调用 `window.print()` 打印当前视图（先切「仅看错题」即可打印错题本）；`@media print` 在浅色或深色模式下均强制白底黑字、隐藏顶栏与按钮、为正确项显示 `【正确】` 且避免单题跨页截断。
- **双主题切换**：采用 Tone UI v1.3 令牌（浅色 `#ffffff` / 深色 `#0a0a0b`），由 `<head>` 首屏内联脚本 `THEME_BOOT` 与 `web/public/site.js` 协同驱动，即时切换、同步 `data-theme` / `.dark` / `colorScheme` / `theme-color`，并持久化至 `localStorage`（`bankq-theme` 与 `bw:data-theme`），无首屏闪烁。
- 请勿直接双击 `web/dist/index.html`（`file://` 会拦截数据请求）；请通过本地服务或线上站点访问。

## 本地运行

### 环境要求

- [uv](https://docs.astral.sh/uv/)：管理 Python 3.15（`.python-version`）与 `.venv`（依赖仅 `playwright`）。
- Blood 0.0.30（`blood --version`）；构建工具依次查找 `BLOOD`、`%LOCALAPPDATA%\Programs\Blood\bin\blood.exe`、`PATH` 中的 `blood`。Windows 上编译 `wasm32-unknown-unknown` 需 `C:\Program Files\LLVM\bin` 在 `PATH` 中。
- Typst CLI（仅生成 PDF 时需要，已验证 Typst 0.15.1）；构建工具依次查找 `TYPST`、`%LOCALAPPDATA%\Programs\Typst\bin\typst.exe`、`PATH` 中的 `typst`。

```powershell
winget install --id Typst.Typst -e
```

若暂时不生成 PDF，可运行 `tool\target\bankq_tool.exe build --skip-pdf`。

### 一键启动：启动题库.bat

双击根目录 **`启动题库.bat`**，自动检查 `uv`、缺省时编译 `bankq_tool.exe`、运行 `ensure` 增量构建，并启动 `uv run scripts/serve.py`（默认 `http://127.0.0.1:8766/`）。

### 手动运行

```powershell
tool\target\bankq_tool.exe ensure
uv run scripts/serve.py
```

`scripts/serve.py` 支持 `--no-open`、`--port 8766`、`--dist <目录>`，返回正确 MIME（`.wasm` 为 `application/wasm`，`.pdf` 为 `application/pdf`）与 `Cache-Control: no-cache`。

## 数据文件与 Schema

唯一权威数据源是 `data/questions.json`（JSON 数组，按 `id` 升序排列，当前 49 题，编号 `001`~`049`，其中 19 道原错题）。每条记录恰好包含以下 **8 个字段**：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | 3 位起零填充编号，如 `001`；全局唯一且数值升序 |
| `question_hash` | string | 归一化题干的 SHA-256 前 12 位小写十六进制，全局唯一 |
| `keywords` | string[] | 2~5 个不重复非空检索词，仅用于搜索，不在页面渲染 |
| `question` | string | 完整题干，不含换行 |
| `options` | `{ key: string, text: string }[]` | 全部完整选项，键按 `A`、`B`、`C`… 连续排列，至少 2 项 |
| `correct_keys` | string[] | 正确答案键数组（单选/判断 1 项，多选多项），不重复且均在 `options` 中 |
| `user_selected_keys` | string[] | 原作答记录键数组（未作答为空数组），不重复且均在 `options` 中 |
| `is_mistake` | boolean | 当 `user_selected_keys` 非空且与 `correct_keys` 集合不一致时为 `true` |

### 校验与隐私规则（`merge` / `md` / `pdf` / `build` / `ensure` 强制执行）

- `data/questions.json` 记录必须恰好为上述 8 个字段，`options` 每项恰好为 `key`、`text` 两个字段；`merge` 输入记录只允许 5 个字段（`keywords`、`question`、`options`、`correct_keys`、`user_selected_keys`，可选一致的 `is_mistake`），`id` 与 `question_hash` 由工具生成。
- `question_hash` 对归一化题干（`tool/normalize.blood`：全角转半角、ASCII 转小写、去空白与标点）计算 SHA-256 取前 12 位小写 hex，用于全局去重。
- 拒绝图片后缀（`.jpg`/`.jpeg`/`.png`/`.webp`）、本地路径（`inbox/`、`images/`、`file://`、盘符路径）、`请勿截屏` 与 10 位 `0` 开头工号模式；任何校验失败立即中止且不写回题库。
- 后续追加新题从当前最大 `id` 加 1 顺延（当前下一题为 **`050`**）。

## Blood 构建工具

源码位于 `tool/`，入口 `bankq_tool.main`：

```powershell
cd tool
blood build bankq_tool.main -o target/bankq_tool.exe
```

在仓库根目录执行：

| 命令 | 作用 |
|---|---|
| `tool\target\bankq_tool.exe help` | 显示帮助 |
| `tool\target\bankq_tool.exe merge <json...>` | 校验识别 JSON 数组，按 `question_hash` 去重并从最大编号顺延写入 `data/questions.json` |
| `tool\target\bankq_tool.exe md` | 生成 `output/银行职员考试题库.md` |
| `tool\target\bankq_tool.exe pdf` | 生成 `.typ`、调用 Typst 编译 `output/银行职员考试题库_A4.pdf`，并同步复制到 `web/public/static/` 与 `web/dist/static/` |
| `tool\target\bankq_tool.exe web` | 复制 `data/questions.json` 到 `web/public/data/`，编译 WASM 与 `site.exe` 并输出 `web/dist/` |
| `tool\target\bankq_tool.exe build [--skip-web] [--skip-md] [--skip-pdf]` | 校验数据后按 md → pdf → web 顺序完整构建 |
| `tool\target\bankq_tool.exe ensure` | 仅在源码/数据更新或产物缺失时执行完整构建 |

## 增量导入流程（`inbox/`）

`inbox/` 已被 `.gitignore` 忽略，仅供本机临时存放新题截图与识别 JSON：

1. 将新题截图放入 `inbox/`。
2. 识别为 JSON 数组（如 `inbox\batch_02.json`），结构示例：

   ```json
   [
     {
       "keywords": ["信用风险", "违约概率", "客户评级"],
       "question": "客户评级主要用于衡量（ ）。",
       "options": [
         { "key": "A", "text": "违约概率" },
         { "key": "B", "text": "市场流动性" }
       ],
       "correct_keys": ["A"],
       "user_selected_keys": ["B"]
     }
   ]
   ```

3. 合并并重建：

   ```powershell
   tool\target\bankq_tool.exe merge inbox\batch_02.json
   tool\target\bankq_tool.exe build
   ```

4. 验收通过后及时删除 `inbox/` 中已导入的原图与临时文件。

## 在线站点与部署

- 公开仓库：**https://github.com/Bernardxu123/chenjia-bank-quiz**
- GitHub Pages：**https://bernardxu123.github.io/chenjia-bank-quiz/**
- Cloudflare Pages 自定义域：**https://cj.290490.xyz/**（备用：https://chenjia-bank-quiz.pages.dev/）

### GitHub Pages（push 后自动部署）

工作流 [`.github/workflows/pages.yml`](.github/workflows/pages.yml) 在 `push` 到 `main` 或手动 `workflow_dispatch` 时运行，不依赖云端 Blood/Typst，直接校验并上传已提交的 `web/dist/`（检查 `index.html`、`data/questions.json` 与 `static/银行职员考试题库_A4.pdf` 存在）。

### Cloudflare Pages（Direct Upload）

`chenjia-bank-quiz` 使用 Direct Upload，未绑定 Git Provider。每次更新 `web/dist/` 后执行：

```powershell
npx wrangler pages deploy web/dist --project-name chenjia-bank-quiz --branch main
```

全站资源均使用相对路径（`./assets/`、`./data/questions.json`、`./static/`、`./site.js`、`./favicon.svg`），同一份 `web/dist/` 同时兼容根路径与 `/chenjia-bank-quiz/` 子路径。

## 项目结构

```
data/
  questions.json                    唯一权威数据源（49 题，001~049，19 道原错题）
output/
  银行职员考试题库.md               Markdown 完整题单（含错题与曾误选标注）
  银行职员考试题库_A4.pdf           A4 完整题单 PDF（黑白打印友好，49 题 3 页）
  银行职员考试题库_A4.typ           Blood 生成的 Typst 源文件
web/                                Blood 网页工程（blood-web aaac6b06）
  package.blood / package.lock      包定义与依赖锁
  model.blood                       数据模型、检索、错题叠加与刷题判分状态
  app.blood                         WASM 岛视图与交互（存储持久化 + 快捷键）
  site.blood                        静态站点生成器（Tone CSS 打包、首屏主题脚本、相对路径化）
  model_tests.blood / app_tests.blood
  styles/tone-blood.css             Tone UI v1.3 完整设计令牌与基础层
  styles/app.css                    题库业务布局、选项/错题态与打印样式
  public/                           site.js、favicon.svg、data/、static/
  dist/                             构建产物（提交并发布）
tool/                               Blood 构建工具（8 字段校验、隐私扫描、MD/PDF/网页编排）
  core.blood / core_tests.blood     数据结构、校验、隐私检查、合并、Markdown 生成
  main.blood                        CLI、Typst 3 页 A4 PDF、构建编排与 ensure
  normalize.blood / normalize_tests.blood
  sha256.blood / sha256_tests.blood
scripts/
  serve.py                          本地静态服务（正确 MIME）
  verify_ui.py                      Playwright 47 项全链路验收
.github/workflows/pages.yml         GitHub Pages 部署工作流
启动题库.bat                        一键编译/构建/启动
```

## 开发与验收

```powershell
cd tool
blood check --all-errors && blood lint && blood test --engine native

cd ..\web
blood check --all-errors && blood lint && blood test --engine native

cd ..
uv run --with pypdf scripts/verify_ui.py
```

`tool`（12 项）覆盖错题判定、隐私拦截、去噪 Markdown、归一化、三位编号与 SHA-256；`web`（14 项）覆盖搜索/高亮、错题筛选与本地覆盖、刷题单/多选判分、URL 恢复与异常重试；`scripts/verify_ui.py`（47 项）覆盖真实浏览器渲染、深浅色切换与持久化、首屏防闪烁、选项高亮、刷题交互、MD/PDF 导出一致性、暗色模式打印、移动端 `390px` 布局与 `/chenjia-bank-quiz/` 子路径。
