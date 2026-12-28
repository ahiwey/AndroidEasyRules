# Import and Global Sync

Load only for requested import/update/global sync, not ordinary App work or focused Skill maintenance.

## Workflow

Use this skill to install the bundled Android rules pack, or a compatible external AGENTS rules-pack directory, into the current Android project.

1. Identify the target project root.
   - Default to the current working directory.
   - If the user names another path, use that path.
   - Do not import into a non-Android project unless the user explicitly asks for a generic rules import.

2. Identify the rules pack.
   - Default to the bundled `assets/rules-pack/` directory.
   - If the user names an external rules-pack path such as `E:\...\AGENTS`, read that directory's `README.md` and `IMPORT.md` first.
   - Use the importer with `--rules-pack <path>` for external packs that include `project-managed-rules.md`. Keep a legacy external pack paired with its original importer.
   - If the user asks to update from `ahiwey/AndroidEasyRules` or `https://github.com/ahiwey/AndroidEasyRules.git`, clone or pull that repository into a local cache directory first, then run the cached importer against the target project.
   - Do not automatically update from GitHub just because a project is opened; only do it when the user explicitly asks for the latest AndroidEasyRules.

3. Check the target root, existing managed versions and the requested scope. The importer detects modules, entrypoints and capability routes. Read specific Gradle or rule files only to resolve ambiguities in the preview.

4. Run the bundled importer:

```bash
python scripts/import_android_easy_rules.py <target-project-root>
```

Use `--strict` when validating the bundled pack or when an external pack must fail on missing rules or unfilled generated placeholders.

For an external rules pack:

```bash
python scripts/import_android_easy_rules.py <target-project-root> --rules-pack <rules-pack-path>
```

Use `--dry-run` first when the target already has substantial rules files, when the user supplies an external rules pack, or when you need to preview generated paths.

When the user explicitly asks to sync personal global rules, preview the requested hosts first:

```bash
python scripts/import_android_easy_rules.py <target-project-root> --global-hosts codex,claude,workbuddy --dry-run --strict
```

Remove `--dry-run` only after the paths and merged scope are confirmed. Without `--global-hosts`, do not modify user-level rule files.

An explicit global sync also installs the version checker under `~/.android-easy-rules/`. Use it for a real branch change or on request. A check can report a version and has no import side effect.

5. Review the generated or merged files:
   - `AGENTS.md` is the canonical full AI-agent rule source for Codex and compatible tools such as Kimi Code, Qoder, and CodeBuddy.
   - `CLAUDE.md`, `GEMINI.md`, and `.github/copilot-instructions.md` are thin entrypoints pointing to `AGENTS.md`.
   - Do not create `CODEBUDDY.md` when it is absent because CodeBuddy falls back to `AGENTS.md`; when it already exists, merge only a marked thin entrypoint.
   - `MEMORY.md` is a project index and must not contain source-project business details.
   - Check the five shortcuts by intent, including natural phrasing before or after the request. Quoted examples and rule maintenance do not trigger them. `先采访我` asks questions and waits. `先给方案` waits for confirmation even for Quick changes. `直接做` proceeds within scope. Otherwise, writes require a proposal and confirmation unless the goal, edit, impact and acceptance criteria are clear for a small Quick change.
   - `优化提示词` returns only a reusable prompt. `优化并出方案` adds a proposal and waits for confirmation. Prefer `prompt-optimizer` when available. Verify both shortcuts without it using the bundled Karpathy guidelines. A bare shortcut reuses the latest clear request. Omit the rewrite instruction so resubmitting the prompt asks for a proposal by default. Neither shortcut executes the underlying task.
   - `AGENTS/` also contains focused rule files for Karpathy behavior guidelines, testing, UI screenshots, image resources, custom views, commit migration, recording SDK/AAR flows, multilang strings, Android platform integration, neat-freak knowledge closeout, and R8/ProGuard.
   - The plugin also provides `android-fast-workflow` for fast Android task routing, screenshot recognition, compile-speed decisions, and MEMORY.md alias alignment.
   - The plugin separately provides `reasoning-playbooks` as an opt-in “常见 Prompt” skill. It is not copied into project or user-level rules by this importer.

6. If the importer cannot infer a detail, replace placeholders conservatively:
   - module list
   - app module
   - namespace/applicationId
   - flavor-specific Gradle tasks
   - main source package path

## Merge Rules

- Preserve existing user preferences and hard constraints.
- For existing root rules, replace the AndroidEasyRules marked block from `project-managed-rules.md`. For a new root, create the surrounding structure from `root-AGENTS.template.md`. Outside the marker, preserve user content and migrate only exact, known template text.
- A source version lower than any affected project/module or selected global version aborts the import before writes. Use a current pack when the preview reports a version conflict.
- Do not copy source-project package names, branches, brands, signing config, privacy links, or business indexes.
- Do not generate `CLUADE.md`; treat that spelling as a typo unless the user explicitly asks for compatibility.
- Keep every vendor entrypoint thin so `AGENTS.md` remains the single complete rules source.
- Keep global sync opt-in. Merge only the AndroidEasyRules marked section into `%USERPROFILE%/.codex/AGENTS.md`, `%USERPROFILE%/.claude/CLAUDE.md`, or `%USERPROFILE%/.codebuddy/CODEBUDDY.md`, preserving existing content.


## Bundled Resources

- `assets/rules-pack/`: Android rules templates and focused rule files, including Chinese Karpathy behavior guidelines, Android platform integration rules, and neat-freak knowledge closeout rules adapted from `KKKKhazix/khazix-skills/neat-freak` under MIT License. Its `reasoning-playbooks.md` supports the standalone plugin skill and is intentionally excluded from imports.
- `scripts/import_android_easy_rules.py`: conservative importer for AGENTS, CLAUDE, MEMORY, and `AGENTS/` rule files.
- `scripts/validate_android_easy_rules.py`: standard-library self-check for pack completeness, UTF-8, source leakage, detection routes, idempotent fixture import, and A+ health score output.

## Validation

After importing into a target project:

- Read `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.github/copilot-instructions.md`, and `MEMORY.md` as UTF-8.
- Confirm every generated or merged vendor entrypoint points to `AGENTS.md` and does not duplicate the full rules.
- Confirm imported project and user-level rules do not contain `AGENTS/reasoning-playbooks.md` or the “常见 Prompt” routing section.
- Confirm imported project and user-level rules retain the default prompt-enhancement flow, proposal gate, and explicit override entries.
- When global hosts were requested, confirm existing user rules were preserved, each target has one AndroidEasyRules marker, and a second sync is idempotent.
- Confirm generated rules do not mention source-project-specific package names, flavors, branches, concrete local cache paths, or business names; generic variables such as `%USERPROFILE%` are allowed for the GitHub update flow.
- Do not run Android Gradle for rules-only imports unless the user asks or the import also changes Android code/resources.

For a rules-only change, run:

```bash
python scripts/validate_android_easy_rules.py
python scripts/import_android_easy_rules.py <target-project-root> --dry-run --strict
```

The validator must report `health_grade=A+` or higher before exporting or publishing the rules pack. This is pack structure/import integrity only, not Skill behavior or App visual quality. Workflow/tool changes also need observable case replay and relevant tool tests; report unverified behavior separately rather than assigning a quality score from keywords.

## Local verification artifacts

- Project imports preserve existing `.gitignore` bytes and append the root-only `/testdocs/` ignore when needed. Dry runs do not write, and repeated imports are idempotent.
- Save new verification reports, screenshots, recordings, logs, temporary scripts and fixtures under `testdocs/<YYYY-MM-DD-task>/`; create it only when needed. This convention supplies the default destination without another location question.
- Keep durable documentation in `docs/` and versioned tests or screenshot baselines in their existing test directories. Do not migrate historical documentation, untrack files, or alter the Git index without separate authorization.
- Verify both the imported policy and actual Git ignore behavior; adding an ignore does not hide already tracked or staged files.
