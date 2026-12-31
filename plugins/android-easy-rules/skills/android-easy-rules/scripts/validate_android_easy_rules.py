#!/usr/bin/env python3
"""Validate the AndroidEasyRules pack with standard-library checks and a fixture import."""

from __future__ import annotations

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory


SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
PLUGIN_SKILLS_DIR = SKILL_DIR.parent
PACK_DIR = SKILL_DIR / "assets" / "rules-pack"
EXPECTED_RULES_VERSION = "0.8.7"
EXPECTED_RULES_VERSION_MARKER = f"<!-- ANDROID_EASY_RULES_VERSION: {EXPECTED_RULES_VERSION} -->"
sys.path.insert(0, str(SCRIPT_DIR))
import import_android_easy_rules as importer  # noqa: E402
import check_android_easy_rules_version as version_checker  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def snapshot_tree(root: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def validate_static_pack() -> None:
    rtl_name = "rtl-layout-rules.md"
    require(rtl_name in importer.RULE_FILES, "RTL rules are not registered for import")
    for filename in ("root-AGENTS.template.md", "android-app-AGENTS.template.md", "chatkit-module-AGENTS.template.md",
                     "screenshot-ui-rules.md", "image-resource-rules.md", "custom-view-chart-rules.md",
                     "testing-build-rules.md"):
        require(rtl_name in read(PACK_DIR / filename), f"{filename}: missing default RTL route")
    require(rtl_name in importer.generated_agents_section(), "existing projects do not receive the RTL route")
    require(rtl_name in read(PLUGIN_SKILLS_DIR / "android-fast-workflow" / "SKILL.md"),
            "fast workflow bypasses the RTL checkpoint")
    rtl_rules = read(PACK_DIR / rtl_name)
    for token in ("RTL-01", "RTL-02", "RTL-03", "RTL-04", "RTL-05", "RTL-06", "RTL-07",
                  "每次新增或修改", "未跟踪", "setPaddingRelative", "时间轴", "日期身份",
                  "firstStrongLtr", "translatable=false", "supportsRtl = true", "LayoutDirection.RTL",
                  "取消", "未验证", "代表案例回放"):
        require(token in rtl_rules, f"RTL contract is incomplete: {token}")
    for filename in ('screenshot-ui-rules.md', 'testing-build-rules.md'):
        text = read(PACK_DIR / filename)
        for token in ('仅静态检查', 'Paparazzi', '不运行 Paparazzi、ADB/设备探测'):
            require(token in text, f'{filename}: missing explicit visual acceptance boundary: {token}')
    for filename, tokens in {
        'screenshot-ui-rules.md': ('原分辨率', '左标签右数值', '实际布局/代码绑定'),
        'image-resource-rules.md': ('只复制到 res 不等于应用完成', 'not_found_in_scope', '指标/强调色'),
        'custom-view-chart-rules.md': ('柱宽/柱距', '非零数据分开验收', '新录 baseline'),
    }.items():
        for token in tokens:
            require(token in read(PACK_DIR / filename), f'{filename}: missing visual evidence rule: {token}')
    skill_text = read(SKILL_DIR / "SKILL.md")
    fast_workflow = read(PLUGIN_SKILLS_DIR / "android-fast-workflow" / "SKILL.md")
    karpathy_skill_dir = PLUGIN_SKILLS_DIR / "karpathy-guidelines"
    karpathy_skill = read(karpathy_skill_dir / "SKILL.md")
    karpathy_openai = read(karpathy_skill_dir / "agents" / "openai.yaml")
    reasoning_skill_dir = PLUGIN_SKILLS_DIR / "reasoning-playbooks"
    reasoning_skill = read(reasoning_skill_dir / "SKILL.md")
    reasoning_openai = read(reasoning_skill_dir / "agents" / "openai.yaml")
    require(skill_text.startswith("---\n"), "SKILL.md is missing YAML frontmatter")
    frontmatter = skill_text.split("---\n", 2)[1]
    keys = [line.split(":", 1)[0].strip() for line in frontmatter.splitlines() if ":" in line]
    require(keys == ["name", "description"], "SKILL.md frontmatter must only contain name and description")
    require("AndroidEasyRules" in skill_text and "AGENTS" in skill_text, "SKILL.md trigger description is incomplete")
    require("Export Rule Improvements" in skill_text, "rule improvement export workflow is missing")
    require(fast_workflow.startswith("---\n"), "android-fast-workflow is missing YAML frontmatter")
    fast_frontmatter = fast_workflow.split("---\n", 2)[1]
    fast_keys = [line.split(":", 1)[0].strip() for line in fast_frontmatter.splitlines() if ":" in line]
    require(fast_keys == ["name", "description"], "android-fast-workflow frontmatter must only contain name and description")
    for token in ("screenshot recognition", "compile/build speed", "MEMORY.md name mismatch"):
        require(token in fast_workflow, f"android-fast-workflow trigger is missing: {token}")
    fast_dir = PLUGIN_SKILLS_DIR / "android-fast-workflow"
    for document in [fast_dir / "SKILL.md", *sorted((fast_dir / "references").glob("*.md"))]:
        for target in re.findall(r"(?<!!)\[[^\]]+\]\(([^)]+)\)", read(document)):
            if re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", target):
                continue
            local_path = target.split("#", 1)[0]
            require((document.parent / local_path).is_file(),
                    f"{document.name}: missing local reference: {target}")
    require(karpathy_skill.startswith("---\n"), "karpathy-guidelines is missing YAML frontmatter")
    karpathy_frontmatter = karpathy_skill.split("---\n", 2)[1]
    karpathy_keys = [
        line.split(":", 1)[0].strip()
        for line in karpathy_frontmatter.splitlines()
        if ":" in line
    ]
    require(
        karpathy_keys == ["name", "description"],
        "karpathy-guidelines frontmatter must only contain name and description",
    )
    for token in ("enhanced task brief", "user interviewing", "proposal before implementation"):
        require(token in karpathy_skill, f"karpathy-guidelines trigger is missing: {token}")
    for token in ("默认提示词增强", "优化提示词", "两阶段交付", "直接做"):
        require(token in karpathy_skill, f"karpathy-guidelines workflow is missing: {token}")
    for key in ("display_name:", "short_description:", "default_prompt:"):
        require(key in karpathy_openai, f"karpathy-guidelines openai.yaml is missing {key}")
    require("先方案后实施" in karpathy_openai, "karpathy-guidelines prompt gate is missing")
    require(reasoning_skill.startswith("---\n"), "reasoning-playbooks is missing YAML frontmatter")
    reasoning_frontmatter = reasoning_skill.split("---\n", 2)[1]
    reasoning_keys = [
        line.split(":", 1)[0].strip()
        for line in reasoning_frontmatter.splitlines()
        if ":" in line
    ]
    require(
        reasoning_keys == ["name", "description"],
        "reasoning-playbooks frontmatter must only contain name and description",
    )
    for token in ("常见Prompt", "思考菜单", "$reasoning-playbooks"):
        require(token in reasoning_skill, f"reasoning skill trigger is missing: {token}")
    for key in ("display_name:", "short_description:", "default_prompt:"):
        require(key in reasoning_openai, f"reasoning-playbooks openai.yaml is missing {key}")
    require(
        "$reasoning-playbooks" in reasoning_openai,
        "reasoning-playbooks default prompt must invoke the skill",
    )

    for name in importer.RULE_FILES:
        path = PACK_DIR / name
        require(path.is_file(), f"missing rule file: {name}")
        text = read(path)
        require("\ufffd" not in text, f"invalid UTF-8 replacement character: {name}")
    require(
        "reasoning-playbooks.md" not in importer.RULE_FILES,
        "reasoning playbooks must not be copied by the importer",
    )

    global_rules = read(PACK_DIR / "global-AGENTS.md")
    root_rules = read(PACK_DIR / "root-AGENTS.template.md")
    testing_rules = read(PACK_DIR / "testing-build-rules.md")
    screenshot_rules = read(PACK_DIR / "screenshot-ui-rules.md")
    custom_view_rules = read(PACK_DIR / "custom-view-chart-rules.md")
    ble_rules = read(PACK_DIR / "ble-module-AGENTS.template.md")
    reasoning_rules = read(PACK_DIR / "reasoning-playbooks.md")
    memory_template = read(PACK_DIR / "MEMORY.template.md")
    import_rules = read(PACK_DIR / "IMPORT.md")
    readme = read(PACK_DIR / "README.md")
    rules_version = read(PACK_DIR / "VERSION").strip()
    require(rules_version == EXPECTED_RULES_VERSION, f"rules-pack VERSION is not {EXPECTED_RULES_VERSION}")
    require(importer.read_rules_version(PACK_DIR) == rules_version, "importer VERSION parsing failed")
    require(
        (SCRIPT_DIR / "check_android_easy_rules_version.py").is_file(),
        "version checker script is missing",
    )

    managed_rules = importer.generated_agents_section()
    for content, limit, owner in (
        (global_rules, 4_000, "global rules"),
        (root_rules, 8_000, "root template"),
        (managed_rules, 5_000, "project managed rules"),
    ):
        require(len(content.encode("utf-8")) <= limit, f"{owner}: scope or size grew beyond its budget")
        require(not re.search(r"\bgpt-\d", content, flags=re.IGNORECASE), f"{owner}: model routing pins a model version")
        require("每个新任务" not in content and "新任务首轮" not in content, f"{owner}: routine version checks returned")
    for token in ("只读可直接", "用户说“直接做”", "写入任务默认先给方案", "按需读专项", "新增键、值和用途",
                  "未获授权不运行 Paparazzi", "不探测、安装或操作设备", "1–3 条", "最多 5 条", "各限 20 字"):
        require(token in global_rules, f"global fallback contract is missing {token}")
    for label, rules in (("global", global_rules), ("project", managed_rules)):
        require(rules.count("$code-review") == 1, f"{label}: expected one code-review trigger")
    for label, rules in (("global", global_rules), ("project", managed_rules), ("testing", testing_rules)):
        for token in ("历史版本 Bug", "目标 App", "Git 发布 Tag", "忽略未打 Tag 的中间版本"):
            require(token in rules, f"{label}: historical App version rule is missing {token}")

    reasoning_methods = (
        "苏格拉底式提问",
        "双层解释法",
        "反向拆解",
        "横纵分析法",
        "事实核查",
        "专家视角会诊",
        "第一性原理",
        "跨领域借解",
        "双向钢人论证",
        "最小实验",
        "隐藏天赋探索",
        "人生设计",
    )
    for method in reasoning_methods:
        require(method in reasoning_rules, f"reasoning playbook is missing: {method}")
        require(method in reasoning_skill, f"reasoning skill menu is missing: {method}")
    require("仅在用户明确要求" in reasoning_rules, "sensitive self-exploration opt-in is missing")
    require("不自动创建子代理" in reasoning_rules, "expert-view delegation boundary is missing")
    require("AGENTS/reasoning-playbooks.md" not in root_rules, "root reasoning route must not be imported")
    require(
        "AGENTS/reasoning-playbooks.md" not in importer.generated_agents_section(),
        "generated reasoning route must not be imported",
    )
    require("推理与决策方法路由" not in global_rules, "global reasoning route must not be imported")
    for text, label in (
        (reasoning_rules, "reasoning-playbooks.md"),
    ):
        for token in ("常见Prompt", "思考菜单"):
            require(token in text, f"unified reasoning entry is missing from {label}: {token}")
    for text, label in (
        (global_rules, "global-AGENTS.md"),
        (root_rules, "root-AGENTS.template.md"),
        (importer.generated_agents_section(), "generated_agents_section"),
    ):
        for token in ("常见Prompt", "思考菜单", "推理与决策方法路由"):
            require(token not in text, f"reasoning route leaked into {label}: {token}")

    require("Quick 默认预算" in root_rules, "Quick execution budget is missing")
    require("用户称呼与索引对齐" in root_rules, "index naming alignment rule is missing")
    for token in ("已知路径直接读取", "按关键词或别名检索 `MEMORY.md`", "用 `rg` 定位定义与引用", "查证源码后补正"):
        require(token in root_rules, f"project lookup guidance is missing: {token}")
    require("实现与构建信息以当前源码和 Gradle 配置为准" in memory_template, "index lacks source verification")
    require("android-fast-workflow" in root_rules, "fast workflow skill routing is missing")
    require("状态 × 事件 × 期望输出" in root_rules, "state transition matrix rule is missing")
    require("返工信号" in root_rules, "project rework evidence loop is missing")
    require("低成本前置条件探测" in root_rules, "project command precondition probe is missing")
    require("时间语义表" in ble_rules and "currDay" in ble_rules, "cross-day time semantics rule is missing")
    require("Rework:" in fast_workflow, "fast workflow rework route is missing")
    require("别名与索引命名" in memory_template, "MEMORY alias table is missing")
    require("热点页面索引模板" in memory_template, "hot page index template is missing")
    require("截图识别提效" in screenshot_rules, "screenshot recognition efficiency rules are missing")
    require("同场景截图" in screenshot_rules, "same-scene visual regression rule is missing")
    require("process<Flavor>DebugResources" in testing_rules, "focused resource task is missing")
    require("编译速度优化" in testing_rules, "compile speed optimization rules are missing")
    require("Android Studio 构建优先" in testing_rules, "Android Studio build priority rules are missing")
    require("常驻但空闲的 daemon" in global_rules, "active Gradle detection rule is missing")
    require("--max-workers=1 --no-parallel" in testing_rules, "low-contention Gradle flags are missing")
    require("gradlew --stop" in testing_rules, "shared Gradle daemon protection is missing")
    require("不重跑同一命令" in testing_rules, "Gradle timeout retry guard is missing")
    require("不默认运行 Gradle" in screenshot_rules, "screenshot Quick validation rule is missing")
    require("不加载通用 UI/UX 流程" in custom_view_rules, "custom View Quick routing is missing")
    require("绘制契约" in custom_view_rules, "custom View drawing contract is missing")
    require("上一轮视觉修改已失败" in testing_rules, "visual rework build exception is missing")
    for text, label in ((import_rules, "IMPORT.md"), (readme, "README.md")):
        require("A+" in text and "health" in text.lower() or "健康评分" in text, f"A+ health scoring guidance is missing in {label}")
        require("WorkBuddy" in text and "AGENTS.md" in text, f"WorkBuddy import guidance is missing in {label}")
        require("暂无已验证" not in text, f"outdated WorkBuddy guidance remains in {label}")
        require("--global-hosts" in text and ".codebuddy" in text, f"global host guidance is missing in {label}")

    require("@./AGENTS.md" in importer.gemini_entry(), "Gemini thin entrypoint is invalid")
    require("@../AGENTS.md" in importer.copilot_entry(), "Copilot thin entrypoint is invalid")
    require("AGENTS.md" in importer.codebuddy_entry(), "CodeBuddy thin entrypoint is invalid")
    require(
        importer.parse_global_hosts("codex,claude,workbuddy,codex") == ["codex", "claude", "workbuddy"],
        "global host parsing or deduplication is invalid",
    )
    try:
        importer.parse_global_hosts("unknown")
    except ValueError:
        pass
    else:
        raise AssertionError("unsupported global host was accepted")

    source_specific = re.compile(
        r"E:\\工作相关|D:\\Project\\(?:Android|SDKSample)|C:\\Users\\(?!<)[^\\\r\n]+|app_android_2025|Lib_SDK_BLE|ringchatkit|QRing_00[34]",
        re.IGNORECASE,
    )
    for path in PACK_DIR.glob("*.md"):
        require(not source_specific.search(read(path)), f"source-specific text remains in {path.name}")

    plugin = json.loads(read(SKILL_DIR.parent.parent / ".codex-plugin" / "plugin.json"))
    require(plugin["name"] == "android-easy-rules", "plugin name is inconsistent")
    require(plugin["version"] == EXPECTED_RULES_VERSION, f"expected plugin version {EXPECTED_RULES_VERSION}")
    require("./skills/" in plugin["skills"], "plugin skills path is missing")
    require(plugin["interface"]["defaultPrompt"], "plugin default prompt is empty")
    require("常见Prompt" in plugin["interface"]["defaultPrompt"], "plugin menu entry is missing")
    require("增强提示词" in plugin["interface"]["defaultPrompt"], "plugin prompt-enhancement entry is missing")

    openai = read(SKILL_DIR / "agents" / "openai.yaml")
    for key in ("display_name:", "short_description:", "default_prompt:"):
        require(key in openai, f"agents/openai.yaml is missing {key}")
    require("$android-easy-rules" in openai, "agents/openai.yaml default prompt must invoke the skill")


def create_fixture(root: Path) -> None:
    write(
        root / "settings.gradle.kts",
        '''rootProject.name = "android-easy-rules-fixture"
include(":app", ":ble-core", ":chatkit", ":skin-support", ":common")
''',
    )
    write(root / "build.gradle.kts", "plugins { }\n")
    write(
        root / "app" / "build.gradle.kts",
        '''plugins {
    id("com.android.application")
}
android {
    namespace = "com.example.fixture"
    defaultConfig { applicationId = "com.example.fixture" }
    productFlavors { create("demo") { } }
}
dependencies {
    implementation("androidx.compose.ui:ui:1.0")
    implementation("androidx.navigation:navigation-compose:1.0")
    implementation("androidx.room:room-runtime:1.0")
    implementation("androidx.work:work-runtime:1.0")
    implementation("com.google.firebase:firebase-analytics:1.0")
    implementation("androidx.health.connect:connect-client:1.0")
    implementation("com.google.android.gms:play-services-maps:1.0")
}
''',
    )
    write(
        root / "app" / "src" / "main" / "AndroidManifest.xml",
        '''<manifest>
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
    <uses-permission android:name="android.permission.BLUETOOTH_CONNECT" />
    <application><service android:name=".SyncService" /></application>
</manifest>
''',
    )
    write(root / "app" / "src" / "main" / "assets" / "index.html", "<html></html>\n")
    write(root / "app" / "src" / "main" / "java" / "com" / "example" / "fixture" / "MainActivity.kt", "class MainActivity\n")

    for module, plugin in (
        ("ble-core", "com.android.library"),
        ("chatkit", "com.android.library"),
        ("skin-support", "com.android.library"),
        ("common", "com.android.library"),
    ):
        write(root / module / "build.gradle.kts", f'plugins {{ id("{plugin}") }}\n')
        write(root / module / "src" / "main" / "Placeholder.kt", "class Placeholder\n")


def create_multidimension_flavor_fixture(root: Path) -> None:
    write(
        root / "settings.gradle.kts",
        '''rootProject.name = "android-easy-rules-multidim"
include(":mobile")
''',
    )
    write(
        root / "mobile" / "build.gradle.kts",
        '''plugins {
    id("com.android.application")
}
android {
    namespace = "com.example.multidim"
    defaultConfig { applicationId = "com.example.multidim" }
    flavorDimensions += listOf("brand", "market")
    productFlavors {
        create("demo") { dimension = "brand" }
        create("china") { dimension = "market" }
    }
}
''',
    )
    write(
        root / "mobile" / "src" / "main" / "java" / "com" / "example" / "multidim" / "MainActivity.kt",
        "class MainActivity\n",
    )


def validate_verification_artifacts() -> None:
    for text in (read(PACK_DIR / "global-AGENTS.md"), importer.generated_agents_section()):
        require(all(token in text for token in ("testdocs/<YYYY-MM-DD-任务>/", "/testdocs/")),
                "global or existing-project import omits the verification destination")
    for name in ("testing-build-rules.md", "screenshot-ui-rules.md"):
        require("testdocs/" in read(PACK_DIR / name), f"{name}: verification artifacts have no destination")
    testing_rules = read(PACK_DIR / "testing-build-rules.md")
    for token in ("无需再次询问", "截图基准", "不修改已有暂存状态"):
        require(token in testing_rules, f"testing-build-rules.md: missing preservation rule {token}")
    cases = (
        None,
        b"",
        b"# Existing ignores\n/build/",
        b"# Existing ignores\r\n/build/\r\n",
        b"\xef\xbb\xbf# Existing ignores\r\n/build/\r\n",
        b"/testdocs/\n",
        b"# /testdocs/\n!keep.txt\n",
        b"/testdocs/\n!/testdocs/\n!/testdocs/keep.txt\n",
    )
    for original in cases:
        with TemporaryDirectory(prefix="android-easy-rules-artifacts-") as temp:
            target = Path(temp)
            path = target / ".gitignore"
            write(target / "docs" / "existing.md", "Keep historical documentation.\n")
            if original is not None:
                path.write_bytes(original)
            before = snapshot_tree(target)
            importer.ensure_verification_gitignore(target, dry_run=True)
            require(snapshot_tree(target) == before, "ignore dry-run changed existing files")
            importer.ensure_verification_gitignore(target, dry_run=False)
            merged = path.read_bytes()
            require(merged.startswith(original or b""), "existing ignore bytes were changed")
            require("/testdocs/" in merged.decode("utf-8-sig").splitlines(), "root verification ignore missing")
            if original == b"/testdocs/\n":
                require(merged == original, "existing root ignore was duplicated")
            if original and b"\r\n" in original:
                require(b"\n" not in merged.replace(b"\r\n", b""), "ignore newline style changed")
            once = snapshot_tree(target)
            importer.ensure_verification_gitignore(target, dry_run=False)
            require(snapshot_tree(target) == once, "ignore merge is not idempotent")
            require(read(target / "docs" / "existing.md") == "Keep historical documentation.\n",
                    "historical documentation was modified")
            require(not (target / "testdocs").exists(), "import created an unused artifact directory")
    print("Verification artifacts: destination, preservation, dry-run and ignore idempotence passed")


def require_managed_project_rules(rules: str) -> None:
    blocks = list(importer.MARKED_SECTION_RE.finditer(rules))
    require(len(blocks) == 1, "project must contain exactly one managed block")
    managed = blocks[0].group()
    require(importer.generated_agents_section() in managed, "project rules differ from the canonical managed asset")
    require(len(managed.encode("utf-8")) <= 5_000, "project managed block exceeds its total budget")
    contracts = {
        "项目定位": ("入口不明查 `MEMORY.md`", "调用链用 `rg` 查引用并读源码核实"),
        "任务授权": ("只读任务直接查证", "写入默认方案确认", "Quick", "直接做",
                 "优化提示词", "先采访我", "先给方案", "范围扩大时先确认"),
        importer.THREAD_TITLE_HEADING: ("[模块] 问题描述", "⏳", "仅在标题需变更时设置并回读"),
        importer.GIT_MESSAGE_HEADING: ("未提交的内容", "git信息", "只读 Git", "暂存、未暂存",
                                     "未忽略的未跟踪", "一条中文提交信息", "App/SDK 版本号",
                                     "1–3 条", "最多 5 条", "各限 20 字"),
        importer.BRANCH_VERSION_HEADING: ("分支实际变更后", "失败或分支未变时跳过", "check_version.py",
                                         "status=notify", "不自动拉取或导入"),
        importer.SKILL_REVIEW_HEADING: ("最多复盘一次", "可归因", "验证副本", "现行、候选、禁用", "独立用例"),
    }
    for owner, tokens in contracts.items():
        for token in tokens:
            require(token in managed, f"{owner}: fixture lacks {token}")
        if owner.startswith("## "):
            require(managed.count(owner) == 1 and rules.count(owner) == 1,
                    f"{owner}: rule belongs in the managed block exactly once")


def validate_fixture_import() -> None:
    with TemporaryDirectory(prefix="android-easy-rules-") as temp:
        target = Path(temp)
        user_home = target / "unused-user-home"
        create_fixture(target)
        before_dry_run = snapshot_tree(target)
        importer.import_rules(
            target,
            PACK_DIR,
            dry_run=True,
            strict=True,
            user_home=user_home,
        )
        require(before_dry_run == snapshot_tree(target), "dry-run modified the fixture")

        importer.import_rules(
            target,
            PACK_DIR,
            dry_run=False,
            strict=True,
            user_home=user_home,
        )
        require(not user_home.exists(), "ordinary project import wrote user-level files")
        require("/testdocs/" in read(target / ".gitignore").splitlines(), "project ignore was not imported")

        root_agents = read(target / "AGENTS.md")
        memory = read(target / "MEMORY.md")
        app_agents = read(target / "app" / "AGENTS.md")
        require_managed_project_rules(root_agents)
        require(importer.GIT_MESSAGE_HEADING not in app_agents, "Git message rule leaked into app AGENTS")
        for route in (root_agents, app_agents, read(target / "chatkit" / "AGENTS.md")):
            require("rtl-layout-rules.md" in route, "new project/module is missing the RTL checkpoint")
        require(read(target / "AGENTS" / "rtl-layout-rules.md") == read(PACK_DIR / "rtl-layout-rules.md"),
                "imported RTL contract differs from the source pack")
        for name in ("screenshot-ui-rules.md", "custom-view-chart-rules.md"):
            require((target / "AGENTS" / name).read_bytes() == (PACK_DIR / name).read_bytes(),
                    f"imported focused rule differs from the source pack: {name}")
        business_rules = read(PACK_DIR / "android-app-AGENTS.template.md").split("## 数据与交互一致性\n", 1)[1].split("\n## ", 1)[0].strip()
        require(business_rules in app_agents, "app business rules were not imported intact")
        require(app_agents.count("## 数据与交互一致性") == 1, "app business checks were duplicated")
        require("namespace 为 `com.example.fixture`" in app_agents, "namespace was not inferred")
        require("默认 flavor 为 `demo`" in app_agents, "Kotlin DSL flavor was not inferred")
        require("A+ 仅代表结构和分发" in root_agents, "A+ structural scope was not imported")
        require("Android Studio 构建优先" in root_agents, "Android Studio build priority rule was not imported")
        require("别名与索引命名" in memory, "MEMORY alias section was not imported")
        require("热点页面索引模板" in memory, "MEMORY hot page template was not imported")
        for topic in ("Compose", "Navigation", "Room", "WebView/JSBridge/assets", "Firebase", "Health Connect", "地图", "通知"):
            require(topic in root_agents, f"capability route missing: {topic}")
        require("ble-core/AGENTS.md" in memory, "BLE module route missing")
        require("reasoning-playbooks.md" not in root_agents, "reasoning route was imported into root rules")
        require(root_agents.count(EXPECTED_RULES_VERSION_MARKER) == 1, "root rules version marker is invalid")
        require(app_agents.count(EXPECTED_RULES_VERSION_MARKER) == 1, "app rules version marker is invalid")
        require(
            not (target / "AGENTS" / "reasoning-playbooks.md").exists(),
            "reasoning playbooks were copied into the target project",
        )

        expected_rules = {Path("AGENTS") / name for name in importer.RULE_FILES}
        require(all((target / path).is_file() for path in expected_rules), "not all focused rules were copied")
        for module in ("app", "ble-core", "chatkit", "skin-support", "common"):
            require((target / module / "AGENTS.md").is_file(), f"module rule missing: {module}")

        generated_files = [
            target / "AGENTS.md",
            target / "CLAUDE.md",
            target / "GEMINI.md",
            target / ".github" / "copilot-instructions.md",
            target / "MEMORY.md",
            target / ".gitignore",
        ]
        require(not (target / "CODEBUDDY.md").exists(), "CODEBUDDY.md should not be created when absent")
        require(read(target / "GEMINI.md").count("@./AGENTS.md") == 1, "Gemini entrypoint is not thin")
        require(
            read(target / ".github" / "copilot-instructions.md").count("@../AGENTS.md") == 1,
            "Copilot entrypoint is not thin",
        )
        generated_files.extend(target / path for path in expected_rules)
        generated_files.extend(target / module / "AGENTS.md" for module in ("app", "ble-core", "chatkit", "skin-support", "common"))
        for path in generated_files:
            content = read(path)
            require(not re.search(r"<填写(?!\.\.\.)[^>\r\n]*>", content), f"placeholder remains in {path}")
            require(str(PACK_DIR) not in content, f"source rules-pack path leaked into {path}")

        before = {path: read(path) for path in generated_files}
        importer.import_rules(
            target,
            PACK_DIR,
            dry_run=False,
            strict=True,
            user_home=user_home,
        )
        after = {path: read(path) for path in generated_files}
        changed = [str(path.relative_to(target)) for path in generated_files if before[path] != after[path]]
        require(before == after, "second import is not idempotent: " + ", ".join(changed))
        require(root_agents.count(importer.MARKER_START) == 1, "root AGENTS marker was duplicated")


def validate_legacy_marker_upgrade() -> None:
    with TemporaryDirectory(prefix="android-easy-rules-legacy-") as temp:
        target = Path(temp)
        create_fixture(target)
        existing = (
            "# Existing project rules\n\nKeep this project-specific rule.\n\n"
            f"{importer.MARKER_START}\nOld imported rules\n\n"
            f"{importer.GIT_MESSAGE_HEADING}\n\n- 用户发送“版本信息”时生成 Git 提交信息。\n"
            f"{importer.MARKER_END}\n"
        )
        write(target / "AGENTS.md", existing)
        # The first importer generated an unmarked index. Keep handwritten entries
        # and similar text outside its usage section byte-for-byte.
        intro = "# MEMORY.md\n\n## 使用规则\n\n- 本文件是项目业务与目录索引，用来减少 AI 每次全量扫描项目。\n"
        old_lookup = "- 处理具体任务前，先在本文件检索业务关键词、模块名、页面名、协议名、资源名或错误现象。\n"
        notes = "- 项目专用定位规则。  \n\n## 业务索引\n\n| 用户别名 | Entry.kt |\n" + old_lookup
        index = target / "MEMORY.md"
        index.write_text(intro + old_lookup + notes, encoding="utf-8-sig", newline="\r\n")
        write(
            target / "app" / "AGENTS.md",
            "# Existing app notes\n\nKeep app-specific notes.\n\n"
            f"{importer.MARKER_START}\n<!-- ANDROID_EASY_RULES_VERSION: 0.6.3 -->\n"
            f"Old app rules\n{importer.MARKER_END}\n",
        )
        before = snapshot_tree(target)
        importer.import_rules(target, PACK_DIR, dry_run=True, strict=True)
        require(before == snapshot_tree(target), "legacy lookup dry-run changed the project")
        importer.import_rules(target, PACK_DIR, dry_run=False, strict=True)
        new_lookup = next(line for line in read(PACK_DIR / "MEMORY.template.md").splitlines()
                          if line.startswith("- 定位范围不明时"))
        expected = (intro + new_lookup + "\n" + notes).replace("\n", "\r\n").encode("utf-8-sig")
        require(index.read_bytes().startswith(expected), "legacy index migration changed project notes or formatting")
        merged = read(target / "AGENTS.md")
        require("Keep this project-specific rule." in merged, "legacy user rules were lost")
        require_managed_project_rules(merged)
        require("版本信息" not in merged, "legacy managed Git message trigger remains")
        require("Old imported rules" not in merged, "legacy marked rules were not replaced")
        require(
            merged.count(EXPECTED_RULES_VERSION_MARKER) == 1,
            "legacy project did not receive one current version marker",
        )
        app_agents = read(target / "app" / "AGENTS.md")
        business_rules = read(PACK_DIR / "android-app-AGENTS.template.md").split("## 数据与交互一致性\n", 1)[1].split("\n## ", 1)[0].strip()
        require("Keep app-specific notes." in app_agents, "legacy app user notes were lost")
        require("Old app rules" not in app_agents, "legacy app managed rules were not replaced")
        require("ANDROID_EASY_RULES_VERSION: 0.6.3" not in app_agents, "legacy app version marker remains")
        require(app_agents.count(EXPECTED_RULES_VERSION_MARKER) == 1, "legacy app version marker is invalid")
        require(business_rules in app_agents, "legacy app did not receive new business checks")
        require(app_agents.count("## 数据与交互一致性") == 1, "legacy app business checks were duplicated")
        before = snapshot_tree(target)
        importer.import_rules(target, PACK_DIR, dry_run=False, strict=True)
        require(before == snapshot_tree(target), "legacy app upgrade is not idempotent")


def validate_development_checkpoints() -> None:
    """Exercise new/old project delivery, not the agent's judgment of Android code."""
    checkpoints = (
        ("弹框", "公共组件", "screenshot-ui-rules.md"),
        ("DTO", "缓存模型", "反射入口", "r8-proguard-rules.md"),
    )

    for scenario in ("new", "existing", "upgrade-0.6.6"):
        with TemporaryDirectory(prefix="android-easy-rules-checkpoints-") as temp:
            target = Path(temp)
            create_fixture(target)
            protected = {}
            if scenario != "new":
                for relative in ("AGENTS.md", "app/AGENTS.md"):
                    prefix = f"# User rules for {relative}\n\nPreserve this project contract.\n\n"
                    suffix = "\nUser notes after managed rules must survive.\n"
                    managed = ""
                    if scenario.startswith("upgrade"):
                        managed = (f"{importer.MARKER_START}\n"
                                   "<!-- ANDROID_EASY_RULES_VERSION: 0.6.6 -->\n"
                                   f"Old routes\n{importer.MARKER_END}\n")
                    write(target / relative, prefix + managed + suffix)
                    protected[relative] = (prefix.strip(), suffix.strip())
            # Dry-run must not alter either project notes or ordinary source/configuration.
            before = snapshot_tree(target)
            importer.import_rules(target, PACK_DIR, dry_run=True, strict=True)
            require(snapshot_tree(target) == before, f"{scenario}: dry-run wrote files")
            importer.import_rules(target, PACK_DIR, dry_run=False, strict=True)
            for relative in ("AGENTS.md", "app/AGENTS.md"):
                result = read(target / relative)
                block = importer.MARKED_SECTION_RE.search(result)
                require(block is not None, f"{scenario}/{relative}: missing managed block")
                for checkpoint in checkpoints:
                    require(any(all(token in line for token in checkpoint) for line in block.group().splitlines()),
                            f"{scenario}/{relative}: missing focused checkpoint route: {checkpoint}")
                for note in protected.get(relative, ()):
                    require(note in result, f"{scenario}/{relative}: user note was lost")
            for name in ("screenshot-ui-rules.md", "r8-proguard-rules.md"):
                require((target / "AGENTS" / name).read_bytes() == (PACK_DIR / name).read_bytes(),
                        f"{scenario}: focused contract differs from source: {name}")
            for relative, content in before.items():
                if relative.replace("\\", "/") not in ("AGENTS.md", "app/AGENTS.md"):
                    require((target / relative).read_bytes() == content,
                            f"{scenario}: unrelated fixture file changed: {relative}")
            first = snapshot_tree(target)
            importer.import_rules(target, PACK_DIR, dry_run=False, strict=True)
            require(snapshot_tree(target) == first, f"{scenario}: checkpoint import is not idempotent")
    print("Development checkpoints: new/existing/0.6.6 upgrade, preservation, dry-run and idempotence passed")


def validate_existing_entrypoint_merge() -> None:
    with TemporaryDirectory(prefix="android-easy-rules-entrypoints-") as temp:
        target = Path(temp)
        create_fixture(target)
        seeded = {
            target / "AGENTS.md": "# Existing project rules\n\nKeep the product's week-start setting.\n",
            target / "app" / "AGENTS.md": "# Existing app rules\n\nKeep the app-specific layout contract.\n",
            target / "CLAUDE.md": "# Existing Claude rules\n\nKeep this project-specific note.\n",
            target / "GEMINI.md": "# Existing Gemini rules\n\nKeep this project-specific note.\n",
            target / ".github" / "copilot-instructions.md": "# Existing Copilot rules\n\nKeep this project-specific note.\n",
            target / "CODEBUDDY.md": "# Existing CodeBuddy rules\n\nKeep this project-specific note.\n",
        }
        for path, content in seeded.items():
            write(path, content)

        layout = target / "app" / "src" / "main" / "res" / "layout" / "existing.xml"
        write(layout, '<View xmlns:android="http://schemas.android.com/apk/res/android" '
              'android:layout_width="match_parent" android:layout_height="wrap_content" '
              'android:paddingLeft="8dp" />\n')
        layout_before = layout.read_bytes()

        importer.import_rules(target, PACK_DIR, dry_run=False, strict=True)
        require("rtl-layout-rules.md" in read(target / "AGENTS.md"),
                "existing root rules do not activate the RTL checkpoint")
        require("rtl-layout-rules.md" in read(target / "app" / "AGENTS.md"),
                "existing module rules do not activate the RTL checkpoint")
        for path in (target / "AGENTS.md", target / "app" / "AGENTS.md"):
            merged = read(path)
            require(all(token in merged for token in ("strings.xml", "同任务覆盖实际语言", "字符串 key")),
                    f"existing rules do not activate storage and same-task localization: {path.name}")
        require(read(target / "AGENTS" / "multilang-string-rules.md") == read(PACK_DIR / "multilang-string-rules.md"),
                "imported string storage contract differs from the source pack")
        require(layout.read_bytes() == layout_before, "rules import unexpectedly rewrote app layout code")
        entrypoint_paths = list(seeded)
        for path, original in seeded.items():
            merged = read(path)
            require(original.strip() in merged, f"existing entrypoint content was lost: {path.name}")
            require(merged.count(importer.MARKER_START) == 1, f"entrypoint marker count is invalid: {path.name}")
            require("AGENTS.md" in merged, f"canonical rule source is missing: {path.name}")

        before = {path: read(path) for path in entrypoint_paths}
        importer.import_rules(target, PACK_DIR, dry_run=False, strict=True)
        after = {path: read(path) for path in entrypoint_paths}
        require(before == after, "existing entrypoint merge is not idempotent")
        require(layout.read_bytes() == layout_before, "repeat import unexpectedly rewrote app layout code")


def validate_global_rule_sync() -> None:
    with TemporaryDirectory(prefix="android-easy-rules-global-") as temp:
        user_home = Path(temp)
        paths = importer.global_rule_paths(user_home)
        seeded = {
            paths["codex"][0]: "# Existing Codex rules\n\nKeep Codex preference.\n",
        }
        for path, content in seeded.items():
            write(path, content)

        before_dry_run = snapshot_tree(user_home)
        importer.sync_global_rules(
            PACK_DIR,
            list(importer.GLOBAL_HOSTS),
            dry_run=True,
            strict=True,
            user_home=user_home,
        )
        require(before_dry_run == snapshot_tree(user_home), "global dry-run modified user rules")

        importer.sync_global_rules(
            PACK_DIR,
            list(importer.GLOBAL_HOSTS),
            dry_run=False,
            strict=True,
            user_home=user_home,
        )
        for host, (path, heading) in paths.items():
            merged = read(path)
            block = importer.MARKED_SECTION_RE.search(merged)
            require(block is not None and importer.global_rules_section(PACK_DIR) in block.group(),
                    f"global sync did not use the global asset: {path}")
            require(importer.BRANCH_VERSION_HEADING not in merged,
                    f"project-only version check was copied into global rules: {path}")
            if path in seeded:
                require(seeded[path].strip() in merged, f"existing global rules were lost: {path}")
            else:
                require(merged.startswith(heading), f"new global rule heading is invalid: {host}")
            require(merged.count(importer.MARKER_START) == 1, f"global marker count is invalid: {path}")
            require(
                merged.count(EXPECTED_RULES_VERSION_MARKER) == 1,
                f"global version marker is invalid: {path}",
            )
            require("推理与决策方法路由" not in merged, f"reasoning route leaked into: {path}")

        checker_home = user_home / ".android-easy-rules"
        require((checker_home / "check_version.py").is_file(), "global sync did not install checker")
        require(read(checker_home / "VERSION").strip() == EXPECTED_RULES_VERSION, "global VERSION is invalid")

        before = snapshot_tree(user_home)
        importer.sync_global_rules(
            PACK_DIR,
            list(importer.GLOBAL_HOSTS),
            dry_run=False,
            strict=True,
            user_home=user_home,
        )
        require(before == snapshot_tree(user_home), "global rule sync is not idempotent")


def validate_agent_delegation_import() -> None:
    heading = "## 子代理委派与模型选择"
    legacy_rule = (
        "- 只有用户明确要求子代理、委派或并行 Agent 工作，且任务存在真正独立、可并行的工作流时才委派；"
        "明确每项委派的输入、输出和完成标准，最终结论由主代理复核。"
    )
    cleanup_rule = "- 收尾时删除本次创建且后续无用的临时文件，不清理任务开始前已经存在或来源不明的文件。"
    custom_rule = "- 设备验收由单 Agent 独立执行。"
    legacy_position = f"{cleanup_rule}\n{legacy_rule}\n\n## 模型与技能路由\n"
    old_managed = (
        f"{importer.MARKER_START}\n<!-- ANDROID_EASY_RULES_VERSION: 0.6.8 -->\n"
        f"Old imported rules.\n{importer.MARKER_END}\n"
    )

    def agent_section(text: str, label: str) -> str:
        require(text.count(f"{heading}\n") == 1, f"{label}: expected one delegation heading")
        body = text.split(f"{heading}\n", 1)[1]
        return re.split(r"^## |^<!-- ANDROID_EASY_RULES_", body, maxsplit=1, flags=re.MULTILINE)[0].strip()

    expected = agent_section(importer.generated_agents_section(), "project managed rules")
    global_rules = read(PACK_DIR / "global-AGENTS.md")
    for label, rules in (("project", expected), ("global", global_rules)):
        for token in ("批量", "独立", "宿主允许", "轻量推理", "视觉能力", "通用模型", "强推理"):
            require(token in rules, f"{label}: delegation rule is missing decision criterion {token}")

    with TemporaryDirectory(prefix="android-easy-rules-delegation-") as temp:
        root = Path(temp)
        for label, initial, retained, legacy_count in (
            ("fresh", None, "", 0),
            ("existing", f"# User rules\n\n{custom_rule}\n", custom_rule, 0),
            ("legacy", f"# User rules\n\n{legacy_position}\n{custom_rule}\n\n"
             f"## 手写授权边界\n\n{legacy_rule}\n\n{old_managed}",
             f"## 手写授权边界\n\n{legacy_rule}", 1),
            ("unmarked", f"# User rules\n\n{legacy_position}\n{custom_rule}\n",
             legacy_position, 1),
        ):
            target = root / label
            create_fixture(target)
            project_rules = target / "AGENTS.md"
            if initial is not None:
                write(project_rules, initial)

            importer.import_rules(target, PACK_DIR, dry_run=False, strict=True)
            merged = read(project_rules)
            require(agent_section(merged, label) == expected, f"{label}: imported delegation rule differs")
            require(heading in merged.split(importer.MARKER_START, 1)[1].split(importer.MARKER_END, 1)[0],
                    f"{label}: delegation rule is outside the managed section")
            require(merged.count(legacy_rule) == legacy_count, f"{label}: legacy rule count is invalid")
            require(retained in merged, f"{label}: existing project restrictions were lost")
            if label == "legacy":
                require(legacy_position not in merged, "legacy: old template rule remains")
                require(cleanup_rule in merged and custom_rule in merged, "legacy: surrounding rules were lost")
                require("Old imported rules." not in merged, "legacy: managed block was not replaced")
            once = snapshot_tree(target)
            importer.import_rules(target, PACK_DIR, dry_run=False, strict=True)
            require(snapshot_tree(target) == once, f"{label}: delegation import is not idempotent")

        user_home = root / "user"
        codex_rules = importer.global_rule_paths(user_home)["codex"][0]
        write(codex_rules, f"# User rules\n\n{custom_rule}\n\n"
              f"{old_managed.replace('Old imported rules.', legacy_rule)}")
        importer.sync_global_rules(PACK_DIR, ["codex"], dry_run=False, strict=True, user_home=user_home)
        merged = read(codex_rules)
        require(importer.global_rules_section(PACK_DIR) in merged, "Codex: sync did not use the global asset")
        require(custom_rule in merged and legacy_rule not in merged, "Codex: custom or legacy rule was mishandled")
        once = snapshot_tree(user_home)
        importer.sync_global_rules(PACK_DIR, ["codex"], dry_run=False, strict=True, user_home=user_home)
        require(snapshot_tree(user_home) == once, "Codex: delegation rule sync is not idempotent")


def validate_version_checker() -> None:
    now = 1_800_000_000.0
    with TemporaryDirectory(prefix="android-easy-rules-checker-") as temp:
        root = Path(temp)
        project = root / "project"
        state_dir = root / "state"
        local_version = root / "VERSION"
        project.mkdir()
        write(local_version, "0.5.0\n")
        write(project / "AGENTS.md", "# Legacy project rules\n")
        project_before = snapshot_tree(project)

        remote_calls = 0

        def fetch_current() -> str:
            nonlocal remote_calls
            remote_calls += 1
            return "0.5.0"

        first = version_checker.check_project(
            project,
            state_dir=state_dir,
            local_version_file=local_version,
            remote_fetcher=fetch_current,
            now=now,
        )
        second = version_checker.check_project(
            project,
            state_dir=state_dir,
            local_version_file=local_version,
            remote_fetcher=fetch_current,
            now=now + 60,
        )
        require(first["status"] == "notify" and first["current"] == "legacy", "legacy project was not notified")
        require(second.get("reason") == "already_notified", "same version reminder was repeated")
        require(remote_calls == 1, "remote VERSION TTL did not suppress a repeated request")
        require(project_before == snapshot_tree(project), "version check modified the target project")
        require(str(project.resolve()) not in read(state_dir / "state.json"), "state leaked the project path")

        version_checker.update_preference(
            project,
            action="snooze",
            days=7,
            state_dir=state_dir,
            now=now + 60,
        )
        snoozed = version_checker.check_project(
            project,
            state_dir=state_dir,
            local_version_file=local_version,
            remote_fetcher=fetch_current,
            now=now + 24 * 60 * 60,
        )
        after_snooze = version_checker.check_project(
            project,
            state_dir=state_dir,
            local_version_file=local_version,
            remote_fetcher=fetch_current,
            now=now + 8 * 24 * 60 * 60,
        )
        require(snoozed.get("reason") == "snoozed", "seven-day snooze was not honored")
        require(after_snooze["status"] == "notify", "snoozed reminder did not return after expiry")

        version_checker.update_preference(
            project,
            action="ignore",
            version="0.5.0",
            state_dir=state_dir,
            now=now + 8 * 24 * 60 * 60,
        )
        ignored = version_checker.check_project(
            project,
            state_dir=state_dir,
            local_version_file=local_version,
            remote_fetcher=fetch_current,
            now=now + 9 * 24 * 60 * 60,
        )
        require(ignored.get("reason") == "ignored_version", "ignored version was notified again")

        newer = version_checker.check_project(
            project,
            state_dir=state_dir,
            local_version_file=local_version,
            remote_fetcher=lambda: "0.6.0",
            now=now + 16 * 24 * 60 * 60,
        )
        require(newer["status"] == "notify" and newer["latest"] == "0.6.0", "newer version did not notify")

        write(
            project / "AGENTS.md",
            "# Rules\n\n<!-- ANDROID_EASY_RULES_VERSION: 0.6.0 -->\n",
        )
        current = version_checker.check_project(
            project,
            state_dir=state_dir,
            local_version_file=local_version,
            remote_fetcher=lambda: "0.6.0",
            now=now + 16 * 24 * 60 * 60 + 60,
        )
        require(current["status"] == "current", "current project was reported as outdated")

        write(
            project / "AGENTS.md",
            "# Rules\n\n<!-- ANDROID_EASY_RULES_VERSION: not-semver -->\n",
        )
        invalid = version_checker.check_project(
            project,
            state_dir=state_dir,
            local_version_file=local_version,
            remote_fetcher=lambda: "0.6.0",
            now=now + 16 * 24 * 60 * 60 + 120,
        )
        require(invalid.get("reason") == "invalid_project_version", "invalid project version was accepted")

    with TemporaryDirectory(prefix="android-easy-rules-checker-offline-") as temp:
        root = Path(temp)
        project = root / "project"
        project.mkdir()
        missing_local = root / "missing-VERSION"
        result = version_checker.check_project(
            project,
            state_dir=root / "state",
            local_version_file=missing_local,
            remote_fetcher=lambda: (_ for _ in ()).throw(OSError("offline")),
            now=now,
        )
        require(result["status"] == "unknown", "offline check without cache made a false latest claim")

    with TemporaryDirectory(prefix="android-easy-rules-checker-parallel-") as temp:
        root = Path(temp)
        project = root / "project"
        state_dir = root / "state"
        local_version = root / "VERSION"
        project.mkdir()
        write(project / "AGENTS.md", "# Legacy project rules\n")
        write(local_version, "0.5.0\n")

        def run_parallel_check() -> dict:
            return version_checker.check_project(
                project,
                state_dir=state_dir,
                local_version_file=local_version,
                remote_fetcher=lambda: "0.5.0",
                now=now,
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: run_parallel_check(), range(2)))
        require(
            sum(result["status"] == "notify" for result in results) == 1,
            "parallel checks produced duplicate notifications",
        )


def validate_downgrade_and_preservation() -> None:
    current_marker = importer.versioned_section("Newer rules.", "99.0.0")
    with TemporaryDirectory(prefix="android-easy-rules-downgrade-") as temp:
        root = Path(temp)
        for relative in ("AGENTS.md", "app/AGENTS.md", "global/AGENTS.md", "global/VERSION"):
            target = root / relative.replace("/", "-")
            project = target / "project"
            home = target / "home"
            create_fixture(project)
            hosts = ["codex"] if relative.startswith("global/") else []
            if relative == "global/VERSION":
                write(home / ".android-easy-rules" / "VERSION", "99.0.0\n")
            else:
                path = importer.global_rule_paths(home)["codex"][0] if hosts else project / relative
                write(path, f"{importer.MARKER_START}\n{current_marker}\n{importer.MARKER_END}\n")
            before = snapshot_tree(target)
            for dry_run in (True, False):
                try:
                    importer.import_rules(project, PACK_DIR, dry_run=dry_run, strict=True,
                                          global_hosts=hosts, user_home=home)
                except ValueError as error:
                    require("Refusing AndroidEasyRules downgrade" in str(error) and "99.0.0" in str(error),
                            f"{relative}: missing version conflict in error")
                else:
                    raise AssertionError(f"{relative}: lower version was accepted")
                require(snapshot_tree(target) == before, f"{relative}: downgrade changed files")

        path = root / "byte-preservation" / "AGENTS.md"
        old = importer.versioned_section("Older rules.", "0.6.3")
        block = f"{importer.MARKER_START}\n{old}\n{importer.MARKER_END}".replace("\n", "\r\n").encode()
        prefix = b"\xef\xbb\xbf# Handwritten\r\n\r\nKeep this line.  \r\n"
        suffix = b"\r\nKeep this note as written.\r\n"
        path.parent.mkdir()
        path.write_bytes(prefix + block + suffix)
        importer.merge_marked_file(path, "# unused", importer.versioned_section("Updated.", EXPECTED_RULES_VERSION), False)
        merged = path.read_bytes()
        require(merged.startswith(prefix) and merged.endswith(suffix), "marker replacement changed handwritten bytes")
        require(b"\n" not in merged.replace(b"\r\n", b""), "marker replacement changed the newline style")
        importer.merge_marked_file(path, "# unused", importer.versioned_section("Updated.", EXPECTED_RULES_VERSION), False)
        require(path.read_bytes() == merged, "byte-preserving reimport was not idempotent")


def validate_multidimension_flavor_import() -> None:
    with TemporaryDirectory(prefix="android-easy-rules-multidim-") as temp:
        target = Path(temp)
        create_multidimension_flavor_fixture(target)
        importer.import_rules(target, PACK_DIR, dry_run=False, strict=True)

        root_agents = read(target / "AGENTS.md")
        app_agents = read(target / "mobile" / "AGENTS.md")
        expected_assemble = ".\\gradlew.bat :mobile:assembleDemoChinaDebug"
        expected_test = ".\\gradlew.bat :mobile:testDemoChinaDebugUnitTest"
        require(expected_assemble in root_agents, "multi-dimension assemble task was not inferred")
        require(expected_test in root_agents, "multi-dimension unit test task was not inferred")
        require(expected_assemble in app_agents, "multi-dimension app module assemble task was not inferred")


def health_report() -> tuple[int, str]:
    checks = [
        (PACK_DIR / name).is_file() for name in importer.RULE_FILES
    ]
    checks.extend(
        [
            (PLUGIN_SKILLS_DIR / "android-fast-workflow" / "SKILL.md").is_file(),
            "用户称呼与索引对齐" in read(PACK_DIR / "root-AGENTS.template.md"),
            "别名与索引命名" in read(PACK_DIR / "MEMORY.template.md"),
            "热点页面索引模板" in read(PACK_DIR / "MEMORY.template.md"),
            "截图识别提效" in read(PACK_DIR / "screenshot-ui-rules.md"),
            "编译速度优化" in read(PACK_DIR / "testing-build-rules.md"),
            "A+ 仅代表结构和分发" in read(PACK_DIR / "root-AGENTS.template.md"),
            "写入默认方案确认" in importer.generated_agents_section(),
            "reasoning-playbooks.md" not in importer.generated_agents_section(),
            "隐藏天赋探索" in read(PACK_DIR / "reasoning-playbooks.md"),
            set(importer.GLOBAL_HOSTS) == {"codex", "claude", "workbuddy"},
            read(PACK_DIR / "VERSION").strip() == EXPECTED_RULES_VERSION,
            (SCRIPT_DIR / "check_android_easy_rules_version.py").is_file(),
            "分支实际变更后" in importer.generated_agents_section(),
            "@./AGENTS.md" in importer.gemini_entry(),
            "@../AGENTS.md" in importer.copilot_entry(),
        ]
    )
    score = round(sum(1 for passed in checks if passed) / len(checks) * 100)
    if score >= 95:
        grade = "A+"
    elif score >= 90:
        grade = "A"
    elif score >= 80:
        grade = "B"
    else:
        grade = "C"
    return score, grade


def main() -> int:
    validate_static_pack()
    validate_verification_artifacts()
    validate_fixture_import()
    validate_legacy_marker_upgrade()
    validate_development_checkpoints()
    validate_existing_entrypoint_merge()
    validate_global_rule_sync()
    validate_agent_delegation_import()
    validate_downgrade_and_preservation()
    validate_version_checker()
    validate_multidimension_flavor_import()
    score, grade = health_report()
    require(grade == "A+", f"health grade is below A+: score={score} grade={grade}")
    print(f"AndroidEasyRules validation passed health_score={score} health_grade={grade} "
          "grade_scope=pack_structure_and_import_integrity behavioral_quality=not_scored app_visual_quality=not_scored")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
