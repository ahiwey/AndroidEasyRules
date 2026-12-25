#!/usr/bin/env python3
"""Import AndroidEasyRules into an Android project."""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
from pathlib import Path


MARKER_START = "<!-- ANDROID_EASY_RULES_START -->"
MARKER_END = "<!-- ANDROID_EASY_RULES_END -->"
MARKED_SECTION_RE = re.compile(rf"{re.escape(MARKER_START)}.*?{re.escape(MARKER_END)}", re.DOTALL)
MARKER_VERSION_RE = re.compile(r"<!-- ANDROID_EASY_RULES_VERSION: ([^\s]+) -->")
DEFAULT_RULES_PACK = Path(__file__).resolve().parents[1] / "assets" / "rules-pack"
PROJECT_MANAGED_RULES = "project-managed-rules.md"
DELEGATION_HEADING = "## 子代理委派与模型选择"
GIT_MESSAGE_HEADING = "## Git 提交信息"
BRANCH_VERSION_HEADING = "## 分支切换后的规则检查"
SKILL_REVIEW_HEADING = "## Skill 任务复盘与回写"
THREAD_TITLE_HEADING = "## Codex 任务收尾命名"
LEGACY_THREAD_TITLE_SECTION = (
    f"{THREAD_TITLE_HEADING}\n\n"
    "- 每个 Codex 任务执行完毕后，在发送最终回复前，调用 `set_thread_title` 或宿主提供的任务重命名工具，"
    "将当前任务标题设为 `[模块] 问题描述`，并回读核验。例如 `[血氧] 华为手机单次测量不显示值`。"
    "模块取实际业务领域或工作主题，描述提炼主要现象或交付事项。用户指定标题时按其指定标题设置。"
    "工具不可用或核验失败时，如实说明标题状态。"
)
LEGACY_DELEGATION_RULE = (
    "- 只有用户明确要求子代理、委派或并行 Agent 工作，且任务存在真正独立、可并行的工作流时才委派；"
    "明确每项委派的输入、输出和完成标准，最终结论由主代理复核。"
)
LEGACY_DELEGATION_CONTEXT = (
    "- 收尾时删除本次创建且后续无用的临时文件，不清理任务开始前已经存在或来源不明的文件。\n"
    f"{LEGACY_DELEGATION_RULE}\n\n"
    "## 模型与技能路由\n"
)
VERSION_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")

RULE_FILES = [
    "karpathy-guidelines.md",
    "commit-migration-rules.md",
    "screenshot-ui-rules.md",
    "rtl-layout-rules.md",
    "image-resource-rules.md",
    "custom-view-chart-rules.md",
    "testing-build-rules.md",
    "recording-sdk-rules.md",
    "multilang-string-rules.md",
    "android-platform-integration-rules.md",
    "neat-freak-rules.md",
    "r8-proguard-rules.md",
]

GLOBAL_HOSTS = ("codex", "claude", "workbuddy")

PLACEHOLDER_PATTERNS = (
    "<填写主",
    "<填写 app",
    "<填写模块",
    "<填写目录>",
    "<填写业务说明>",
    "<填写上下文路由>",
    "<填写根项目名>",
    "`<app>`",
    "`<library>`",
)
UNFILLED_PLACEHOLDER_RE = re.compile(r"<填写(?!\.\.\.)[^>\r\n]*>")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def read_rules_version(rules_pack: Path) -> str:
    version = read_text(rules_pack / "VERSION").strip()
    if not VERSION_RE.fullmatch(version):
        raise ValueError(f"Invalid AndroidEasyRules VERSION: {version!r}")
    return version


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def ensure_no_downgrade(version: str, paths: list[Path], version_file: Path | None = None) -> None:
    installed_versions = []
    for path in paths:
        if not path.is_file():
            continue
        for block in MARKED_SECTION_RE.finditer(read_text(path)):
            installed_versions.extend((path, marker) for marker in MARKER_VERSION_RE.findall(block.group()))
    if version_file is not None and version_file.is_file():
        installed_versions.append((version_file, read_text(version_file).strip()))
    for path, installed in installed_versions:
        if VERSION_RE.fullmatch(installed) and version_key(installed) > version_key(version):
            raise ValueError(f"Refusing AndroidEasyRules downgrade at {path}: installed {installed}, source {version}")


def versioned_section(section: str, version: str) -> str:
    return f"<!-- ANDROID_EASY_RULES_VERSION: {version} -->\n{section.rstrip()}"


def write_text(path: Path, text: str, dry_run: bool) -> None:
    if dry_run:
        print(f"[dry-run] write {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    print(f"[write] {path}")


def ensure_verification_gitignore(target: Path, dry_run: bool) -> None:
    path = target / ".gitignore"
    original = path.read_bytes() if path.exists() else b""
    patterns = [line.strip() for line in original.decode("utf-8-sig").splitlines()
                if line.strip() and not line.lstrip().startswith("#")]
    matching = [index for index, line in enumerate(patterns) if line == "/testdocs/"]
    if matching and not any(line.startswith("!") for line in patterns[matching[-1] + 1:]):
        return
    if dry_run:
        print(f"[dry-run] append /testdocs/ to {path}")
        return
    newline = b"\r\n" if b"\r\n" in original else b"\n"
    separator = b"" if not original or original.endswith(b"\n") else newline
    addition = newline.join((b"# AndroidEasyRules: local verification artifacts", b"/testdocs/", b""))
    path.write_bytes(original + separator + addition)
    print(f"[write] append /testdocs/ to {path}")


def migrate_lookup_rules(prefix: str, template: str) -> str:
    """Replace only exact, previously shipped routing text before the managed block."""
    # SHA-256 prefixes of complete UTF-8 lines or sections (LF, no final newline).
    # Sources: root-AGENTS, BLE and MEMORY templates at 6ff442e, dd3ef8d, f7ebca8,
    # abb14c6 and 7e702c9. A project edit, even to the tool name alone, must survive.
    def fingerprint(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:24]

    def template_line(start: str) -> str:
        return next((line for line in template.splitlines() if line.startswith(start)), "")

    # The earliest importer wrote these templates without a managed block.
    root = template.startswith("# AGENTS.md\n")
    if template.startswith("# MEMORY.md\n") and "- 本文件是项目业务与目录索引，用来减少 AI 每次全量扫描项目。" in prefix:
        replacements = {
            "## 使用规则": {
                "a1e835367159654e97604180": template_line("- 定位范围不明时"),
                "6ecc0e5780f90240662bd9e4": template_line("- 找到候选目录后"),
                "6bf23730da186fe7c863e819": template_line("- 实现与构建信息"),
            },
        }
    elif template.startswith("# BLE Module AGENTS.md\n") and "- 本模块是设备 BLE 通信和本地 SDK 集成模块。" in prefix:
        replacements = {
            "## BLE 规则": {"8e722a78b51d75264bfa4c25": template_line("- 修改连接、扫描、重连")},
        }
    elif root and ("1. 读取本文件，确认项目级规则和禁止事项。" in prefix or
                   "- 本文件承载项目规则，`MEMORY.md` 只记录业务入口" in prefix):
        check_source = "4. 用 `rg` 定位定义与引用，阅读相关源码核实调用链和影响范围。"
        route = template_line("| 调用链、影响范围 |")
        replacements = {
            "## 项目入口": {"989e46f5c256984cebf714b4": template_line("- 已知路径直接读取")},
            "## 会话启动流程": {
                "3719e4e6e260309b56662bd9": "2. 业务入口不明时，按关键词或别名检索 `MEMORY.md`。",
                "aff375c2bcfa936648642e1a": check_source,
                "2d91461774ae52ab12f060be": check_source,
                "5c538533546e8e0058f7cd35": check_source,
                "604e751f6d5d96ada14392d9": check_source,
                "225a5b45c7c61c5a3a5f1c9e": "按任务范围查证，避免全量扫描仓库。",
            },
            "## 上下文与验证效率": {
                "65f27698a827764460d2893e": None,  # Redundant search restrictions.
                "7c1d216cc21892e4ac112c52": None,  # Extra lookup for a known fix.
                "48843dbf9a13b0cfe4af0b75": None,  # Missing tool notifications.
                "3938bd32139cbbc8265db41b": None,
            },
            "## 上下文路由": {
                "9bafc47b15fea92e9dc1e87a": route,
                "0ab9913ae5d0f74c054c6c16": route,
            },
        }
    else:
        return prefix

    output = []
    for part in re.split(r"(?m)(?=^## )", prefix):
        heading = part.partition("\n")[0].rstrip("\r")
        if root and heading.endswith(" 规则"):
            # The two old command reference sections can only be retired intact.
            if fingerprint(part.replace("\r\n", "\n").rstrip("\n")) in {
                "4643cad0710b724de717b9d7", "b354f04af9f8281070eb395a"
            }:
                continue
        changes = replacements.get(heading)
        if not changes:
            output.append(part)
            continue
        for line in part.splitlines(keepends=True):
            content = line.rstrip("\r\n")
            replacement = changes.get(fingerprint(content), content)
            if replacement is not None:
                output.append((replacement or content) + line[len(content):])
    return "".join(output)


def merge_marked_file(path: Path, generated: str, section: str, dry_run: bool,
                      *, retire_legacy_delegation: bool = False,
                      retire_legacy_title_section: bool = False,
                      migrate_lookup: bool = False) -> None:
    if not path.exists():
        marked = f"{MARKER_START}\n{section.rstrip()}\n{MARKER_END}"
        write_text(path, generated.rstrip() + "\n\n" + marked + "\n", dry_run)
        return

    with path.open(encoding="utf-8", newline="") as handle:
        original = handle.read()
    newline = "\r\n" if "\r\n" in original else "\n"
    marked = newline.join((MARKER_START, section.rstrip().replace("\n", newline), MARKER_END))
    existing_marker = MARKED_SECTION_RE.search(original)
    prefix = original[:existing_marker.start()] if existing_marker else original
    if migrate_lookup:
        prefix = migrate_lookup_rules(prefix, generated)
    if existing_marker:
        block = existing_marker.group()
        if retire_legacy_delegation and DELEGATION_HEADING not in block:
            # Match the old template context so hand-written rules outside the marker survive.
            retired = LEGACY_DELEGATION_CONTEXT.replace(LEGACY_DELEGATION_RULE + "\n", "")
            prefix = prefix.replace(
                LEGACY_DELEGATION_CONTEXT.replace("\n", newline), retired.replace("\n", newline), 1
            )
        if retire_legacy_title_section and "<!-- ANDROID_EASY_RULES_VERSION: 0.6.15 -->" in block:
            prefix = prefix.replace((LEGACY_THREAD_TITLE_SECTION + "\n\n").replace("\n", newline), "", 1)
        suffix = MARKED_SECTION_RE.sub("", original[existing_marker.end():])
        merged = prefix + marked + suffix
    else:
        separator = newline if prefix.endswith(newline) else newline * 2
        merged = prefix + separator + marked + newline
    if merged != original:
        write_text(path, merged, dry_run)


def detect_modules(project: Path) -> list[str]:
    settings = next(
        (project / name for name in ("settings.gradle", "settings.gradle.kts") if (project / name).exists()),
        None,
    )
    if settings is None:
        return []
    # Ignore full-line comments so disabled modules do not receive generated rules.
    content = "\n".join(
        line for line in read_text(settings).splitlines()
        if not re.match(r"^\s*//", line)
    )
    modules: list[str] = []
    for match in re.finditer(r"include\s*(?:\(|)\s*([^\n\r)]*)", content):
        raw = match.group(1)
        modules.extend(re.findall(r"['\"]:([^'\"]+)['\"]", raw))
    modules.extend(re.findall(r"include\s+['\"]:([^'\"]+)['\"]", content))
    return list(dict.fromkeys(modules))


def module_dir(project: Path, module: str) -> Path:
    return project.joinpath(*module.split(":"))


def module_agents_path(module: str) -> str:
    return f"{module.replace(':', '/')}/AGENTS.md"


def detect_app_module(project: Path, modules: list[str]) -> str | None:
    candidates = modules or [p.name for p in project.iterdir() if p.is_dir()]
    for module in candidates:
        build_files = [
            module_dir(project, module) / "build.gradle",
            module_dir(project, module) / "build.gradle.kts",
        ]
        for build_file in build_files:
            if build_file.exists():
                content = read_text(build_file)
                if is_application_module(content):
                    return module
    return "app" if (project / "app").exists() else None


def is_application_module(content: str) -> bool:
    lowered = content.lower()
    if "com.android.application" in lowered:
        return True
    if re.search(r"libs\.plugins\.[a-z0-9_.-]*(?:android[.-])?application\b", lowered):
        return True
    return bool(re.search(r"\bapplicationid\s*(?:=|\s)\s*['\"]", lowered))


def detect_modules_by_keywords(modules: list[str], keywords: tuple[str, ...], exclude: str | None = None) -> list[str]:
    matches: list[str] = []
    for module in modules:
        if module == exclude:
            continue
        normalized = module.lower().replace("_", "-")
        if any(keyword in normalized for keyword in keywords):
            matches.append(module)
    return matches


def detect_root_project_name(project: Path) -> str:
    settings = next(
        (project / name for name in ("settings.gradle", "settings.gradle.kts") if (project / name).exists()),
        None,
    )
    if settings is None:
        return project.name
    content = read_text(settings)
    match = re.search(r"rootProject\.name\s*=\s*['\"]([^'\"]+)['\"]", content)
    return match.group(1) if match else project.name


def read_module_build_file(project: Path, module: str | None) -> str:
    if not module:
        return ""
    for name in ("build.gradle", "build.gradle.kts"):
        build_file = module_dir(project, module) / name
        if build_file.exists():
            return read_text(build_file)
    return ""


def detect_gradle_string(content: str, key: str) -> str | None:
    patterns = [
        rf"\b{re.escape(key)}\s+['\"]([^'\"]+)['\"]",
        rf"\b{re.escape(key)}\s*=\s*['\"]([^'\"]+)['\"]",
    ]
    for pattern in patterns:
        match = re.search(pattern, content)
        if match:
            return match.group(1)
    return None


def find_matching_brace(text: str, open_index: int) -> int:
    depth = 0
    quote: str | None = None
    escape = False
    for index in range(open_index, len(text)):
        char = text[index]
        if quote:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == quote:
                quote = None
            continue
        if char in {"'", '"'}:
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index
    return -1


def extract_gradle_block(content: str, name: str) -> str:
    match = re.search(rf"\b{re.escape(name)}\s*\{{", content)
    if not match:
        return ""
    open_index = match.end() - 1
    close_index = find_matching_brace(content, open_index)
    if close_index == -1:
        return ""
    return content[open_index + 1 : close_index]


def detect_flavor_dimensions(content: str) -> list[str]:
    dimensions: list[str] = []
    for pattern in (
        r"\bflavorDimensions\s*(?:=|\+=)?\s*(?:listOf\s*\()?([^\n\r)]*)",
        r"\bflavorDimensions\.add\s*\(\s*['\"]([^'\"]+)['\"]\s*\)",
    ):
        for match in re.finditer(pattern, content):
            dimensions.extend(re.findall(r"['\"]([^'\"]+)['\"]", match.group(0)))
    return list(dict.fromkeys(dimensions))


def detect_flavor_dimension(block: str) -> str | None:
    match = re.search(r"\bdimension\s*(?:=|\s)\s*['\"]([^'\"]+)['\"]", block)
    return match.group(1) if match else None


def detect_product_flavors(content: str) -> list[tuple[str, str | None]]:
    body = extract_gradle_block(content, "productFlavors")
    if not body:
        return []
    flavors: list[tuple[str, str | None]] = []
    for match in re.finditer(r"\b(?:create|register)\s*\(\s*['\"]([^'\"]+)['\"]\s*\)", body):
        flavor_body = ""
        brace_index = body.find("{", match.end())
        if brace_index != -1:
            close_index = find_matching_brace(body, brace_index)
            if close_index != -1:
                flavor_body = body[brace_index + 1 : close_index]
        flavors.append((match.group(1), detect_flavor_dimension(flavor_body)))

    for match in re.finditer(r"(?m)^\s*([A-Za-z_][A-Za-z0-9_]*)\s*\{", body):
        name = match.group(1)
        if name in {"create", "register"} or any(existing == name for existing, _ in flavors):
            continue
        close_index = find_matching_brace(body, match.end() - 1)
        flavor_body = body[match.end() : close_index] if close_index != -1 else ""
        flavors.append((name, detect_flavor_dimension(flavor_body)))
    return flavors


def detect_default_flavor_selection(content: str) -> list[str]:
    flavors = detect_product_flavors(content)
    if not flavors:
        return []
    dimensions = detect_flavor_dimensions(content)
    if not dimensions:
        return [flavors[0][0]]

    by_dimension: dict[str, str] = {}
    unassigned: list[str] = []
    for name, dimension in flavors:
        if dimension:
            by_dimension.setdefault(dimension, name)
        else:
            unassigned.append(name)

    selected: list[str] = []
    for dimension in dimensions:
        if dimension in by_dimension:
            selected.append(by_dimension[dimension])
        elif unassigned:
            selected.append(unassigned.pop(0))
    return selected or [flavors[0][0]]


def detect_first_flavor(content: str) -> str | None:
    selection = detect_default_flavor_selection(content)
    return selection[0] if selection else None


def capitalize_task_part(value: str) -> str:
    return value[:1].upper() + value[1:] if value else value


def detect_source_root(project: Path, app_module: str | None, namespace: str | None) -> str:
    if not app_module:
        return "<填写主包路径>"
    source_roots = [
        module_dir(project, app_module) / "src" / "main" / "java",
        module_dir(project, app_module) / "src" / "main" / "kotlin",
    ]
    if namespace:
        for src_root in source_roots:
            namespace_path = src_root.joinpath(*namespace.split("."))
            if namespace_path.exists():
                return namespace_path.relative_to(project).as_posix()
    for src_root in source_roots:
        if src_root.exists():
            source_files = sorted(list(src_root.rglob("*.kt")) + list(src_root.rglob("*.java")))
            if source_files:
                return source_files[0].parent.relative_to(project).as_posix()
            return src_root.relative_to(project).as_posix()
    return "<填写主包路径>"


def read_project_signal_text(project: Path, app_module: str | None) -> str:
    candidates = [
        project / "settings.gradle",
        project / "settings.gradle.kts",
        project / "build.gradle",
        project / "build.gradle.kts",
        project / "gradle.properties",
    ]
    if app_module:
        app_dir = module_dir(project, app_module)
        candidates.extend(
            [
                app_dir / "build.gradle",
                app_dir / "build.gradle.kts",
                app_dir / "src" / "main" / "AndroidManifest.xml",
            ]
        )
    parts: list[str] = []
    for path in candidates:
        if path.exists():
            parts.append(read_text(path))
    return "\n".join(parts)


def detect_capability_flags(project: Path, app_module: str | None) -> dict[str, bool]:
    text = read_project_signal_text(project, app_module)
    lowered = text.lower()
    app_dir = module_dir(project, app_module) if app_module else project
    return {
        "compose": any(token in lowered for token in ("androidx.compose", "composeoptions", "kotlin.plugin.compose")),
        "navigation": "androidx.navigation" in lowered,
        "room": "androidx.room" in lowered or "room-runtime" in lowered,
        "webview": "webview" in lowered or "jsbridge" in lowered or (app_dir / "src" / "main" / "assets").exists(),
        "firebase": "firebase" in lowered or "google-services" in lowered,
        "health": "health.connect" in lowered or "health connect" in lowered or "google fit" in lowered,
        "maps": any(token in lowered for token in ("maps", "amap", "baidu", "gaode")),
        "background": any(token in lowered for token in ("androidx.work", "workmanager", "<service", "<receiver")),
        "notifications": "notification" in lowered or "post_notifications" in lowered,
        "permissions": "uses-permission" in lowered or "requestpermissions" in lowered,
    }


def classify_module(project: Path, module: str, app_module: str | None) -> tuple[str, str, str, str | None]:
    normalized = module.lower().replace("_", "-")
    build_content = read_module_build_file(project, module)
    template: str | None = None
    if module == app_module:
        role = "主 Android 应用"
        note = "XML + ViewBinding，Kotlin/Java 混合"
    elif "ble" in normalized or "bluetooth" in normalized:
        role = "BLE/设备通信库"
        note = "协议、连接、同步、本地 AAR/JAR 高风险"
        template = "ble-module-AGENTS.template.md"
    elif any(keyword in normalized for keyword in ("chat", "message", "messaging", "conversation")):
        role = "聊天 UI 组件库"
        note = "保持库职责，不混入 app 业务"
        template = "chatkit-module-AGENTS.template.md"
    elif "skin" in normalized or "theme" in normalized:
        role = "皮肤/主题兼容库"
        note = "public API、attrs、资源名高风险"
        template = "skin-support-module-AGENTS.template.md"
    elif "com.android.library" in build_content:
        role = "Android library 模块"
        note = "保持模块边界、public API 和资源兼容"
        template = "library-module-AGENTS.template.md"
    else:
        role = "项目模块"
        note = "按最近的模块规则和现有结构修改"
    return role, module_agents_path(module), note, template


def build_memory_module_rows(project: Path, modules: list[str], app_module: str | None) -> str:
    if not modules and app_module:
        modules = [app_module]
    rows: list[str] = []
    for module in modules:
        role, agents_path, note, _ = classify_module(project, module, app_module)
        rows.append(f"| `{module}` | {role} | `{agents_path}` | {note} |")
    if not rows:
        rows.append("| 当前 Android 项目 | 项目代码与资源 | 最近的 `AGENTS.md` | 先按任务所在目录定位 |")
    return "\n".join(rows)


def build_memory_directory_rows(project: Path, modules: list[str], app_module: str | None, main_package_path: str) -> str:
    rows: list[str] = []
    if app_module:
        app_dir = module_dir(project, app_module)
        if main_package_path and not main_package_path.startswith("<"):
            rows.append(f"| `{main_package_path}` | 主应用源码入口 |")
        for rel_path, label in (
            (f"{app_module}/src/main/res", "主应用布局、图片、文案、主题和 XML 资源"),
            (f"{app_module}/src/main/assets", "主应用 assets、H5、数据或音频等资源"),
            (f"{app_module}/libs", "主应用本地 AAR/JAR/SO 依赖"),
        ):
            if (project / rel_path).exists():
                rows.append(f"| `{rel_path}` | {label} |")
        if not rows and app_dir.exists():
            rows.append(f"| `{app_module}` | 主应用模块目录 |")

    for module in modules:
        if module == app_module:
            continue
        src_main = module_dir(project, module) / "src" / "main"
        if src_main.exists():
            role, _, _, _ = classify_module(project, module, app_module)
            rows.append(f"| `{module}/src/main` | {role} 源码与资源 |")
        libs_dir = module_dir(project, module) / "libs"
        if libs_dir.exists():
            rows.append(f"| `{module}/libs` | `{module}` 本地 AAR/JAR 依赖 |")

    if not rows:
        rows.append("| `.` | 项目根目录；先查看 `settings.gradle`、构建文件和最近的 `AGENTS.md` |")
    return "\n".join(rows)


def build_context_routes(modules: list[str], app_module: str | None, capability_flags: dict[str, bool]) -> str:
    rows: list[str] = []
    if app_module:
        rows.append(f"| 主应用 UI、页面、网络、ViewModel、资源 | `{module_agents_path(app_module)}` |")
    else:
        rows.append("| Android 代码、资源和构建文件 | 当前任务所在模块最近的 `AGENTS.md` |")

    route_specs = [
        ("BLE、设备协议、连接、同步、OTA", ("ble", "bluetooth")),
        ("聊天消息列表、输入框、Chat UI", ("chat", "message", "messaging", "conversation")),
        ("皮肤兼容、主题模块", ("skin", "theme")),
    ]
    for label, keywords in route_specs:
        matched = detect_modules_by_keywords(modules, keywords, exclude=app_module)
        if matched:
            targets = "、".join(f"`{module_agents_path(module)}`" for module in matched)
            rows.append(f"| {label} | {targets} |")

    platform_topics = []
    if capability_flags.get("compose"):
        platform_topics.append("Compose")
    if capability_flags.get("navigation"):
        platform_topics.append("Navigation")
    if capability_flags.get("room"):
        platform_topics.append("Room")
    for flag, label in (
        ("permissions", "权限"),
        ("notifications", "通知"),
        ("background", "后台任务"),
        ("webview", "WebView/JSBridge/assets"),
        ("health", "Health Connect/健康数据"),
        ("firebase", "Firebase"),
        ("maps", "地图/定位"),
    ):
        if capability_flags.get(flag):
            platform_topics.append(label)
    if platform_topics:
        rows.append(f"| {'、'.join(platform_topics)} | `AGENTS/android-platform-integration-rules.md` |")
    else:
        rows.append("| 权限、通知、后台、WebView/JSBridge、Health Connect、Firebase、地图、签名发布 | `AGENTS/android-platform-integration-rules.md` |")

    return "\n".join(rows)


def detect_android_values(project: Path, app_module: str | None) -> dict[str, str]:
    modules = detect_modules(project)
    app_build = read_module_build_file(project, app_module)
    capability_flags = detect_capability_flags(project, app_module)
    namespace = detect_gradle_string(app_build, "namespace")
    application_id = detect_gradle_string(app_build, "applicationId")
    flavor_selection = detect_default_flavor_selection(app_build)
    variant_prefix = "".join(capitalize_task_part(flavor) for flavor in flavor_selection)
    main_package_path = detect_source_root(project, app_module, namespace)
    app_agents_path = module_agents_path(app_module) if app_module else "<填写主应用模块>/AGENTS.md"
    app_identity_parts = []
    if namespace:
        app_identity_parts.append(f"namespace 为 `{namespace}`")
    if application_id:
        app_identity_parts.append(f"applicationId 为 `{application_id}`")
    if len(flavor_selection) == 1:
        app_identity_parts.append(f"默认 flavor 为 `{flavor_selection[0]}`")
    elif flavor_selection:
        app_identity_parts.append(
            f"默认 flavor 组合为 `{variant_prefix[:1].lower() + variant_prefix[1:]}`"
        )
    app_identity_line = "，".join(app_identity_parts) + "。" if app_identity_parts else "未自动识别 namespace/applicationId/flavor，修改构建配置前先读取 app build.gradle。"
    values = {
        "root_project_name": detect_root_project_name(project),
        "modules": "<填写模块名>",
        "app_module": app_module or "<填写 app 模块名>",
        "app_agents_path": app_agents_path,
        "main_package_path": main_package_path,
        "app_identity_line": app_identity_line,
        "context_routes": build_context_routes(modules, app_module, capability_flags),
        "assemble_task": ".\\gradlew.bat :app:assembleDebug",
        "unit_test_task": ".\\gradlew.bat :app:testDebugUnitTest",
        "connected_test_task": ".\\gradlew.bat :app:connectedDebugAndroidTest",
    }
    if modules:
        values["modules"] = "、".join(modules)
    if app_module:
        values["assemble_task"] = f".\\gradlew.bat :{app_module}:assemble{variant_prefix}Debug"
        values["unit_test_task"] = f".\\gradlew.bat :{app_module}:test{variant_prefix}DebugUnitTest"
        values["connected_test_task"] = f".\\gradlew.bat :{app_module}:connected{variant_prefix}DebugAndroidTest"
    values["memory_module_rows"] = build_memory_module_rows(project, modules, app_module)
    values["memory_directory_rows"] = build_memory_directory_rows(project, modules, app_module, values["main_package_path"])
    return values


def fill_template(text: str, values: dict[str, str]) -> str:
    replacements = {
        "`<填写模块名>`": f"`{values['modules']}`",
        "`<填写 app 模块名>`": f"`{values['app_module']}`",
        "`<填写 app AGENTS 路径>`": f"`{values['app_agents_path']}`",
        "<填写 app AGENTS 标题>": values["app_agents_path"],
        "`<填写主包路径>`": f"`{values['main_package_path']}`",
        "`<填写 app 主包路径>`": f"`{values['main_package_path']}`",
        "`<填写 app debug assemble 命令>`": f"`{values['assemble_task']}`",
        "`<填写根项目名>`": f"`{values['root_project_name']}`",
        "`<填写 app 标识信息>`": values["app_identity_line"],
        "| `<app>` | 主 Android 应用 | `app/AGENTS.md` | XML + ViewBinding，Kotlin/Java 混合 |\n| `<library>` | 库模块 | `<library>/AGENTS.md` | 保持模块职责 |": values[
            "memory_module_rows"
        ],
        "| `<填写目录>` | `<填写业务说明>` |": values["memory_directory_rows"],
        "<填写上下文路由>": values["context_routes"],
        ".\\gradlew.bat :app:assembleDebug": values["assemble_task"],
        ".\\gradlew.bat :app:testDebugUnitTest": values["unit_test_task"],
        ".\\gradlew.bat :app:connectedDebugAndroidTest": values["connected_test_task"],
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text


def generated_agents_section(rules_pack: Path = DEFAULT_RULES_PACK) -> str:
    return read_text(rules_pack / PROJECT_MANAGED_RULES).strip()


def generated_root_section(values: dict[str, str], rules_pack: Path = DEFAULT_RULES_PACK) -> str:
    return f"""{generated_agents_section(rules_pack)}

## 项目入口信息

- 根项目名：`{values['root_project_name']}`。
- 当前启用模块：`{values['modules']}`。
- 主应用源码入口：`{values['main_package_path']}`。
- 主应用 assemble：`{values['assemble_task']}`。
- 主应用单元测试：`{values['unit_test_task']}`。"""


def generated_app_section(values: dict[str, str]) -> str:
    return f"""## AndroidEasyRules 应用模块入口

- 权限、设备及构建边界遵守项目根 `AGENTS.md`。布局默认按 `AGENTS/rtl-layout-rules.md` 检查 RTL。
- 弹框和底部面板优先复用公共组件，按 `AGENTS/screenshot-ui-rules.md` 验证。
- DTO、缓存模型与反射入口按 `AGENTS/r8-proguard-rules.md` 检查实际序列化和生效的 keep。
- 用户文字写各语言 `strings.xml`，同任务覆盖实际语言，报告其他 XML 中已存在的字符串 key。细则见 `AGENTS/multilang-string-rules.md`。
- 主应用源码入口：`{values['main_package_path']}`。
- {values['app_identity_line']}
- app assemble：`{values['assemble_task']}`。
- app 单元测试：`{values['unit_test_task']}`。"""


def generated_memory_section(values: dict[str, str]) -> str:
    return f"""## AndroidEasyRules 自动索引补充

本段由 importer 根据当前项目结构生成；如果与手工索引冲突，以当前代码和 Gradle 配置为准，并同步修正 `MEMORY.md`。

### 自动模块索引

| 模块 | 作用 | 优先规则 | 注意事项 |
| --- | --- | --- | --- |
{values['memory_module_rows']}

### 自动目录索引

| 目录/文件 | 内容 |
| --- | --- |
{values['memory_directory_rows']}

### 维护提示

- 新增、删除或重命名重要模块和业务入口时，同步更新本索引。"""


def claude_entry() -> str:
    return """# CLAUDE.md

This project uses `AGENTS.md` as the canonical AI-agent rule source.

Claude Code should:

- Read `AGENTS.md` first and follow it as the full project rule set.
- Treat this file as a thin entrypoint, not a second copy of the rules.
- Avoid duplicating or drifting rules between `CLAUDE.md` and `AGENTS.md`.
- When updating project rules, update `AGENTS.md` and keep this file thin.
"""


def gemini_entry() -> str:
    return """# GEMINI.md

This project uses `AGENTS.md` as the canonical AI-agent rule source.

@./AGENTS.md

Keep this file as a thin entrypoint. Update project rules in `AGENTS.md` only.
"""


def copilot_entry() -> str:
    return """# GitHub Copilot Instructions

This project uses `AGENTS.md` as the canonical AI-agent rule source.

@../AGENTS.md

Keep this file as a thin entrypoint. Update project rules in `AGENTS.md` only.
"""


def codebuddy_entry() -> str:
    return """## AndroidEasyRules rule source

Use the project-root `AGENTS.md` as the canonical complete AI-agent rule source. Keep `CODEBUDDY.md` as a thin entrypoint and update shared rules only in `AGENTS.md`.
"""


def global_rules_section(rules_pack: Path) -> str:
    lines = read_text(rules_pack / "global-AGENTS.md").strip().splitlines()
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    while lines and not lines[0].strip():
        lines.pop(0)
    return "\n".join(lines).strip()


def global_rule_paths(user_home: Path) -> dict[str, tuple[Path, str]]:
    return {
        "codex": (user_home / ".codex" / "AGENTS.md", "# AGENTS.md"),
        "claude": (user_home / ".claude" / "CLAUDE.md", "# CLAUDE.md"),
        "workbuddy": (user_home / ".codebuddy" / "CODEBUDDY.md", "# CODEBUDDY.md"),
    }


def merge_thin_entrypoint(
    path: Path,
    entry: str,
    dry_run: bool,
    *,
    create_if_missing: bool = True,
) -> None:
    if not path.exists():
        if create_if_missing:
            write_text(path, entry.rstrip() + "\n", dry_run)
        return

    original = read_text(path)
    pattern = re.compile(
        rf"{re.escape(MARKER_START)}.*?{re.escape(MARKER_END)}",
        re.DOTALL,
    )
    if original.strip() == entry.strip():
        return
    if pattern.search(original) and not pattern.sub("", original).strip():
        write_text(path, entry.rstrip() + "\n", dry_run)
        return
    merge_marked_file(path, entry, entry, dry_run)


def copy_rule_files(rules_pack: Path, target: Path, dry_run: bool) -> None:
    agents_dir = target / "AGENTS"
    if not dry_run:
        agents_dir.mkdir(parents=True, exist_ok=True)
    for name in RULE_FILES:
        src = rules_pack / name
        dst = agents_dir / name
        if not src.exists():
            continue
        if dry_run:
            print(f"[dry-run] copy {src} -> {dst}")
        else:
            shutil.copy2(src, dst)
            print(f"[copy] {dst}")


def strip_template_managed_sections(template: str) -> str:
    """Keep upgradeable defaults only in the generated managed block.

    This operates on a source template, never on user-authored project content.
    """
    for heading in ("## 默认组件与数据边界检查\n", "## 规则与 Skill 生成\n"):
        prefix, found, suffix = template.partition(heading)
        if found:
            _, next_heading, remaining = suffix.partition("\n## ")
            template = prefix.rstrip() + ("\n\n## " + remaining if next_heading else "\n")
    return template


def copy_module_rules(
    rules_pack: Path,
    target: Path,
    app_module: str | None,
    values: dict[str, str],
    rules_version: str,
    dry_run: bool,
) -> None:
    if app_module and module_dir(target, app_module).exists():
        src = rules_pack / "android-app-AGENTS.template.md"
        dst = module_dir(target, app_module) / "AGENTS.md"
        if src.exists():
            template = strip_template_managed_sections(fill_template(read_text(src), values))
            app_section = generated_app_section(values)
            # Keep upgradeable business checks in the managed block only.
            heading = "## 数据与交互一致性\n"
            prefix, found, suffix = template.partition(heading)
            if found:
                business, next_heading, remaining = suffix.partition("\n## ")
                app_section += "\n\n" + heading + business.rstrip()
                template = prefix.rstrip() + ("\n\n## " + remaining if next_heading else "\n")
            merge_marked_file(
                dst,
                template,
                versioned_section(app_section, rules_version),
                dry_run,
            )

    modules = detect_modules(target)
    for module in modules:
        if module == app_module or not module_dir(target, module).exists():
            continue
        _, _, _, template_name = classify_module(target, module, app_module)
        if template_name is None:
            continue
        src = rules_pack / template_name
        dst = module_dir(target, module) / "AGENTS.md"
        if src.exists():
            module_values = dict(values)
            module_values["module"] = module
            generated = fill_template(read_text(src).replace("<module>", module), module_values)
            merge_marked_file(
                dst,
                generated,
                versioned_section(
                    "## AndroidEasyRules 模块入口\n\n"
                    "按项目根 `AGENTS.md` 执行授权与验证规则。布局默认检查阿拉伯语 RTL，"
                    "参见根目录 `AGENTS/rtl-layout-rules.md`。",
                    rules_version,
                ),
                dry_run,
                migrate_lookup=template_name == "ble-module-AGENTS.template.md",
            )


def warn_if_generated_text_has_issues(label: str, text: str, rules_pack: Path) -> list[str]:
    issues: list[str] = []
    if UNFILLED_PLACEHOLDER_RE.search(text):
        issues.append(f"{label} still contains an unfilled placeholder")
    for pattern in PLACEHOLDER_PATTERNS:
        if pattern in text:
            issues.append(f"{label} still contains placeholder pattern: {pattern}")

    real_paths = {
        str(rules_pack),
        str(rules_pack).replace("\\", "/"),
        str(rules_pack.parents[3]) if len(rules_pack.parents) > 3 else "",
        str(rules_pack.parents[3]).replace("\\", "/") if len(rules_pack.parents) > 3 else "",
    }
    for real_path in sorted(path for path in real_paths if path):
        if real_path in text:
            issues.append(f"{label} contains local AndroidEasyRules source path: {real_path}")
    for issue in issues:
        print(f"[warning] {issue}")
    return issues


def validate_generated_texts(
    rules_pack: Path,
    values: dict[str, str],
    root_text: str,
    memory_text: str,
    strict: bool = False,
) -> None:
    texts = {
        "AGENTS.md": root_text,
        "MEMORY.md": memory_text,
        "CLAUDE.md": claude_entry(),
        "GEMINI.md": gemini_entry(),
        ".github/copilot-instructions.md": copilot_entry(),
        "CODEBUDDY.md": codebuddy_entry(),
    }
    app_template = rules_pack / "android-app-AGENTS.template.md"
    if app_template.exists():
        texts["app/AGENTS.md"] = fill_template(read_text(app_template), values)
    for name in RULE_FILES:
        rule_file = rules_pack / name
        if rule_file.exists():
            texts[f"AGENTS/{name}"] = read_text(rule_file)

    issues = [
        issue
        for label, text in texts.items()
        for issue in warn_if_generated_text_has_issues(label, text, rules_pack)
    ]
    if strict and issues:
        raise ValueError("Generated rules contain unsafe leftovers: " + "; ".join(issues))


def sync_global_rules(
    rules_pack: Path,
    hosts: list[str] | tuple[str, ...],
    dry_run: bool,
    strict: bool = False,
    user_home: Path | None = None,
) -> None:
    if not hosts:
        return

    unknown = [host for host in hosts if host not in GLOBAL_HOSTS]
    if unknown:
        raise ValueError("Unsupported global host: " + ", ".join(unknown))

    rules_version = read_rules_version(rules_pack)
    section = versioned_section(global_rules_section(rules_pack), rules_version)
    issues = warn_if_generated_text_has_issues("global user rules", section, rules_pack)
    if strict and issues:
        raise ValueError("Global rules contain unsafe leftovers: " + "; ".join(issues))

    resolved_home = (user_home or Path.home()).resolve()
    paths = global_rule_paths(resolved_home)
    ensure_no_downgrade(
        rules_version, [paths[host][0] for host in hosts], resolved_home / ".android-easy-rules" / "VERSION"
    )
    for host in dict.fromkeys(hosts):
        path, heading = paths[host]
        merge_marked_file(path, heading, section, dry_run)
        print(f"[global] host={host} path={path}")
    install_version_checker(rules_pack, resolved_home, dry_run)


def install_version_checker(rules_pack: Path, user_home: Path, dry_run: bool) -> None:
    checker_source = Path(__file__).resolve().with_name("check_android_easy_rules_version.py")
    version_source = rules_pack / "VERSION"
    destinations = (
        (checker_source, user_home / ".android-easy-rules" / "check_version.py"),
        (version_source, user_home / ".android-easy-rules" / "VERSION"),
    )
    for source, destination in destinations:
        if not source.is_file():
            raise FileNotFoundError(f"Version checker asset is missing: {source}")
        if dry_run:
            print(f"[dry-run] copy {source} -> {destination}")
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        print(f"[copy] {destination}")


def import_rules(
    target: Path,
    rules_pack: Path,
    dry_run: bool,
    strict: bool = False,
    global_hosts: list[str] | tuple[str, ...] = (),
    user_home: Path | None = None,
) -> None:
    rules_version = read_rules_version(rules_pack)
    modules = detect_modules(target)
    app_module = detect_app_module(target, modules)
    values = detect_android_values(target, app_module)

    root_template = fill_template(read_text(rules_pack / "root-AGENTS.template.md"), values)
    root_section = generated_root_section(values, rules_pack)
    memory_template = fill_template(read_text(rules_pack / "MEMORY.template.md"), values)
    validate_generated_texts(
        rules_pack, values, root_template + "\n" + root_section, memory_template, strict=strict
    )

    missing_rules = [name for name in RULE_FILES if not (rules_pack / name).exists()]
    if missing_rules:
        message = "Rules pack is missing: " + ", ".join(missing_rules)
        if strict:
            raise FileNotFoundError(message)
        print(f"[warning] {message}")

    ensure_no_downgrade(
        rules_version, [target / "AGENTS.md", *(target / module_agents_path(module) for module in modules)]
    )
    if global_hosts:
        resolved_home = (user_home or Path.home()).resolve()
        paths = global_rule_paths(resolved_home)
        unknown = [host for host in global_hosts if host not in paths]
        if unknown:
            raise ValueError("Unsupported global host: " + ", ".join(unknown))
        ensure_no_downgrade(
            rules_version, [paths[host][0] for host in global_hosts], resolved_home / ".android-easy-rules" / "VERSION"
        )

    ensure_verification_gitignore(target, dry_run)
    merge_marked_file(
        target / "AGENTS.md",
        root_template,
        versioned_section(root_section, rules_version),
        dry_run,
        retire_legacy_delegation=DELEGATION_HEADING in root_section,
        retire_legacy_title_section=THREAD_TITLE_HEADING in root_section,
        migrate_lookup=True,
    )
    merge_thin_entrypoint(target / "CLAUDE.md", claude_entry(), dry_run)
    merge_thin_entrypoint(target / "GEMINI.md", gemini_entry(), dry_run)
    merge_thin_entrypoint(target / ".github" / "copilot-instructions.md", copilot_entry(), dry_run)
    merge_thin_entrypoint(
        target / "CODEBUDDY.md",
        codebuddy_entry(),
        dry_run,
        create_if_missing=False,
    )
    merge_marked_file(target / "MEMORY.md", memory_template, generated_memory_section(values), dry_run,
                      migrate_lookup=True)
    copy_rule_files(rules_pack, target, dry_run)
    copy_module_rules(rules_pack, target, app_module, values, rules_version, dry_run)
    sync_global_rules(
        rules_pack,
        global_hosts,
        dry_run,
        strict=strict,
        user_home=user_home,
    )

    print("[summary]")
    print(f"target={target}")
    print(f"modules={values['modules']}")
    print(f"app_module={app_module or 'not-detected'}")
    print(f"global_hosts={','.join(global_hosts) if global_hosts else 'none'}")


def parse_global_hosts(value: str) -> list[str]:
    hosts = list(dict.fromkeys(part.strip().lower() for part in value.split(",") if part.strip()))
    unknown = [host for host in hosts if host not in GLOBAL_HOSTS]
    if unknown:
        raise ValueError(
            "Unsupported --global-hosts value: "
            + ", ".join(unknown)
            + ". Expected any of: "
            + ", ".join(GLOBAL_HOSTS)
        )
    return hosts


def main() -> int:
    parser = argparse.ArgumentParser(description="Import AndroidEasyRules into an Android project.")
    parser.add_argument("target", type=Path, help="Target Android project root.")
    parser.add_argument(
        "--rules-pack",
        type=Path,
        default=DEFAULT_RULES_PACK,
        help="Path to the AndroidEasyRules rules pack.",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print actions without writing files.")
    parser.add_argument(
        "--global-hosts",
        default="",
        metavar="HOSTS",
        help="Also merge user-level rules for comma-separated hosts: codex,claude,workbuddy.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail on missing bundled rules or unfilled generated placeholders.",
    )
    args = parser.parse_args()

    target = args.target.resolve()
    rules_pack = args.rules_pack.resolve()
    if not target.exists():
        raise SystemExit(f"Target does not exist: {target}")
    if not rules_pack.exists():
        raise SystemExit(f"Rules pack does not exist: {rules_pack}")
    try:
        global_hosts = parse_global_hosts(args.global_hosts)
    except ValueError as exc:
        parser.error(str(exc))
    try:
        import_rules(
            target,
            rules_pack,
            args.dry_run,
            strict=args.strict,
            global_hosts=global_hosts,
        )
    except (FileNotFoundError, ValueError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
