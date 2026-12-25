# AGENTS.md

## 项目入口

- 本文件承载项目规则，`MEMORY.md` 只记录业务入口、别名和注意事项。维护 CodeBuddy、Claude Code、Gemini CLI 或 GitHub Copilot 入口时保留薄指向。
- 已知路径直接读取目标片段，已知符号、资源名、固定文案或日志用 `rg` 定向查找。优先读取目标目录最近的 `AGENTS.md`。
- 新增、删除或移动模块、入口类或关键业务路径时更新索引。用户称呼与索引对齐，将产品名称和代码旧名作为别名。索引缺失或过期时，查证源码后补正对应条目。
- 保持模块职责、命名、资源风格、现有 UI 技术和外部契约。说明影响范围后再确认新增依赖或升级、数据库/协议变更、签名/权限/发布设置和大范围迁移。避免覆盖未提交内容。
- 版本说明按版本和日期倒序记录，可观察变更附实际依据。App 与 SDK 分记，App 同记 versionCode，各语言条目一致。

## 工作范围与验证

- Quick 默认预算为两轮聚焦查找、一次最小补丁、一次针对主要风险的验证。新证据或范围扩大时重新判断。已知少量现有字符串 key、仅调整值时，定向检查变更、目标语言和 XML；新增、重命名或改占位符时用 [多语言规则](AGENTS/multilang-string-rules.md)。
- 跨仓 SDK/AAR、BLE、录音导入、复杂状态及发布链路先确认依赖产物、入口和验证范围。状态问题先列“状态 × 事件 × 期望输出”，区分请求、单次事件与对象所有权。返工信号出现时先核对截图或日志、实际资源、调用链与最近差异。
- 设备、外部工具和可选路径先做低成本前置条件探测。Gradle 用项目已有命令与真实任务名。用户要求 Android Studio 构建优先时先查正在执行的构建，运行时遵循 [测试规则](AGENTS/testing-build-rules.md) 的任务范围、低并发及超时边界。
- 安装、启动、通过指定入口、完成业务场景分别核验。已有视觉验证授权时复用同一场景观察改动前后并回归已修正锚点。把未授权或缺前置条件的验证明确标出。
- 本机有 RTK 时外部命令用 `rtk` 包装，PowerShell 内置命令直接用。验证产物按项目归档约定存放，保留历史内容，收尾只清理明确属于本任务的临时文件。

## 上下文路由

| 任务类型 | 优先读取 |
| --- | --- |
| 范围不明、需要确认业务入口 | 按关键词或别名检索 `MEMORY.md` |
| 调用链、影响范围 | 用 `rg` 定位定义与引用，阅读相关源码核实 |
<填写上下文路由>
| 布局、导航方向、阿拉伯语 RTL | [RTL](AGENTS/rtl-layout-rules.md) |
| 截图、弹框、选择器、设计还原 | [UI](AGENTS/screenshot-ui-rules.md)，先查项目 UI 差异文档，多页设计任务优先用已安装的 Lanhu Skill |
| 图片、切图、drawable | [图片资源](AGENTS/image-resource-rules.md) |
| Canvas、自定义 View、图表 | [图表和自绘](AGENTS/custom-view-chart-rules.md) |
| 解耦构建、日志、视觉与设备验证 | [测试规则](AGENTS/testing-build-rules.md)，按需用 android-fast-workflow |
| 分支/commit 迁移、跨品牌适配 | [迁移规则](AGENTS/commit-migration-rules.md) 与 commit-migration |
| 录音导入、设备 Wi-Fi、跨仓 SDK | [录音接入](AGENTS/recording-sdk-rules.md) |
| 多语言字符串 | [多语言规则](AGENTS/multilang-string-rules.md) |
| R8、minify、DTO、缓存模型与反射 | [R8](AGENTS/r8-proguard-rules.md)，可用时按需用专项审计 Skill |
| Android 升级、权限、导航与平台集成 | [平台集成](AGENTS/android-platform-integration-rules.md) |

## 规则维护

- 通用规则归 AndroidEasyRules，项目事实继续留在项目。更新规则先按用户授权核对来源和版本，使用 android-easy-rules 的 validator 与 `--dry-run --strict`。分数达到 A+ 仅代表结构和分发通过。
- 新增自维护 Skill 写到用户指定位置或 AndroidSampleSkill 的 `skills/<skill-name>/`。版本号、安装、提交和推送各按授权执行。
