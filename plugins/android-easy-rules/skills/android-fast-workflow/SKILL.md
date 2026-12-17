---
name: android-fast-workflow
description: Route ambiguous Android work across design, code and verification. Use for screenshot recognition, XLog requests (日志排查, 日志验证, 加日志), compile/build speed, MEMORY.md name mismatch or shared build/device contention. Known edits with a clear project path need no routing pass.
---

# Android Fast Workflow

Own routing, scope and verification selection. Lanhu owns design interpretation and page/state implementation; Android Easy Rules owns rule import/maintenance. Load each owner once and reuse one mapping. A plugin mention during App work does not request a rules import.

## Route First

- Read the relevant code when the exact file is known. Use targeted `rg` for a known page, resource, or symbol. When the area is unclear, search `MEMORY.md` by keyword or alias. Read the nearest module rules. Ask only if multiple candidate areas would change the implementation.
- Quick requires a small change with a clear goal, concrete edit, impact scope, and acceptance criteria. File names, screenshots, and stack traces help locate the issue. Before writing, tell the user which file and function, resource key, or setting will change, what will change, the affected scope, and how to verify the expected result. For other changes, present a proposal and wait for explicit confirmation unless the user clearly asks you to proceed directly. When the user asks for a proposal first, wait for confirmation even for Quick changes.
- Strict covers BLE/protocol, SDK/AAR, migration, R8/release or state/ownership bugs. Follow the proposal gate and use the relevant focused workflow and a small state × event × expected-output matrix.
- Analysis-only: inspect/compare/plan without edits. A pending proposal is not an implementation to continue without confirmation.
- Rework: “还是不对/没画好/继续微调/仍会复现”. Reopen latest affected evidence, parent layout/current diff and actual resource before editing; do not keep guessing parameters.
- Approved plan: one current-diff feasibility check, then implement. Reopen only changed or disproven parts.

## Pick One Implementation Path

| Trigger | Owner / focused rule |
| --- | --- |
| Lanhu/local design directories or multiple pages/states | Check the project UI decision log by entry and state. Use available `lanhu-android-fast-workflow` and project screenshot rules. For multi-page decisions still open after both sources, offer per-issue screenshots and separate chats once. Wait for explicit choices. |
| Local screenshot delta | `AGENTS/screenshot-ui-rules.md` |
| Images/icons/shared resources | `AGENTS/image-resource-rules.md` |
| Canvas/charts | `AGENTS/custom-view-chart-rules.md` |
| Commit/branch migration | `commit-migration` and project migration rules |
| New/changed DTO, JSON cache, nested enum or reflection entry | Scoped serialization check in project R8 rules; available `android-r8-release-audit` local mode, not an App-wide audit |
| R8/minify | Project R8 rules; available `android-r8-release-audit`, with `r8-analyzer` only as optional analysis support |
| Build, device, stateful bug or interrupted verification | [Verification](references/verification.md) and relevant project testing rules |

Do not install missing skills automatically. Without Lanhu, use project screenshot/resource/chart rules. General UI/UX review is for a whole redesign or requested experience review.

## Default RTL Checkpoint

Every new or modified Android layout must adapt to Arabic RTL without an extra user request, including Quick spacing fixes, XML/style, dynamic code and custom drawing. Read the project `AGENTS/rtl-layout-rules.md`; when absent, use the [bundled RTL contract](../android-easy-rules/assets/rules-pack/rtl-layout-rules.md) without importing it. Inspect only changed/new files, necessary parents and affected shared call sites. Apply semantic start/end, classify physical-coordinate exceptions, keep continuous timelines locally LTR and calendar/navigation RTL unless the product explicitly differs. Finish the scoped static check before delivery; visual/device/dependency authorization remains governed by Verification Selection.

## Implementation Checkpoint

For every new/changed App-owned dialog, sheet or picker, first locate a matching shared implementation, its real caller and effective theme/layout resources. Reuse it by default and name the source; an unstyled platform/Material dialog is not the project default. Ask once about a different style or wider shared impact unless explicitly approved in this scope. Follow the project screenshot rules or Lanhu resource-reuse reference; preserve selection, cancel/confirm and lifecycle behavior.

Reuse shared components against one confirmed contract: canonical implementation, specification source, callbacks/state keys and real call sites. Check existing/concurrent changes before proposing dimensions. A new page consumes the contract; a scoped common change updates it once. Conflicting product chapters or active changes require a decision on that conflict only; file timestamps are not approval.

Check only affected data labels/fields/units/ranges, chart semantics, locales and shared behavior. For text/animation layout, cross-page data or legends, settings persistence/readback, failure-state interaction, or request payloads, read only the matching [Implementation Checks](references/implementation-checks.md) section during implementation or rework; do not run a full-page audit. Respect product/design precedence; distinguish page, dialog and draft states. Missing backend support remains a declared draft/placeholder boundary. Whole-background continuity and animation follow the Lanhu visual contract; copied assets or all-zero screenshots do not prove completion.

## Verification Selection

For Android requests using “日志排查”, “日志验证”, or “加日志”, follow the [XLog device workflow](references/verification.md#xlog-device-verification). Add XLog, complete scoped static checks, then ask once for manual or automatic verification on a physical device unless the user already chose in this task.

For UI/layout/interaction work, implement, complete minimal static checks and fix findings; then ask once for Paparazzi, device/emulator or static only, unless selected in this scope. Data-only and rules-only work does not need a screenshot-choice prompt. Before selection, do not run screenshots or probe/use devices. Paparazzi does not authorize ADB or dependencies. Existing values usually need static checks; new resources may need one resource task; type boundaries one compile/test; an APK or uncovered integration boundary may need assemble. Details and shared-session contention handling are in [Verification](references/verification.md).

Report static, component visual and real-host/runtime evidence separately. Old screenshots, tests or installed APKs do not validate changed source; format health is not App quality. For multilingual size/centering reviews, use the focused locale/layout section in [Verification](references/verification.md#focused-localelayout-evidence); representative configurations and temporary test entrypoints have explicit coverage limits.

## Index and Resume

Keep baseline, confirmed boundary, dated evidence, fixed/unverified items and next step. For task review, select by project and stated time/order, summarize before output, and distinguish proposals, questions, interrupted/empty turns and reports. A final-phase tag alone is not delivery. Missing recent text is a retrieval gap; consult scoped artifacts instead of treating old failure as current. Historical authorization never transfers.

Correct wrong indexes or changed business entries in MEMORY.md; use aliases, canonical entry, layout/data/resource locations and key risks. Do not store transient dimensions, task ownership or build status there; link existing product decisions or verification records. Keep project facts out of generic skills.
