# 银行职员考试题库（纯正确答案背题版）

以 `data/questions.json` 为唯一权威数据源，由 `tool/` 下的 Blood 构建工具统一完成校验、增量合并、编号、哈希以及 Markdown / Typst PDF / 静态网页的生成编排；Python 只保留本地静态服务与 Playwright 验收。

## 产物

| 产物 | 位置 | 技术 |
|---|---|---|
| 背题网页（本地 / GitHub Pages） | `web/dist/` | Blood 0.0.30 + [blood-web](https://github.com/anomalyco/blood-web)（WASM 岛 + 静态站点）+ Tone UI 克制配色（自包含双主题 CSS 变量） |
| Markdown 背题文档 | `output/银行职员考试题库.md` | Blood 生成（仅编号、题干、正确答案） |
| A4 表格版 PDF | `output/银行职员考试题库_A4.pdf`（Typst 源文件 `output/银行职员考试题库_A4.typ`） | Blood 生成紧凑表格 `.typ` 后调用 Typst CLI（`typst compile`）；编号 / 题目 / 正确答案三列，行不可跨页拆分，带页码 |
| 网页用 PDF 副本 | `web/public/static/银行职员考试题库_A4.pdf`，构建后进入 `web/dist/static/` | 由 Blood 构建流程复制 |
| Blood 构建工具 | 源码 `tool/`，可执行文件 `tool/target/bankq_tool.exe` | Blood 0.0.30 |

改 `data/questions.json` 后重跑构建，以上文档、PDF 与网页同步更新。

## 网页功能

- **搜索**：空格分隔多个关键词，全部命中才显示；检索范围是题干、正确答案与 `keywords`（关键词参与搜索但不在页面渲染）。忽略大小写、全角/半角、标点与空白差异。命中处用 `<mark>` 高亮，搜索框带清空按钮，无结果时显示恢复操作。`Ctrl+K` 聚焦搜索，`Esc` 清空；关键词同步到网址 `?q=...`，刷新或收藏可恢复。
- **遮罩默背**：默认关闭；开启后所有答案模糊遮罩，点击单题答案逐题揭示；再次关闭会重置揭示状态。
- **三大操作按钮**：
  - **导出 MD**：按当前搜索结果导出（无搜索词时导出全部，有搜索词时只导出命中题），文件名 `银行职员考试题库.md`，内容与 `output/银行职员考试题库.md` 格式一致，只含编号、题干、正确答案。
  - **导出 PDF**：下载 `银行职员考试题库_A4.pdf`，即 `web/dist/static/` 下的 A4 表格版 PDF：编号 / 题目 / 正确答案三列、浅绿表头、隔行浅底、细线分隔，题目与答案按行对齐且整行不跨页拆分，当前 49 题排成 **2 页**（原卡片版为 5 页）。
  - **打印**：调用浏览器打印；打印样式隐藏顶栏、搜索框与按钮，白底黑字，答案强制清晰（不受遮罩模糊影响），A4 版面且卡片尽量不跨页。
- **主题**：右上角切换 ☀ 浅色 / ☾ 深色，选择保存在 `localStorage`（`bankq-theme`）；没有保存值且系统为深色时首屏即深色，内联脚本在渲染前写入 `data-theme` 以避免闪烁。
- **渲染范围**：卡片只渲染编号、题干、正确答案。`type`、`category`、`explanation`、`batch`、`question_hash` 与 `keywords` 标签都不渲染，其中 `keywords` 只用于搜索。
- 不要直接双击 `web/dist/index.html`（`file://` 下浏览器会拦截数据请求）；请通过本地服务或 GitHub Pages 访问。加载失败时页面显示原因与重试按钮。

## 本地运行

### 环境要求

- [uv](https://docs.astral.sh/uv/)：管理 Python 3.15（`.python-version`）与 `.venv`；项目 Python 依赖只有 `playwright`（供验收脚本使用），首次 `uv run` 会自动创建环境并安装。
- Blood 0.0.30：需在 `PATH` 中（`blood --version` 可验证）。编译 `bankq_tool.exe` 以及生成网页（WASM 与站点生成器）都要用它；构建工具调用 Blood 时依次查找环境变量 `BLOOD`、`%LOCALAPPDATA%\Programs\Blood\bin\blood.exe`、`PATH` 中的 `blood`。
- Typst CLI：只有生成 PDF 时需要（`typst --version` 可验证）。构建工具查找顺序为：环境变量 `TYPST` 指定的可执行文件 → `%LOCALAPPDATA%\Programs\Typst\bin\typst.exe`（若存在）→ `PATH` 中的 `typst`。

### 安装 Typst CLI（Windows）

任选一种方式安装（本项目已验证 Typst 0.15.1），安装后可用 `typst --version` 验证；若安装器没有把它加入 `PATH`，放在 `%LOCALAPPDATA%\Programs\Typst\bin\typst.exe` 也会被构建工具自动找到：

```powershell
winget install --id Typst.Typst -e
# 或：scoop install typst
# 或从 Typst 的 GitHub Releases 下载 typst.exe 并放入 PATH
```

若暂时不想生成 PDF，可运行 `tool\target\bankq_tool.exe build --skip-pdf`（或只运行 `md` / `web`）；完整 `build` 与 `ensure` 会生成 PDF，需要 Typst。

### 一键启动：启动题库.bat

双击根目录的 **`启动题库.bat`**，脚本依次执行：

1. 检查 `uv` 是否可用；
2. 若缺少 `tool\target\bankq_tool.exe`，则在 `tool/` 目录下执行 `blood build bankq_tool.main -o target/bankq_tool.exe` 编译构建工具；
3. 执行 `tool\target\bankq_tool.exe ensure`（仅在数据/脚本/网页源码有更新或产物缺失时重建 MD、PDF、网页，否则跳过）；
4. 执行 `uv run scripts/serve.py` 启动本地静态服务并打开浏览器，默认地址 `http://127.0.0.1:8766/`（端口被占时自动顺延）。关闭黑窗口即停止服务。

任一步失败都会输出中文错误提示并暂停窗口：缺少 `uv`/`blood`、编译失败、构建失败（例如缺少 Typst）、产物不完整或服务异常。

### 手动运行

以下命令在仓库根目录（`D:\AI\陈佳考题整理`）执行：

```powershell
tool\target\bankq_tool.exe ensure
uv run scripts/serve.py
```

`scripts/serve.py` 支持 `--no-open`（不自动打开浏览器）、`--port 8766`、`--dist <目录>`（默认 `web/dist`），并为 `.wasm`、`.pdf`、`.json`、`.js`、`.css`、`.md` 等类型返回正确 MIME（`.wasm` 为 `application/wasm`，`.pdf` 为 `application/pdf`），响应带 `Cache-Control: no-cache`。

## 数据文件与 Schema

唯一权威数据源是 `data/questions.json`（JSON 数组，按 `id` 升序排列）。每条记录恰好包含以下 9 个字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | 3 位起零填充编号，如 `001`；全局唯一且升序 |
| `batch` | string | 批次名，格式 `batch_NN`（两位及以上数字），如 `batch_01` |
| `question_hash` | string | 归一化题干的 SHA-256 前 12 位小写十六进制 |
| `type` | string | 题型：`单选题` / `多选题` / `判断题` / `其他` |
| `category` | string | 知识分类，非空 |
| `keywords` | string[] | 2~5 个不重复的非空关键词 |
| `question` | string | 题干，不含换行 |
| `correct_answer` | string[] | 正确答案数组，不含换行 |
| `explanation` | string | 解析；保留在数据中，不在网页与导出文档中渲染 |

**只记录正确答案**：题库不包含错误选项、作答记录或任何图片/来源相关字段；`merge` 接受新题时只允许 `type`、`category`、`keywords`、`question`、`correct_answer`、`explanation` 六个字段（可附带 `batch`，但必须与 `--batch` 一致），`id`、`batch`（未附带时）与 `question_hash` 由工具生成。

### 编号规则

- 首批 49 题（`batch_01`）编号为 `001`~`049`。
- 之后每次 `merge` 都从当前最大 `id` 加 1 顺延，因此新批次第一题是 **`050`**；编号至少 3 位零填充，超过 999 后自然变为 4 位。
- 编号必须全局唯一并按升序写入 `data/questions.json`。

### question_hash 规则

1. 对题干做归一化（`tool/normalize.blood`）：全角 ASCII 字母/数字转半角、ASCII 大写转小写；去掉空白、ASCII 标点与常见全角/中文标点，只保留字母与数字（与“NFKC + 仅保留字母数字”在当前题库上结果一致）。
2. 对归一化字符串的 UTF-8 字节做 SHA-256，取小写十六进制前 12 位。
3. 归一化后不能为空；`question_hash` 全局唯一，`merge` 据此去重（重复题干打印提示并跳过）。

实现位于 `tool/sha256.blood`（`sha256_hex(text)` 返回 64 位小写 hex，`question_hash(normalized_stem)` 取前 12 位）与 `tool/normalize.blood`（题干归一化）；`tool/sha256_tests.blood` 覆盖空串、`abc`、中文、长输入等向量。

### 校验规则（`merge` / `md` / `pdf` / `build` / `ensure` 加载或合并题库时强制，违反即中止）

- 入库记录字段集合必须恰好是上表 9 个字段；`merge` 输入记录只允许 6 个字段（可加 `batch`），任何额外字段（错误选项、作答记录、图片/来源类字段等）都会被拒绝。
- `type` 只能是 `单选题`、`多选题`、`判断题`、`其他`。
- `判断题` 的 `correct_answer` 只能是 `["正确"]` 或 `["错误"]`；`单选题` 恰好一个答案；`多选题` 至少一个答案。
- `keywords` 2~5 个、非空、不含换行、不重复；题干与答案非空且不含换行/回车；答案不重复；`category` 非空；`explanation` 为字符串。
- `id` 唯一且按数值升序；`question_hash` 唯一且与归一化题干重算结果一致；`batch` 匹配 `batch_\d{2,}`。
- 任何校验失败立即中止并返回非零退出码；`merge` 只在全部校验通过后才写回 `data/questions.json`，不会留下半成品。

## Blood 构建工具

源码在 `tool/`，入口 `bankq_tool.main`。修改工具源码后重新编译（或直接删除可执行文件后让启动脚本重建）：

```powershell
cd tool
blood build bankq_tool.main -o target/bankq_tool.exe
```

以下命令在仓库根目录执行（`tool\target\bankq_tool.exe` 即编译产物）：

| 命令 | 作用 |
|---|---|
| `tool\target\bankq_tool.exe help` | 显示子命令与用法 |
| `tool\target\bankq_tool.exe merge <json...> --batch batch_NN` | 校验 `inbox/` 等处的识别 JSON（一个或多个数组文件），按 `question_hash` 去重并分配顺延编号，全部通过后写入 `data/questions.json` |
| `tool\target\bankq_tool.exe md` | 校验数据并生成 `output/银行职员考试题库.md` |
| `tool\target\bankq_tool.exe pdf` | 校验数据并生成 `output/银行职员考试题库_A4.typ`，调用 Typst CLI 编译 `output/银行职员考试题库_A4.pdf`，并复制到 `web/public/static/银行职员考试题库_A4.pdf` |
| `tool\target\bankq_tool.exe web` | 同步 `data/questions.json` 到 `web/public/data/questions.json`，构建 WASM 与站点生成器，输出 `web/dist/`（含静态资源与 PDF 副本） |
| `tool\target\bankq_tool.exe build [--skip-web] [--skip-md] [--skip-pdf]` | 校验数据后依次生成 MD、PDF、网页，可用 `--skip-web` / `--skip-md` / `--skip-pdf` 跳过对应环节；日常一键构建 |
| `tool\target\bankq_tool.exe ensure` | 检查数据与源码（`data/questions.json`、`tool/` 与 `web/` 关键源码、样式与 `site.js` 等）的修改时间：比任一产物新或任一产物缺失（`output/` 的 MD/PDF/typ、`web/public/static` PDF、`web/dist/index.html`）时执行完整构建，否则打印无需重建并跳过（启动脚本调用） |

说明：

- `md`、`pdf`、`web`、`build`、`ensure` 只读取 `data/questions.json`，唯一会改写题库数据的命令是 `merge`。
- `web` 依赖 `blood` 编译器在 `PATH` 中；`pdf` 依赖 Typst CLI（查找顺序见上文）。`build` 与 `ensure` 先做统一校验，再按 md → pdf → web 的顺序执行；`--skip-pdf` 可在没有 Typst 时生成其余产物。
- PDF 表格版式：A4、左右 13mm / 上下 12–14mm 窄边距；正文宋体 9.6pt、答案黑体 9.2pt（多选 9.0pt 紧凑编号）、编号 Consolas 8.2pt；表头在每页重复，行内 `table.cell(..., breakable: false)` 保证题目与答案不会被分页截断。编译时会把 `%WINDIR%\Fonts` 作为 `--font-path` 传给 Typst，其他系统需自备宋体/黑体/微软雅黑/Consolas 字体。

## 增量导入流程（inbox/）

`inbox/` 是本机待导入目录，已被 `.gitignore` 忽略，不会进入 Git 仓库，也不会随站点发布：新题截图与识别 JSON 都只放本地。

1. **放截图**：把新题截图放入 `inbox/`（仅本机临时存放，无需也不应提交）。
2. **识别成 JSON**：逐题把截图内容整理成 JSON 数组，保存为 `inbox\batch_02.json` 之类的文件。只记录正确答案，不记录错误选项或作答记录；换行合并为一行；`batch` 字段可省略，若填写必须与 `--batch` 一致。字段示例（仅示意格式）：

   ```json
   [
     {
       "type": "单选题",
       "category": "信用风险",
       "keywords": ["信用风险", "违约概率", "客户评级"],
       "question": "客户评级主要用于衡量（ ）。",
       "correct_answer": ["违约概率"],
       "explanation": "客户评级是对客户违约风险的综合评价，核心是估计违约概率。"
     }
   ]
   ```

   判断题的 `correct_answer` 只能是 `["正确"]` 或 `["错误"]`；多选题把全部正确项按顺序放进 `correct_answer` 数组。
3. **合并**：

   ```powershell
   tool\target\bankq_tool.exe merge inbox\batch_02.json --batch batch_02
   ```

   可一次传多个 JSON 文件（空格分隔）。工具会校验每个字段、计算 `question_hash`、跳过与现有题库重复的题干，并把新题追加到末尾（当前题库下一题编号为 `050`）。任何一条不合法都会中止且不改写题库。
4. **构建并启动**：`tool\target\bankq_tool.exe build`，或双击 `启动题库.bat` 自动 `ensure` 后启动本地服务。
5. **可选留档**：把识别 JSON 另存一份到 `data/raw/batch_02.json` 便于审计（首批 49 题的识别输入已清洗留档为 `data/raw/batch_01.json`）；`inbox/` 中的截图与临时 JSON 可随时清理。

## 在线站点与部署

- 公开仓库：**https://github.com/Bernardxu123/chenjia-bank-quiz**（已清理历史，不含任何原始截图/图片或本地待导入资料）
- GitHub Pages 线上地址（仓库子路径）：**https://bernardxu123.github.io/chenjia-bank-quiz/**
- Cloudflare Pages 线上地址（自定义域）：**https://cj.290490.xyz/**（备用：https://chenjia-bank-quiz.pages.dev/）
- 两处站点共用同一份已提交的 `web/dist/`，均为纯静态资源、无服务端依赖；页面里的 MD/PDF 导出与打印在 GitHub Pages 与 Cloudflare Pages 下都可用。

### GitHub Pages（push 后自动更新）

- 工作流：`.github/workflows/pages.yml`，在 `push` 到 `main` 或手动 `workflow_dispatch` 时触发；包含 `actions/checkout`、预构建产物检查、`actions/configure-pages`、`actions/upload-pages-artifact`（`path: web/dist`）与 `actions/deploy-pages`。所需权限为 `contents: read`、`pages: write`、`id-token: write`，`concurrency.group = pages`。
- CI 中不安装 Blood / Typst，也**不**在云端构建：`web/dist/` 在本机构建后提交到仓库，工作流只负责检查并上传 `web/dist/`。因此每次改数据或网页源码后，先本地 `tool\target\bankq_tool.exe build` 更新 `web/dist/` 与 `output/`，再提交推送。

### Cloudflare Pages（自定义域直传）

- Cloudflare 项目名 `chenjia-bank-quiz` 目前是 **Direct Upload**，未绑定 Git Provider；`push` 到 GitHub **不会**自动更新 Cloudflare 上的 `cj.290490.xyz` 站点。
- 每次更新完 `web/dist/` 后，在已登录 Wrangler 的终端执行：

  ```powershell
  npx wrangler pages deploy web/dist --project-name chenjia-bank-quiz --branch main
  ```

  首次登录用 `npx wrangler login`。部署完成后可打开 **https://cj.290490.xyz/** 验证。

### 首次启用（GitHub Pages）

1. 本地构建：`tool\target\bankq_tool.exe build`，确认 `web/dist/index.html`、`web/dist/data/questions.json`、`web/dist/static/银行职员考试题库_A4.pdf` 存在。
2. 提交 `web/dist/`、`output/`、`data/` 与源码并推送到 `main`。
3. 在 GitHub 仓库打开 **Settings → Pages → Build and deployment**，把 **Source** 设为 **GitHub Actions**。
4. 推送触发（或在 Actions 页手动运行 **Deploy GitHub Pages**），完成后访问 `https://bernardxu123.github.io/chenjia-bank-quiz/`。

### 更新与路径说明

- 日常更新：改数据/合并新题 → 本地 `build` → 提交并推送 `main` → 工作流自动部署；手动触发用 Actions 页的 **Run workflow**。
- 需要同步自定义域 `cj.290490.xyz` 时，再执行上面的 `npx wrangler pages deploy ...` 命令（GitHub Pages 与 Cloudflare Pages 互不影响）。
- 全站资源使用相对路径（`./assets/`、`./data/questions.json`、`./static/`、`./site.js`、`./favicon.svg`），同一份 `web/dist/` 既可在根路径本地服务，也可在 `/chenjia-bank-quiz/` 子路径下正常加载。
- 页面带 `noindex`，不会被搜索引擎收录。
- 单独运行 `web` 不会重新生成 PDF；改了题目后请用完整 `build`（会先生成 PDF 再到 `web/public/static` 并在生成网页时带入 `web/dist/static`）或 `ensure`，避免网页下载的 PDF 过期。

## 项目结构

```
data/
  questions.json                    唯一权威数据源（当前 49 题，001~049）
  raw/batch_01.json                 首批 49 题的已清洗识别输入（审计留档，可作 merge 输入）
output/
  银行职员考试题库.md               Markdown 背题文档
  银行职员考试题库_A4.pdf           A4 表格版 PDF（49 题 2 页）
  银行职员考试题库_A4.typ           Blood 生成的 Typst 源文件
web/                               Blood 网页工程
  package.blood / package.lock      bankq_web 包定义与依赖锁
  model.blood                       数据模型、文本规范化、检索与高亮
  app.blood                         WASM 岛应用：搜索 / 遮罩默背 / 按钮 / 主题
  site.blood                        静态站点生成器（相对路径处理、站点输出）
  model_tests.blood / app_tests.blood
  styles/app.css                    应用样式（自包含双主题 CSS 变量、Tone UI 克制配色）与打印样式
  public/                           站点公开资源（site.js、favicon.svg、data、static）
  dist/                             构建产物（提交；GitHub Pages 上传目录）
  target/                           网页构建中间产物（忽略）
tool/                              Blood 构建工具源码
  package.blood                    bankq_tool 包定义与入口
  main.blood                       CLI、MD/PDF/网页构建编排、Typst/Blood 调用、ensure
  core.blood                       数据模型、校验、合并（编号/去重）、Markdown 文本
  normalize.blood                   题干归一化（全半角、大小写、标点与空白处理）
  normalize_tests.blood             归一化与三位编号测试
  sha256.blood / sha256_tests.blood 纯 Blood SHA-256、question_hash 与测试向量
  target/bankq_tool.exe             工具构建产物（忽略，缺省时由启动脚本编译）
scripts/
  serve.py                          本地静态服务（正确 MIME）
  verify_ui.py                      Playwright 全链路验收
inbox/                             本机待导入（截图与识别 JSON，被忽略）
.github/workflows/pages.yml        GitHub Pages 部署工作流
启动题库.bat                        一键编译/构建/启动
pyproject.toml / uv.lock            Python 依赖（仅 playwright）与锁
.python-version                     Python 3.15
```

## 开发与验收

### Blood 单元测试与静态检查

```powershell
cd web
blood test
blood check
blood lint

cd ..\tool
blood test
blood check
blood lint
```

`web` 的测试覆盖规范化与检索、高亮、遮罩逐个揭示、URL 同步、按钮钩子及“只渲染编号/题干/答案”等；`tool` 的测试覆盖 SHA-256 向量、`question_hash`、题干归一化与三位编号补零，数据校验/合并规则由构建工具在加载与合并时强制检查。

### 全链路验收（Playwright）

```powershell
uv run scripts/verify_ui.py
```

脚本用标准库 HTTP 服务自托管 `web/dist/`，同时验证根路径与 GitHub Pages 子路径 `/chenjia-bank-quiz/` 两种挂载；覆盖主题切换与记忆、搜索与高亮、导出 MD/PDF、打印样式、遮罩默背、隐藏字段不渲染、响应式布局与 console/404 等，逐项打印 PASS/FAIL 摘要，失败时以非零状态退出。截图输出到系统临时目录 `%TEMP%\bankq-verify`，不会写入项目目录。

可选深度校验：`uv run --with pypdf python scripts/verify_ui.py` 会额外解析下载的 PDF（页数、编号、题型/解析字段缺失），共 74 项；直接 `uv run scripts/verify_ui.py` 不依赖 pypdf，运行 72 项等价核心校验。

## 备注

- 网页与两处导出只展示编号、题干与正确答案；`keywords` 仅参与搜索，`type`、`category`、`explanation` 等保留在数据中供审计与维护。
- 公开仓库只包含源码、49 题清洗后的文字数据与预构建产物；原始截图从未进入仓库历史，`inbox/` 与任何图片文件都被 `.gitignore` 排除在 Git 之外。
- `启动题库.bat` 只在缺少 `tool/target/bankq_tool.exe` 时自动编译；如果修改了 `tool/` 源码，请手动执行上述 `cd tool; blood build ...` 重新编译。
- 首批 49 题来自 `batch_01`；后续批次按 `batch_02`、`batch_03`……命名，编号从 `050` 起顺延。
