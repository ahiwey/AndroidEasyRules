---
name: android-easy-rules
description: Import or maintain adaptive Chinese Android agent rules and the AndroidEasyRules pack, with optional explicitly requested user-level sync. Use for rules import, canonical AGENTS/thin entrypoints, rule maintenance or export; ordinary Android implementation does not require importing rules.
---

# Android Easy Rules

Choose the operation before scanning or writing.

| Request | Path |
| --- | --- |
| Import/apply/update project rules | [Import workflow](references/import-workflow.md); default target is the current Android project |
| Explicit user-level sync | Same workflow with only requested `--global-hosts`; preview merged paths first |
| Improve/audit this Skill or pack | Maintenance below; no App-wide scan or import merely because the plugin was mentioned |

Read the entrypoint once and only the reference for this operation. Do not install tools or pull a newer pack unless requested.

## Maintenance and Export Rule Improvements

- Change the confirmed source. Find the installed copy only if activation is requested, and preserve user changes.
- Use the confirmed proposal as the boundary. Read only changed rules/tools and relevant failure evidence; do not restart project discovery or import all templates.
- Put personal defaults in `global-AGENTS.md`, project defaults that must update in `project-managed-rules.md`, and new-project structure in `root-AGENTS.template.md`. Keep detailed checks in their focused rule and keep project-specific facts in project files.
- Validate the candidate before replacing authorized installed copies. Report source edits, activation, version changes and publication according to what was executed.

## Validation

For pack changes run the existing validator and strict import preview:

```bash
python scripts/validate_android_easy_rules.py
python scripts/import_android_easy_rules.py <target-project-root> --dry-run --strict
```

Validate affected Skill metadata/references and changed tools. Preserve user content, canonical AGENTS plus thin vendor entrypoints, source-fact isolation and import idempotence. Exact merge rules and import checks are in [Import workflow](references/import-workflow.md).

Require `health_grade=A+` or higher for pack structure and import integrity. For routing or workflow changes, replay the same tasks and compare actual decisions, tool calls and validation outcomes. Report timing or Token usage only when measured. Rules-only work needs no Android build or device validation.
