# Import Protocol

本文件定义如何把本目录的规则模板导入到另一个 Android 项目。

## 触发语句

当用户在其他项目里说以下类似请求时，按本协议执行：

- “导入这个目录的规则”
- “导入 `<规则包路径>`”
- “使用这套 AGENTS 规则模板”
- “把这个 AGENTS 规则包应用到当前项目”
- “导入 AndroidEasyRules 插件”
- “从 `ahiwey/AndroidEasyRules` 更新规则”
- “从 `https://github.com/ahiwey/AndroidEasyRules.git` 导入最新版规则”
- “生成 Codex 的 AGENTS.md 和 Claude、Gemini、GitHub Copilot 的薄入口”
- “同步 Codex、Claude、WorkBuddy 的个人全局规则”

## 总原则

- 导入规则时必须适配目标项目，不要机械复制。
- 从 GitHub 更新规则必须由用户明确触发；不要在打开项目或会话启动时无确认自动拉取并写入文件。
- 个人全局规则同步默认关闭；只有用户明确要求并传入 `--global-hosts` 时才修改用户目录，先用 `--dry-run --strict` 预览。
- 目标项目已有 `AGENTS.md`、`CLAUDE.md`、`GEMINI.md`、`.github/copilot-instructions.md`、`CODEBUDDY.md`、`MEMORY.md` 或模块规则时，必须先读取并合并，不要覆盖用户已有偏好。
- 保留目标项目自己的协作偏好、语言要求、测试偏好、构建命令、模块职责和安全约束。
- 模板中的占位符必须替换为目标项目实际信息。
- 不要把源项目名称、源分支名、源包名、源 flavor、具体业务索引或品牌资源写入其他项目，除非目标项目确实使用它们。
- `reasoning-playbooks.md` 仅供插件内独立 Skill 使用，不随项目规则包导入，也不进入个人全局规则。
- 规则包使用 `VERSION` 中的严格 SemVer。项目标记段来自 `project-managed-rules.md`，新项目根的其他部分来自 `root-AGENTS.template.md`。来源比目标项目、模块或本次所选全局规则旧时，导入在写入前停止。
- 普通项目导入不得写入用户级版本检查器；只有用户显式传入 `--global-hosts` 时，才同步 `~/.android-easy-rules/check_version.py` 和本机 `VERSION`。
- 版本检查只提醒、不自动更新；远端检查失败时继续使用本机或历史缓存，不阻断当前任务。

## 导入前必须收集的信息

直接读取已知配置文件，用 `rg` 定向查找其余信息。业务入口不明时，先按关键词检索已有的 `MEMORY.md`。

- 当前项目根目录、当前分支、工作区状态。
- `settings.gradle` / `settings.gradle.kts` 中启用的模块。
- 根 `build.gradle` / `build.gradle.kts`、`gradle.properties` 中的 AGP、Kotlin、SDK 配置。
- 主 app 模块名、applicationId、namespace、flavor、debug assemble 任务。
- 主代码包路径。
- 资源目录：`layout`、`drawable`、`mipmap*`、`values*`、`assets`。
- 是否存在 BLE、SDK、本地 AAR/JAR、Chat UI、skin/theme、WebView/JSBridge、Health/Google/Firebase 等模块。
- 是否已有测试目录和常用测试任务。
- 是否已有 `AGENTS.md`、`MEMORY.md`、`CLAUDE.md`、`GEMINI.md`、`.github/copilot-instructions.md`、`CODEBUDDY.md` 或其他规则文件。

## 导入步骤

1. 读取本目录 `README.md` 和 `IMPORT.md`。
2. 查看目标项目已有规则文件，提取用户偏好和硬约束。
3. 如果用户要求从 GitHub 最新版更新，先 clone/pull `https://github.com/ahiwey/AndroidEasyRules.git` 到本地缓存目录，再从缓存仓库运行 importer；不要把缓存仓库路径写入目标项目规则。
4. 如用户要求同步个人全局规则，使用 `--global-hosts codex,claude,workbuddy`，从 `global-AGENTS.md` 合并标记段；不要把项目业务索引写进全局规则。
5. 根据目标项目结构选择模板：
   - 根规则：`root-AGENTS.template.md`
   - 主 app：`android-app-AGENTS.template.md`
   - 项目索引：`MEMORY.template.md`
   - 通用库：`library-module-AGENTS.template.md`
   - BLE/设备 SDK：`ble-module-AGENTS.template.md`
   - Chat UI：`chatkit-module-AGENTS.template.md`
   - skin/theme：`skin-support-module-AGENTS.template.md`
6. 生成或合并根 `AGENTS.md`，通过项目标记段统一更新定位规则。
7. 生成或合并 `MEMORY.md`。升级时只迁移能确认来自旧模板的定位条款，保留项目手写规则和业务索引。
8. 给重要模块生成或合并模块级 `AGENTS.md`。
9. 保留独立规则文件到目标项目的 `AGENTS/` 目录：
   - `commit-migration-rules.md`
   - `screenshot-ui-rules.md`
   - `image-resource-rules.md`
   - `custom-view-chart-rules.md`
   - `testing-build-rules.md`
   - `recording-sdk-rules.md`
   - `multilang-string-rules.md`
   - `android-platform-integration-rules.md`
   - `neat-freak-rules.md`
   - `r8-proguard-rules.md`
10. 替换所有占位符。
11. 检查生成内容是否仍包含源项目名称、源包名、源 flavor、真实本地缓存路径或无关业务；`%USERPROFILE%` 这类泛化变量可用于 GitHub 更新说明。
12. 以 `AGENTS.md` 为唯一完整规则源；生成或合并 `CLAUDE.md`、`GEMINI.md` 和 `.github/copilot-instructions.md` 薄入口。`CODEBUDDY.md` 不存在时不创建，存在时只合并指向 `AGENTS.md` 的标记段。
13. 最终说明生成了哪些文件、哪些规则来自已有项目、哪些需要用户确认。

## 多 AI 入口约定

- Codex、Kimi Code、Qoder 和未配置 `CODEBUDDY.md` 的 CodeBuddy 直接读取根 `AGENTS.md`。
- Claude Code 使用薄 `CLAUDE.md`；Gemini CLI 使用包含 `@./AGENTS.md` 的薄 `GEMINI.md`；GitHub Copilot 使用 `.github/copilot-instructions.md` 引用根规则。
- WorkBuddy/CodeBuddy 在项目根没有 `CODEBUDDY.md` 时兼容加载 `AGENTS.md`；已有 `CODEBUDDY.md` 时，只合并指向 `AGENTS.md` 的标记段。
- importer 默认只修改目标项目。显式传入 `--global-hosts` 后，才按选择合并 `%USERPROFILE%\.codex\AGENTS.md`、`%USERPROFILE%\.claude\CLAUDE.md`、`%USERPROFILE%\.codebuddy\CODEBUDDY.md`。

## AGENTS.md 适配要求

根 `AGENTS.md` 应包含：

- 沟通语言和协作偏好。
- 已知路径直接读取，已知符号或资源用 `rg`，业务入口不明时按关键词或别名查 `MEMORY.md`。
- 模块级 `AGENTS.md` 优先规则。
- 分析调用链和影响范围时，用 `rg` 定位定义与引用，再读源码核实。
- 截图/UI/图片资源规则入口。
- commit/branch 迁移规则入口，明确使用 `$commit-migration`。
- 录音 SDK/AAR、多语言文案、平台集成和 R8/ProGuard 规则入口。
- 洁癖/知识收尾规则入口，明确规则同步不等于自动清场。
- 测试与构建规则入口。
- 修改边界和禁止项。
- 明确 `AGENTS.md` 是唯一完整项目规则源，所有厂商入口只引用它，不复制完整规则。

不要把全部业务索引塞进根 `AGENTS.md`；业务索引放入 `MEMORY.md`。

## MEMORY.md 适配要求

`MEMORY.md` 必须根据目标项目生成，不能照搬模板或源项目内容。

至少包含：

- 使用规则。
- 刷新硬规则。
- 快速路由表。
- 模块索引。
- 主 app 目录索引。
- 业务关键词导航。
- 构建与依赖记忆。
- 高风险改动清单。

如果目标项目业务复杂，按业务域继续细化，例如：

- 设备/BLE
- 首页/健康
- 账号/登录
- 聊天/消息
- WebView/H5
- 地图/定位
- 图片/相册/文件传输
- 支付/订阅
- 推送/通知

## 模块 AGENTS.md 适配要求

为以下模块优先生成局部规则：

- 主 app 模块。
- BLE/设备 SDK 模块。
- Chat/UI 组件模块。
- skin/theme 兼容模块。
- 业务复杂且目录独立的 library 模块。

模块规则应聚焦模块职责、风险点、资源约束、验证命令，不重复根规则。

## 迁移规则要求

如果目标项目涉及多品牌、多分支或从其他提交迁移功能，必须导入 `commit-migration-rules.md`，并在根 `AGENTS.md` 中写明：

- 迁移 commit、commit range、branch diff、其他品牌分支功能时必须使用 `$commit-migration`。
- 不默认 `checkout`、`cherry-pick`、`rebase`。
- 只修改当前分支。
- 做 Android-aware adaptation。

## 截图/UI 规则要求

如果目标项目常由截图、效果图或 UI 设计图驱动开发，必须导入：

- `screenshot-ui-rules.md`
- `image-resource-rules.md`
- `custom-view-chart-rules.md`（如果有自定义 View 或图表）

并在 app 模块规则中写明：

- 先视觉解析，再实现，最后说明截图验证或编译验证结果。
- 优先找项目相似页面和资源。
- 不能运行模拟器/真机时，最终回复必须说明未做视觉截图验证。

## 测试与构建规则要求

必须导入 `testing-build-rules.md`，并把模板命令替换成目标项目真实命令。

例如：

- `./gradlew :app:assembleDebug`
- `./gradlew :app:assemble<Flavor>Debug`
- `./gradlew :app:test<Flavor>DebugUnitTest`
- `./gradlew :<module>:assembleDebug`

不要保留不存在的 flavor 或模块名。

## Android 平台集成规则要求

必须导入 `android-platform-integration-rules.md`，并在根 `AGENTS.md` 中写明：

- 权限、通知、后台任务、WebView/JSBridge、Health Connect、Firebase、地图、签名发布和 manifest 合并任务先参考该规则。
- importer 可从 Gradle、manifest、assets 和常见依赖关键词推断平台集成信号，但不能据此自动改依赖、签名、密钥或发布配置。
- 平台配置类改动必须优先说明影响范围和最小验证；规则/文档改动只做脚本和 dry-run 验证，不默认跑 Gradle。
- 任务速度、截图识别、编译验证收敛或索引命名不一致时，优先使用插件技能 `android-fast-workflow`，再按目标项目规则选择最小上下文和最小验证。

## 洁癖收尾规则要求

必须导入 `neat-freak-rules.md`，并在根 `AGENTS.md` 中写明：

- 用户要求 `neat-freak`、`洁癖`、知识收尾、规则同步、文档同步或 workspace 残留审计时，参考该规则。
- 文档/规则同步只处理当前任务授权范围，不默认扩大到整个 workspace。
- 删除分支、worktree、临时库、中间产物、旧副本或调试脚本前，必须先汇报候选，等待用户看完结果后再次明确确认。
- `neat-freak-rules.md` 融合自 `https://github.com/KKKKhazix/khazix-skills/tree/main/neat-freak`，按 MIT License 来源说明保留引用；不要把外部 scripts/evals 作为目标项目依赖。

## 禁止项

- 不要机械复制源项目的 `MEMORY.md`。
- 不要把源项目业务名、品牌名、包名、flavor、签名配置、隐私协议、google-services 文件规则写入目标项目。
- 不要覆盖目标项目已有用户偏好。
- 不要默认新增插件或依赖。
- 不要为了让规则“完整”创建无关模块规则。

## 最终回复要求

导入完成后，回复应包含：

- 新增或修改的规则文件列表。
- 已识别的目标项目模块。
- 已替换的项目专属信息，例如包名、flavor、构建命令。
- 没有生成某些模块规则的原因。
- AndroidEasyRules validator 健康评分；应达到 `A+` 或更高，低于 `A+` 时继续修正后再交付。
- 是否需要用户补充业务索引或确认构建命令。

规则包维护者还应从技能目录运行 `python scripts/validate_android_easy_rules.py`；导入验证可使用技能目录下的 `scripts/import_android_easy_rules.py <target> --dry-run --strict`，让缺失规则或未替换占位符直接失败。validator 必须输出 `health_grade=A+` 或更高。

## 验证产物目录

- 验证过程产生的报告、截图、录屏、日志、临时脚本与测试数据，默认保存到当前项目根目录 `testdocs/<YYYY-MM-DD-任务>/`；此约定已明确保存位置，无需再次询问，用户明确指定其他位置时优先遵从。
- 根 `.gitignore` 使用 `/testdocs/` 忽略本地验证产物；首次产生材料时再创建目录，不生成占位文件。`docs/` 保留正式设计、协议和接入说明等长期文档；测试源码及需要版本管理的截图基准仍放在现有测试目录。
- 此约定只约束今后生成的验证产物；不自动迁移、删除或取消跟踪历史 `docs/` 内容，不修改已有暂存状态。发现历史材料时先说明，另获明确授权后再整理。

导入器自动保留并补充目标项目根 `.gitignore` 的 `/testdocs/` 忽略项；`--dry-run` 只预览，重复导入不重复添加。不预建 `testdocs/`，不修改 Git 索引。
