# AGENTS Reusable Rules Pack

这是一套可导入到其他 Android 项目的 Codex/AI Agent 规则模板。

## 版本记录

### 0.8.7 — 2026-12-31（插件与规则包）

- 图形相同、仅颜色不同的纯色图标可复用同一份资源，通过 `imageTint` 实现黑白等颜色切换，避免重复切图。

### 0.8.6 — 2026-12-31（插件与规则包）

- 替换 `xxhdpi` 图标时先比较新旧图的像素宽高。尺寸相同就在 `xxhdpi` 原位替换并提醒用户。尺寸不同且确认新图为 4 倍切图时，写入 `xxxhdpi` 并核对成功后再删除对应的 `xxhdpi` 旧图。

### 0.8.5 — 2026-12-28（插件与规则包）

- “优化提示词”只返回可重发的正文，单独发送时沿用最近的明确需求及修正。新增“优化并出方案”，先展示提示词，再给方案并等待确认。
- 优先使用可用的 `prompt-optimizer`，未安装时可按项目规则完成。引用示例和维护规则时不触发改写，验收保留原始角色和筛选条件。

### 0.8.4 — 2026-12-25（插件与规则包）

- 已知路径直接读取，业务入口不明时按关键词或别名查 `MEMORY.md`。用 `rg` 定位定义与引用，再读源码核实调用链和影响范围，取消额外的工具接入检查和索引初始化提示。
- 重新导入时迁移旧模板中的定位条款，保留手写规则和业务索引。

### 0.8.3 — 2026-12-22（插件与规则包）

- 每轮改完代码后调用一次 `$code-review`，包括 Quick 小改和返工。以改前的 `HEAD` 和本次需求为依据，只评审本轮改动。

### 0.8.2 — 2026-12-22（插件与规则包）

- 排查和修复历史版本 Bug 时，只考虑目标 App 有对应 Git 发布 Tag 的版本。未打 Tag 的中间版本不纳入影响分析、兼容处理或回归验证。
- “未提交的内容”和“git信息”默认生成一行标题和 1–3 条可观察变化，独立改动多时最多 5 条。标题和每条正文各限 20 字。

### 0.8.1 — 2026-12-17（插件与规则包）

- 合并分支后，按文件说明每处冲突的差异、取舍依据和功能影响，区分自动合并与手动调整。
- 将海外版合入国内版时，即使没有冲突，也要分别核对亲友和情侣邀请推送、权限弹窗及数据库升级后的历史数据，并说明验证结果和未验证风险。

### 0.8.0 — 2026-12-17（插件与规则包）

- UI 对齐在修改和复验前按入口、状态与区域核实最新差异。区分图标来源与外观，核对历史切图、可见边界和独立点击区域。
- 多页任务先处理有依据的项，剩余决策集中询问是否逐项截图及开独立对话。按选择提供上下文、查重和回读。维护规则不启动应用对稿。

### 0.7.0 — 2026-12-14（插件与规则包）

- 精简全局和项目规则，将可随导入更新的项目约定集中到 `project-managed-rules.md`。新建项目使用根模板，已有项目保留标记外的手写内容。
- 按任务风险和可用能力选择模型与 Skill，减少常规任务的额外确认、重复读写和不必要的委派。
- 导入前检查版本，防止旧规则包覆盖较新版本。版本检查器遇到只读环境时使用本机版本和缓存，无法保存提醒状态时抑制重复通知。
- 使用外部规则包时，需包含新增的托管规则文件。旧包可继续配套原版导入器使用。

### 0.6.21 — 2026-12-10（规则包）

- 新增 Android 图标默认放入对应模块和 source set 的 `res/mipmap-xxxhdpi/`，使用 `mipmap` 引用。替换 `xxhdpi` 位图图标时沿用原资源类型和名称，默认将核实的 4 倍新图放入 `xxxhdpi` 后删除对应的 `xxhdpi` 旧图。若新旧图像素宽高均相同，则在 `xxhdpi` 原位替换并提醒用户。详见[图片资源规则](image-resource-rules.md)。

### 0.6.20 — 2026-12-09（规则包）

- Windows 下的 Codex Gradle 构建使用 `--no-daemon`，继续复用磁盘缓存。构建结束时等待本次进程收尾后释放缓存和工作树占用，供后续构建立即接手。
- 取消或超时仅终止本次构建进程。同一工作树已有构建时跳过，支持 Android Studio 构建优先。

### 0.6.19 — 2026-12-09（规则包）

- 待确认的方案标题使用 `⏳`，落实或取消方案后移除前缀。旧版任务命名小节随导入迁移。
- 切换分支后检查规则版本。发送“未提交的内容”或“git信息”可生成中文提交信息。
- 为自维护的 Skill 增加复盘、对照验证和回写流程。
- 已配置多套 Gradle 缓存的 Windows 环境可使用构建入口自动选择空闲缓存，并避免同一工作树并发构建。

### 0.6.18 — 2026-12-07（规则包）

- 已知页面或资源时直接用 `rg` 定向查找，范围不明时先查 `MEMORY.md`。
- 支持用定向 `rg` 和源码查证调用链与影响范围。
- 同步项目模板、导入规则和 Android 快速工作流。

### 0.6.17 — 2026-12-01（规则包）

- 方案待确认时提供可直接发送的确认语，交付后按需提示具体的验证或追问。
- 支持发送 `下一步` 按需获取建议。首次导入和已有项目升级都会收到该规则。

### 0.6.16 — 2026-12-01（规则包）

- 将 Codex 任务收尾命名纳入导入托管区，使已有项目升级时收到规则，并合并 0.6.15 首次导入时生成的同款小节。

### 0.6.15 — 2026-12-01（规则包）

- Codex 任务完成后按 `[模块] 问题描述` 更新标题，在最终回复前回读核验。

### 0.6.14 — 2026-11-26（规则包）

- 新增可翻译资源或修改默认文案时，在同次任务逐语言核对译文和例外，覆盖英文占位及未更新的旧译文。
- 双向核对默认资源和目标语言，覆盖数组、复数和限定符，补充展示文本参与持久化时的历史兼容验收。

### 0.6.13 — 2026-11-24（规则包）

- 疑难 Bug 回归同时验收原故障和相邻合法行为，异步问题优先固定关键事件顺序及状态归属。
- 聚焦回归核对目标用例实际执行、基线失败原因和修复后同一断言的结果，区分有效缓存、未执行及证据缺口。

### 0.6.12 — 2026-11-24（规则包）

- 以达到验收标准的总耗时选择子 Agent，计入等待、重试、交接和返工。质量与耗时接近时再比较 token 用量。
- 普通工程默认使用 GPT-6.2 Sol `high`。根因、改动位置和验证方式均明确的小修可用 `medium`。根因未明或高风险任务从 GPT-6.2 Astra `xhigh` 开始。
- 可并行的固定条件批量核对交给 GPT-6 Luna `medium`。简单视觉判读和边界明确的局部 UI 修复可交给 GPT-6.1 Terra `medium`，需要综合视觉判断时用 `high`。

### 0.6.11 — 2026-11-24（规则包）

- “版本信息”和“git信息”触发只读 Git 检查，只返回可复制的中文提交信息。
- 新项目和已有项目均通过根 `AGENTS.md` 的托管段获得此规则。

### 0.6.10 — 2026-11-23（规则包）

- 可独立验收的工作在并行有助于缩短等待或补足证据时，主 Agent 默认主动委派。Quick 小改、前后依赖的步骤和用户指定单 Agent 的任务由主 Agent 直接完成。
- 按子任务选择宿主可用的模型。资料定位、差异核对和边界明确的实现优先快速通用模型，并发归属、跨模块因果分析和高风险复核优先强推理模型。主 Agent 负责核验证据与结果。
- 新项目和已有项目均通过托管段接收委派规则。升级时定向迁移旧模板中的默认条款，保留项目自定义约束，重复导入结果一致。

### 0.6.9 — 2026-11-23（规则包）

- 新增可复用规则默认写入 AndroidEasyRules 规则包，新 Skill 默认写入 `AndroidSampleSkill/skills/<skill-name>/`。
- 新规则或新 Skill 完成验证后，在最终回复提醒升级对应的 `VERSION`。同次新增两类产物时同时提醒，版本号经用户确认后修改。

### 0.6.8 — 2026-11-17（插件与规则包）

- 「日志排查」「日志验证」「加日志」统一触发 XLog 加点。静态检查后选择手动或自动真机验证，按日志标识复现和分析。
- 明确 Quick 的目标、改法、影响范围和验收条件，并同步方案门、导入规则和快速工作流。

### 0.6.7 — 2026-11-04（插件与规则包）

- 普通开发默认检查弹框公共样式、序列化模型/嵌套枚举及 Release 保留规则。
- 补充设置保存、返回回显与迟到回包检查；新旧项目导入均包含触发入口。
- 同步快速工作流，验证导入升级、用户内容保留与幂等。规则由智能体执行，不是编译器、Git hook 或自动 CI 扫描器；结构评分不代表 App 运行安全。

## 默认 RTL 布局适配

新增或修改 Android 布局代码时，根/模块规则与 android-fast-workflow 默认触发 [RTL 专项规则](rtl-layout-rules.md)，覆盖动态布局、自绘、方向图标和混排文本；先做改动范围内静态检查，再按授权验证。导入器会为新旧项目加入入口并复制专项规则，保持重复导入幂等。此能力由智能体执行规则落实，不是 IDE 保存监听器、Git hook 或强制 CI 门禁，不保证规则外工具写入自动被纠正。

## 对外使用方式

如果要在当前 Android 项目里拉取 GitHub 最新版规则，直接对 Codex 说：

```text
从 https://github.com/ahiwey/AndroidEasyRules.git 更新 AndroidEasyRules，并导入当前 Android 项目。
```

Codex 应先把仓库 clone/pull 到本地缓存目录，再运行其中的 importer。不要把这个流程做成打开项目时无确认自动写入，避免频繁产生规则文件 diff。

在其他项目中，可以直接对 Codex 说：

```text
请导入 `<规则包路径>` 里的规则，并按当前项目结构适配生成 `AGENTS.md`、`MEMORY.md` 和模块 `AGENTS.md`。
```

如果路径不同，把上面的目录替换成实际规则包目录即可。

也可以安装 `AndroidEasyRules` 插件后直接说：

```text
导入 AndroidEasyRules 插件，并为当前 Android 项目生成唯一完整的 AGENTS.md，以及 Claude、Gemini、GitHub Copilot 的薄入口。
```

如需在同次导入中同步个人全局规则，必须由用户明确要求，并使用：

```powershell
python scripts/import_android_easy_rules.py <目标项目根目录> --global-hosts codex,claude,workbuddy --dry-run --strict
```

确认 dry-run 路径和内容后再去掉 `--dry-run`。未提供 `--global-hosts` 时，importer 不修改任何用户级规则。

### 规则版本与低频提醒

规则包使用独立的 `VERSION` SemVer，导入后的根 `AGENTS.md` 会包含 `ANDROID_EASY_RULES_VERSION` 注释。插件版本和规则版本分别维护；只有导入规则的实际行为或内容变化时才提升规则版本。

显式使用 `--global-hosts` 会同步版本检查器和本机 `VERSION` 到 `~/.android-easy-rules/`。项目分支实际变更或用户明确要求时检查，提醒不会触发导入。导入器会在写入前拒绝覆盖更新的目标规则。普通项目导入和 `--dry-run` 不安装用户级检查器。

没有版本注释的旧项目按 `legacy` 处理。用户可要求“7 天后提醒”或“忽略此版本”；检查器只保存项目路径哈希和版本状态，不修改目标项目。

### Git 提交信息

发送“未提交的内容”或“git信息”，Codex 会只读查看已暂存、未暂存和未被忽略的未跟踪改动，只返回中文提交信息。默认用一句标题和 1–3 条短句概括，标题和每条正文各限 20 字。按功能合并同类项，独立改动多时最多 5 条。

```text
完善分支合并检查
- 逐文件说明冲突取舍和功能影响
- 海外版合入国内版时复核权限和历史数据
```

### 常见 Prompt 统一入口

安装插件后，不需要记住 12 个方法。输入 `常见Prompt` 或 `思考菜单` 可显示编号菜单；也可以直接使用：

```text
常见Prompt：比较方案 A 和方案 B
常见Prompt 9：比较方案 A 和方案 B
常见Prompt 推荐：帮我判断这个技术方案
```

Codex 插件环境还可显式调用 `$reasoning-playbooks`，或输入 `@Android Easy Rules 常见Prompt`。该能力仅由独立插件 Skill 提供，不随项目规则包导入，也不进入个人全局规则。

## 给 AI 的导入协议

当用户要求“导入这个目录的规则”“导入 AGENTS 规则包”“使用这套规则模板”时，必须先读取本目录的 `IMPORT.md`，再执行导入。

导入不是机械复制。必须根据目标项目实际情况适配：

- 模块结构
- 包名和 namespace
- applicationId 和 flavor
- Gradle 任务名
- 资源目录和资源风格
- 主要业务目录
- 是否有 BLE、Chat、skin-support、SDK、本地 AAR/JAR 等模块
- 是否有 Compose、Navigation、Room、WebView/assets、Firebase、Health Connect、地图、后台任务、权限/通知等平台集成信号
- 是否已有 AGENTS.md、MEMORY.md 或其他项目规则

不要把源项目的业务索引、包名、品牌资源、构建命令或分支记忆原样复制到其他项目。
规则包始终以 `AGENTS.md` 为唯一完整规则源。importer 会生成或合并薄 `CLAUDE.md`、`GEMINI.md` 和 `.github/copilot-instructions.md`；目标项目已有 `CODEBUDDY.md` 时，只向其中合并指向 `AGENTS.md` 的标记段，不复制完整规则。

Kimi Code、Qoder 和未配置 `CODEBUDDY.md` 的 WorkBuddy/CodeBuddy 可直接读取根 `AGENTS.md`，无需额外入口。WorkBuddy/CodeBuddy 已有 `CODEBUDDY.md` 时，importer 只向其中合并指向 `AGENTS.md` 的薄入口；不复制完整规则。

WorkBuddy/CodeBuddy 兼容约定参考官方[规则文档](https://www.workbuddy.ai/docs/zh/ide/User-guide/Rules)与[CLI 记忆文档](https://www.workbuddy.ai/docs/zh/cli/memory)。

## 手动使用方式

1. 先读 `IMPORT.md`。
2. 把需要的模板复制到目标项目。
3. 将 `root-AGENTS.template.md` 适配后保存为项目根目录的 `AGENTS.md`。
4. 将 `MEMORY.template.md` 适配后保存为项目根目录的 `MEMORY.md`。
5. 对主 app 模块复制并适配 `android-app-AGENTS.template.md` 到 `app/AGENTS.md`。
6. 对 BLE、ChatKit、skin-support 或其他库模块，按需复制对应模块模板。
7. 如果目标项目有自己的包名、flavor、构建命令、资源目录、品牌分支，请替换模板里的占位内容。
8. importer 生成 Claude、Gemini、GitHub Copilot 薄入口；已有 `CODEBUDDY.md` 时只合并薄入口。手动适配其他 AI 时也只引用 `AGENTS.md`。

如果需要同步个人全局偏好，显式传入 `--global-hosts`。支持的目标为 Codex `%USERPROFILE%\.codex\AGENTS.md`、Claude `%USERPROFILE%\.claude\CLAUDE.md` 和 WorkBuddy `%USERPROFILE%\.codebuddy\CODEBUDDY.md`；三者都从 `global-AGENTS.md` 生成同一标记段并保留已有内容。

## 文件说明

| 文件 | 用途 |
| --- | --- |
| `root-AGENTS.template.md` | 项目根规则模板，负责上下文路由、迁移、工具、测试构建总规则 |
| `global-AGENTS.md` | 跨工具个人全局规则来源，由 importer 按需合并到 Codex、Claude、WorkBuddy 用户规则 |
| `reasoning-playbooks.md` | 独立 `reasoning-playbooks` 插件 Skill 的支持资产，不由 importer 复制 |
| `android-app-AGENTS.template.md` | Android app 模块规则，适合 XML/ViewBinding/Kotlin/Java 混合项目 |
| `MEMORY.template.md` | 项目索引模板，用来减少全量扫描和提升业务定位效率 |
| `IMPORT.md` | 导入流程和适配规则，AI 或插件 skill 必须先读 |
| 技能目录 `scripts/validate_android_easy_rules.py` | 规则包完整性、UTF-8、来源污染、识别路由和幂等导入自检 |
| `commit-migration-rules.md` | 从其他提交/分支/品牌分支迁移代码的最佳实践 |
| `screenshot-ui-rules.md` | 截图/效果图/UI 设计图驱动开发的最佳实践 |
| `image-resource-rules.md` | Android 图片、图标、drawable、mipmap 资源规则 |
| `custom-view-chart-rules.md` | Canvas 自定义 View 和健康图表类规则 |
| `testing-build-rules.md` | Android 测试与构建验证规则 |
| `recording-sdk-rules.md` | 录音导入、Wi-Fi 传输、跨 SDK/Sample/AAR 覆盖规则 |
| `multilang-string-rules.md` | 多语言 `strings.xml` 存放约定、既有分散字符串告知、批量同步、品牌词替换和验证规则 |
| `android-platform-integration-rules.md` | 权限、通知、后台、WebView/JSBridge、Health Connect、Firebase、地图、签名发布和 manifest 合并规则 |
| `neat-freak-rules.md` | 洁癖/知识收尾规则，融合自 `KKKKhazix/khazix-skills/neat-freak`，用于文档、规则、记忆和工作区残留审计 |
| `r8-proguard-rules.md` | R8/ProGuard/missing class/keep 规则分析与修改边界 |
| 插件技能 `android-fast-workflow` | 任务速度、截图识别、编译速度、索引命名对齐的轻量路由技能 |
| `library-module-AGENTS.template.md` | 通用 Android library 模块规则 |
| `ble-module-AGENTS.template.md` | BLE/设备协议模块规则 |
| `chatkit-module-AGENTS.template.md` | 聊天 UI 组件模块规则 |
| `skin-support-module-AGENTS.template.md` | 皮肤/主题兼容模块规则 |

## 导入建议

- 推荐把 GitHub 最新版导入做成用户明确触发的动作，例如“更新 AndroidEasyRules”，不要配置成每次会话启动自动改写项目规则。
- 根目录只保留“路由与硬规则”，不要塞满所有业务细节。
- 每个重要模块放自己的 `AGENTS.md`，让更近的规则覆盖根规则。
- `MEMORY.md` 作为业务索引，新增业务目录、入口类、协议类、自定义 View 时同步更新。
- `AGENTS.md` 是唯一项目规则源，不要在任何厂商入口中并行维护完整规则副本。
- 推理与决策方法只通过独立插件 Skill 提供，不写入项目或个人全局规则。
- 截图还原、分支迁移、资源导入、自定义 View、录音 SDK/AAR、多语言同步、平台集成、洁癖收尾和 R8 混淆是高风险任务，建议保留对应独立规则文件并在根规则中引用。
- `neat-freak-rules.md` 只融合知识治理思想，不引入外部脚本、evals 或打开项目时的自动审计；来源项目采用 MIT License。
- 规则包修改后从技能目录运行 `python scripts/validate_android_easy_rules.py`，健康评分需达到 `A+` 或更高；目标项目导入前可用 importer 的 `--dry-run --strict` 检查缺失规则和未替换占位符。
- 如果目标项目已有规则，先合并用户偏好和项目约束，不要覆盖掉已有规则。

## 验证产物目录

- 验证过程产生的报告、截图、录屏、日志、临时脚本与测试数据，默认保存到当前项目根目录 `testdocs/<YYYY-MM-DD-任务>/`；此约定已明确保存位置，无需再次询问，用户明确指定其他位置时优先遵从。
- 根 `.gitignore` 使用 `/testdocs/` 忽略本地验证产物；首次产生材料时再创建目录，不生成占位文件。`docs/` 保留正式设计、协议和接入说明等长期文档；测试源码及需要版本管理的截图基准仍放在现有测试目录。
- 此约定只约束今后生成的验证产物；不自动迁移、删除或取消跟踪历史 `docs/` 内容，不修改已有暂存状态。发现历史材料时先说明，另获明确授权后再整理。

导入器自动保留并补充目标项目根 `.gitignore` 的 `/testdocs/` 忽略项；`--dry-run` 只预览，重复导入不重复添加。不预建 `testdocs/`，不修改 Git 索引。
