# Appwright Bundled Skills Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add six bundled, Chinese-documented Skills that are globally configurable and available to the Agent through a safe, request-scoped `read_skill` tool.

**Architecture:** Parse and validate bundled Skill packages in EditRunKit, persist optional Skill switches in global `UserDefaults`, and take an immutable Skill snapshot at the start of every Agent request. Keep `read_skill` in the frozen tool list and its stable usage rule in the frozen system prompt; append the enabled Skill catalog to each request message so settings changes affect the next request without invalidating signed thinking blocks.

**Tech Stack:** Swift 5 language mode, Foundation, SwiftUI, Observation, Swift Package Manager tests, XcodeGen project resources, XCTest.

**Spec:** `docs/superpowers/specs/2026-12-14-bundled-skills-design.md`

## Global Constraints

- iOS deployment target remains 17.0.
- Bundle format is `manifest.json + SKILL.md + references/` and schema version is exactly `1`.
- Every bundled Skill provides English and `zh-Hans` names and descriptions; the full `SKILL.md` is written in Simplified Chinese.
- `build-fix-verify` and `security-privacy` are always enabled and cannot be disabled.
- All six Skills are enabled when no preference has been saved; the other four may be disabled globally.
- A settings change affects the next request in the current chat, but never mutates an in-flight request or historical message.
- `read_skill` is always present in the frozen Agent tool list and reads only the immutable enabled-Skill snapshot for that request.
- Skill resources are read-only instructions: no script execution, binary plugins, network loading, arbitrary filesystem reads, or project-level overrides.
- Skill entry/reference files must be Markdown, regular non-symbolic-link descendants of their Skill directory.
- Maximum resource size is 256 KiB per file and 1 MiB per Skill.
- Preserve the existing uncommitted Simplified Chinese localization work; do not revert or replace it.

## File Structure

Create focused EditRunKit files for the domain and request integration:

- `host/EditRunKit/Sources/EditRunKit/Agent/Skills/SkillManifest.swift`: Codable manifest schema, localized metadata and validation errors.
- `host/EditRunKit/Sources/EditRunKit/Agent/Skills/BundledSkillRegistry.swift`: safe bundle-directory loading, path/size validation, trusted core policy and fallback content.
- `host/EditRunKit/Sources/EditRunKit/Agent/Skills/SkillSettingsStore.swift`: global optional-Skill preference persistence and immutable enabled-ID snapshots.
- `host/EditRunKit/Sources/EditRunKit/Agent/Skills/AgentSkillSnapshot.swift`: request catalog text, declared-resource lookup and stable tool-result JSON.
- `host/EditRunKit/Tests/EditRunKitTests/Agent/SkillRegistryTests.swift`: manifest, traversal, symlink, size and fallback tests.
- `host/EditRunKit/Tests/EditRunKitTests/Agent/SkillSettingsStoreTests.swift`: default/core/persistence tests.
- `host/EditRunKit/Tests/EditRunKitTests/Agent/AgentSkillSnapshotTests.swift`: catalog and resource-result tests.
- `host/EditRunKit/Tests/EditRunKitTests/Fixtures/Skills/`: valid and invalid test packages.

Modify existing Agent plumbing:

- `host/EditRunKit/Sources/EditRunKit/Agent/AgentTools.swift`: `read_skill` definition, validation and `ToolCall` case.
- `host/EditRunKit/Sources/EditRunKit/Agent/AgentPrompt.swift`: stable Skill usage rule only, never a dynamic catalog.
- `host/EditRunKit/Sources/EditRunKit/Agent/AgentChatMessage.swift`: compose a request-scoped enabled-Skill catalog.
- `host/EditRunKit/Sources/EditRunKit/Agent/AgentChat.swift`: capture one snapshot per request and supply it to the runner.
- `host/EditRunKit/Sources/EditRunKit/Agent/AgentThread.swift`: persist enabled Skill IDs on open/pending requests for safe resume.
- `host/EditRunKit/Sources/EditRunKit/Agent/AgentRunner.swift`: hold the immutable request snapshot.
- `host/EditRunKit/Sources/EditRunKit/Agent/AgentRunner+Tools.swift`: execute `read_skill` without touching the project or network.
- Existing Agent test files under `host/EditRunKit/Tests/EditRunKitTests/Agent/`: prove frozen-prefix compatibility, immediate next-request behavior and codec compatibility.

Add host resources and UI:

- `host/Resources/BundledSkills/<skill-id>/manifest.json`: six manifests.
- `host/Resources/BundledSkills/<skill-id>/SKILL.md`: six complete Chinese instructions.
- `host/Resources/BundledSkills/<skill-id>/references/*.md`: small, declared references only where they add concrete value.
- `host/Sources/Agent/Skills/LiveSkillServices.swift`: load `Bundle.main`, create the live registry/settings provider and expose diagnostics.
- `host/Sources/UI/Settings/SkillsSettingsView.swift`: Skill list, core labels, switches, unavailable states and Markdown detail.
- `host/Sources/UI/Settings/SettingsStack.swift`, `SettingsRootView.swift`, `SettingsIcons.swift`: navigation and entry row.
- `host/Sources/UI/EditorRootView.swift` and `host/Sources/UI/ProjectListView.swift`: share one live Skill service with settings and Agent chat creation.
- `host/project.yml`: copy `Resources/BundledSkills` as a folder resource.
- `host/Resources/zh-Hans.lproj/Localizable.strings`: Chinese UI strings added without disturbing the existing localization work.
- `scripts/tests/test_bundled_skills.py`: source-level packaging/content guard runnable without Xcode.

---

### Task 1: Safe Skill Package Model and Registry

**Files:**
- Create: `host/EditRunKit/Sources/EditRunKit/Agent/Skills/SkillManifest.swift`
- Create: `host/EditRunKit/Sources/EditRunKit/Agent/Skills/BundledSkillRegistry.swift`
- Create: `host/EditRunKit/Tests/EditRunKitTests/Agent/SkillRegistryTests.swift`
- Create: `host/EditRunKit/Tests/EditRunKitTests/Fixtures/Skills/valid-localization/manifest.json`
- Create: `host/EditRunKit/Tests/EditRunKitTests/Fixtures/Skills/valid-localization/SKILL.md`
- Create: `host/EditRunKit/Tests/EditRunKitTests/Fixtures/Skills/valid-localization/references/chinese-writing.md`

**Interfaces:**
- Produces: `SkillManifest`, `BundledSkill`, `SkillLoadIssue`, and `BundledSkillRegistry.load(root:trustedCoreIDs:fallbacks:)`.
- Produces: `BundledSkill.resource(named:) -> Result<String, SkillReadError>`.
- Consumes later: Task 2 uses registry descriptors; Task 3 uses safe resource lookup; Task 5 loads host resources through this API.

- [ ] **Step 1: Write failing registry tests**

Add tests covering a valid package plus rejection of unknown schema, invalid semantic version, duplicate IDs, missing `zh-Hans`, absolute paths, `..`, undeclared resources, non-Markdown references, symlinks, a 256 KiB file overflow and a 1 MiB package overflow. Include this core assertion:

```swift
func testLoadsValidChineseSkillPackage() throws {
    let root = try fixtureRoot(named: "valid-localization")
    let registry = BundledSkillRegistry.load(root: root.deletingLastPathComponent(),
                                             trustedCoreIDs: [], fallbacks: [:])
    let skill = try XCTUnwrap(registry.skills.first { $0.id == "localization" })
    XCTAssertEqual(skill.name.zhHans, "本地化与中文支持")
    XCTAssertEqual(try skill.resource(named: nil).get(), "# 本地化与中文支持\n")
    XCTAssertEqual(try skill.resource(named: "references/chinese-writing.md").get(), "# 中文写作\n")
}
```

- [ ] **Step 2: Run the focused tests and verify failure**

Run:

```bash
cd host/EditRunKit
swift test --filter SkillRegistryTests
```

Expected: compilation fails because `BundledSkillRegistry` and related types do not exist.

- [ ] **Step 3: Implement the manifest and registry types**

Use these public shapes so later tasks do not invent competing APIs:

```swift
public struct SkillLocalizedText: Codable, Equatable, Sendable {
    public let en: String
    public let zhHans: String

    enum CodingKeys: String, CodingKey { case en; case zhHans = "zh-Hans" }
}

public struct SkillManifest: Codable, Equatable, Sendable {
    public let schemaVersion: Int
    public let id: String
    public let version: String
    public let name: SkillLocalizedText
    public let description: SkillLocalizedText
    public let required: Bool
    public let entrypoint: String
    public let references: [String]
}

public struct BundledSkillRegistry: Sendable {
    public static let maxFileBytes = 256 * 1024
    public static let maxSkillBytes = 1024 * 1024
    public let skills: [BundledSkill]
    public let issues: [SkillLoadIssue]
}
```

Validate versions with `^[0-9]+\.[0-9]+\.[0-9]+$`, IDs with `^[a-z0-9]+(?:-[a-z0-9]+)*$`, resolve standardized URLs, require the resolved path to remain under the package root, and inspect resource values to reject symbolic links and non-regular files. Load accepted Markdown into immutable memory so later reads never reopen an attacker-swapped path.

If a trusted core package fails, create a `BundledSkill` from the supplied fallback metadata/content and retain a `SkillLoadIssue`; never trust manifest `required` to decide core status.

- [ ] **Step 4: Run registry tests**

Run `cd host/EditRunKit && swift test --filter SkillRegistryTests`.

Expected: all registry tests pass.

- [ ] **Step 5: Commit the registry slice**

```bash
git add host/EditRunKit/Sources/EditRunKit/Agent/Skills host/EditRunKit/Tests/EditRunKitTests/Agent/SkillRegistryTests.swift host/EditRunKit/Tests/EditRunKitTests/Fixtures/Skills
git commit -m "feat: validate bundled skill packages"
```

---

### Task 2: Global Settings and Immutable Request Snapshot

**Files:**
- Create: `host/EditRunKit/Sources/EditRunKit/Agent/Skills/SkillSettingsStore.swift`
- Create: `host/EditRunKit/Sources/EditRunKit/Agent/Skills/AgentSkillSnapshot.swift`
- Create: `host/EditRunKit/Tests/EditRunKitTests/Agent/SkillSettingsStoreTests.swift`
- Create: `host/EditRunKit/Tests/EditRunKitTests/Agent/AgentSkillSnapshotTests.swift`

**Interfaces:**
- Consumes: `BundledSkillRegistry.skills` and the trusted core flags from Task 1.
- Produces: `SkillSettingsStore.isEnabled(_:)`, `setEnabled(_:for:)`, and `snapshot(registry:)`.
- Produces: `AgentSkillSnapshot.enabledIDs`, `catalogText`, and `read(skillID:resource:)`.
- Consumed later by Agent chat wiring and settings UI.

- [ ] **Step 1: Write failing preference and snapshot tests**

Cover these exact behaviors:

```swift
func testAllSkillsDefaultEnabledAndCoreCannotBeDisabled() {
    let defaults = isolatedDefaults()
    let store = SkillSettingsStore(defaults: defaults, coreIDs: ["build-fix-verify", "security-privacy"])
    XCTAssertTrue(store.isEnabled("localization"))
    store.setEnabled(false, for: "build-fix-verify")
    XCTAssertTrue(store.isEnabled("build-fix-verify"))
}

func testCatalogContainsChineseSummaryButNotBody() {
    let snapshot = fixtureSnapshot(enabledIDs: ["localization"])
    XCTAssertTrue(snapshot.catalogText.contains("本地化与中文支持"))
    XCTAssertTrue(snapshot.catalogText.contains("帮助项目建立可维护的本地化结构"))
    XCTAssertFalse(snapshot.catalogText.contains("完整正文中的唯一句子"))
}
```

Also test persistence across two store instances, stable core-first registry ordering, disabled lookup returning `skill_disabled`, undeclared reference returning `resource_not_declared`, and JSON output containing `skillId`, `version`, `resource`, `content`, and `language: "zh-Hans"`.

- [ ] **Step 2: Run focused tests and verify failure**

Run `cd host/EditRunKit && swift test --filter 'SkillSettingsStoreTests|AgentSkillSnapshotTests'`.

Expected: compilation fails because the settings and snapshot types do not exist.

- [ ] **Step 3: Implement settings persistence**

Use one global defaults key and store only explicit optional overrides:

```swift
public final class SkillSettingsStore {
    public static let defaultsKey = "agent.bundledSkills.enabledOverrides.v1"
    public func isEnabled(_ id: String) -> Bool
    public func setEnabled(_ enabled: Bool, for id: String)
    public func snapshot(registry: BundledSkillRegistry) -> AgentSkillSnapshot
}
```

Core IDs always return `true`. Missing optional values also return `true`. Ignore writes for unknown/core IDs and serialize `[String: Bool]` through `UserDefaults`.

- [ ] **Step 4: Implement immutable request snapshots**

`AgentSkillSnapshot` owns the accepted `BundledSkill` values and enabled-ID set captured at request start. Format `catalogText` with a stable header, core marker, Chinese description and four fixed rules. `read` must return a stable `SkillReadResult`/`SkillReadError` without consulting mutable settings.

- [ ] **Step 5: Run focused and full package tests**

Run:

```bash
cd host/EditRunKit
swift test --filter 'SkillSettingsStoreTests|AgentSkillSnapshotTests'
swift test
```

Expected: all tests pass.

- [ ] **Step 6: Commit settings and snapshots**

```bash
git add host/EditRunKit/Sources/EditRunKit/Agent/Skills host/EditRunKit/Tests/EditRunKitTests/Agent/SkillSettingsStoreTests.swift host/EditRunKit/Tests/EditRunKitTests/Agent/AgentSkillSnapshotTests.swift
git commit -m "feat: persist bundled skill settings"
```

---

### Task 3: Register and Execute `read_skill`

**Files:**
- Modify: `host/EditRunKit/Sources/EditRunKit/Agent/AgentTools.swift`
- Modify: `host/EditRunKit/Sources/EditRunKit/Agent/AgentPrompt.swift`
- Modify: `host/EditRunKit/Sources/EditRunKit/Agent/AgentRunner.swift`
- Modify: `host/EditRunKit/Sources/EditRunKit/Agent/AgentRunner+Tools.swift`
- Modify: `host/EditRunKit/Tests/EditRunKitTests/Agent/AgentPromptTests.swift`
- Modify: `host/EditRunKit/Tests/EditRunKitTests/Agent/AgentRunnerRunTests.swift`
- Modify: `host/EditRunKit/Tests/EditRunKitTests/Fixtures/tool-specs-golden.txt`

**Interfaces:**
- Consumes: `AgentSkillSnapshot.read(skillID:resource:)` from Task 2.
- Produces: `ToolCall.readSkill(skillID:resource:)` and one always-present `read_skill` `ToolSpec`.
- Preserves: `AgentPrefix` remains frozen and tool ordering remains deterministic.

- [ ] **Step 1: Add failing validator and tool-spec tests**

Assert that the tool has required `skill_id`, optional `resource`, no additional properties, and validates to:

```swift
.readSkill(skillID: "localization", resource: "references/chinese-writing.md")
```

Assert missing `skill_id`, empty ID, unexpected keys and non-string `resource` fail. Update the golden tool list only after confirming the new diff is exactly one tool.

- [ ] **Step 2: Add failing runner tests**

Script a backend call to `read_skill` and assert the returned tool result includes the Chinese Markdown for an enabled Skill. Add disabled and undeclared-reference cases and assert `isError == true` with `skill_disabled` or `resource_not_declared` in the result.

- [ ] **Step 3: Run tests and verify failure**

Run:

```bash
cd host/EditRunKit
swift test --filter AgentPromptTests
swift test --filter AgentRunnerRunTests
```

Expected: the tool is unknown or the runner cannot accept a Skill snapshot.

- [ ] **Step 4: Add the stable tool definition and prompt rule**

Add to `ToolCall`:

```swift
case readSkill(skillID: String, resource: String?)
```

Add an `AgentTools` definition named `read_skill` with this description:

```text
Read the full instructions or one declared reference from an enabled bundled Skill. Omit resource to read SKILL.md. The call never executes scripts or grants permissions.
```

Keep it present for every request regardless of settings. Add a stable system-prompt rule that tells the model to consult the request's “当前可用 Skills” section and call `read_skill` only for listed Skills. Do not place any dynamic names or summaries in `AgentPrompt.system`.

- [ ] **Step 5: Execute reads in the runner**

Add `skills: AgentSkillSnapshot = .empty` to the runner initializer. Handle `.readSkill` in `AgentRunner+Tools` before delegating to `ProjectToolExecutor`, append normal tool call/error log entries, and return the snapshot's stable JSON text. Do not add a project effect or network/file access.

- [ ] **Step 6: Run tests and accept the golden update**

Run `cd host/EditRunKit && swift test --filter 'AgentPromptTests|AgentRunnerRunTests'` followed by `swift test`.

Expected: all tests pass and the golden fixture contains `read_skill` once.

- [ ] **Step 7: Commit Agent tool support**

```bash
git add host/EditRunKit/Sources/EditRunKit/Agent host/EditRunKit/Tests/EditRunKitTests/Agent host/EditRunKit/Tests/EditRunKitTests/Fixtures/tool-specs-golden.txt
git commit -m "feat: add read skill agent tool"
```

---

### Task 4: Apply Skill Changes on the Next Request Without Changing Frozen Prefixes

**Files:**
- Modify: `host/EditRunKit/Sources/EditRunKit/Agent/AgentChatMessage.swift`
- Modify: `host/EditRunKit/Sources/EditRunKit/Agent/AgentChat.swift`
- Modify: `host/EditRunKit/Sources/EditRunKit/Agent/AgentThread.swift`
- Modify: `host/EditRunKit/Sources/EditRunKit/Agent/AgentInterrupted.swift`
- Modify: `host/EditRunKit/Tests/EditRunKitTests/Agent/AgentChatTests.swift`
- Modify: `host/EditRunKit/Tests/EditRunKitTests/Agent/AgentChatInterruptedTests.swift`
- Modify: `host/EditRunKit/Tests/EditRunKitTests/Agent/AgentThreadCodecTests.swift`

**Interfaces:**
- Consumes: `@Sendable () -> AgentSkillSnapshot` supplied to `AgentChat`.
- Produces: one snapshot captured in `send`, catalog persisted in the composed request message, enabled IDs persisted in `AgentOpenRequest`, and the same snapshot passed to `AgentRunner`.
- Preserves: `AgentThread.prefix` remains unchanged for the life of the chat.

- [ ] **Step 1: Write the immediate-next-request test**

Create a mutable test provider, send request one with `localization` enabled, disable it, then send request two. Assert:

- Request one's user message contains the localization catalog entry.
- Request two's new user message does not contain it.
- `thread.prefix` is equal before and after the setting change.
- `read_skill(localization)` succeeds in request one and returns `skill_disabled` in request two.

- [ ] **Step 2: Write resume and codec tests**

Persist `enabledSkillIDs: ["build-fix-verify", "localization"]` in an interrupted `AgentOpenRequest`, change the live provider, resume, and assert the runner still receives the original IDs. Decode an older fixture without the field and assert it defaults to the current safe snapshot rather than crashing.

- [ ] **Step 3: Run tests and verify failure**

Run:

```bash
cd host/EditRunKit
swift test --filter AgentChatTests
swift test --filter AgentChatInterruptedTests
swift test --filter AgentThreadCodecTests
```

Expected: tests fail because chat requests do not yet capture or persist Skill snapshots.

- [ ] **Step 4: Add request catalog composition**

Extend `AgentChatMessage.compose` with `skillsCatalog: String?`. Append it under a delimited section such as:

```text
当前可用 Skills（本次请求快照）：
...
```

Place it after project notes/build-setting change metadata and before the raw user task only if that preserves the existing compose tests' user-task expectations; otherwise append it after the existing generated context. Never include full Skill bodies.

- [ ] **Step 5: Capture, persist and restore snapshots**

Extend `AgentChat.init` with:

```swift
skills: @escaping @Sendable () -> AgentSkillSnapshot = { .empty }
```

At the start of `send`, call it once. Use that exact snapshot for message composition and runner creation. Add `enabledSkillIDs: [String]?` to `AgentOpenRequest`; on resume rebuild a snapshot by filtering the current registry to those IDs. For older records with no IDs, take one current snapshot. Retry of a completed failed request is a new request and therefore takes the latest settings, matching “next request” semantics.

- [ ] **Step 6: Run chat tests and the full package suite**

Run the three focused test groups, then `cd host/EditRunKit && swift test`.

Expected: all tests pass; no signed-prefix or legacy-thread regression.

- [ ] **Step 7: Commit request-scoped integration**

```bash
git add host/EditRunKit/Sources/EditRunKit/Agent host/EditRunKit/Tests/EditRunKitTests/Agent
git commit -m "feat: snapshot skills for each agent request"
```

---

### Task 5: Bundle the Six Chinese Skills and Wire Live Services

**Files:**
- Create: `host/Resources/BundledSkills/build-fix-verify/manifest.json`
- Create: `host/Resources/BundledSkills/build-fix-verify/SKILL.md`
- Create: `host/Resources/BundledSkills/security-privacy/manifest.json`
- Create: `host/Resources/BundledSkills/security-privacy/SKILL.md`
- Create: `host/Resources/BundledSkills/swiftui-ui-review/manifest.json`
- Create: `host/Resources/BundledSkills/swiftui-ui-review/SKILL.md`
- Create: `host/Resources/BundledSkills/localization/manifest.json`
- Create: `host/Resources/BundledSkills/localization/SKILL.md`
- Create: `host/Resources/BundledSkills/device-verification/manifest.json`
- Create: `host/Resources/BundledSkills/device-verification/SKILL.md`
- Create: `host/Resources/BundledSkills/release-readiness/manifest.json`
- Create: `host/Resources/BundledSkills/release-readiness/SKILL.md`
- Create: `host/Resources/BundledSkills/localization/references/chinese-writing.md`
- Create: `host/Sources/Agent/Skills/LiveSkillServices.swift`
- Create: `scripts/tests/test_bundled_skills.py`
- Modify: `host/project.yml`
- Modify: `host/Sources/Agent/AgentKit.swift`
- Modify: `host/Sources/UI/EditorRootView.swift`
- Modify: `host/Sources/UI/ProjectListView.swift`

**Interfaces:**
- Consumes: registry/settings/snapshot APIs and AgentChat injection from Tasks 1–4.
- Produces: one shared `LiveSkillServices` instance for settings UI and all new/current chat requests.
- Produces: trusted in-code fallback Markdown for the two core Skills.

- [ ] **Step 1: Write a failing packaging guard**

The Python test must verify exactly six directories, required files, parseable JSON, unique IDs, exact version `1.0.0`, English and `zh-Hans` metadata, the two expected core IDs, references that exist and remain inside their package, no symlinks, allowed `.json`/`.md` extensions, file/package byte limits, and `project.yml` inclusion of `Resources/BundledSkills` as a folder resource.

- [ ] **Step 2: Run the guard and verify failure**

Run `python3 -m unittest scripts.tests.test_bundled_skills -v`.

Expected: failure because the six resources and project entry do not exist.

- [ ] **Step 3: Author six manifests and Chinese `SKILL.md` files**

Use the exact IDs, names and summaries from the spec. Each instruction file must contain these sections in Chinese: “能力说明”, “适用场景”, “执行流程”, “必须遵守”, “验证与汇报”, and “能力边界”. Keep the documents operational and specific to Appwright; explicitly say the Skill cannot grant permissions or execute scripts.

Only add declared references that provide distinct reusable material. For the first release, the localization Chinese-writing reference is sufficient; keep other `references` arrays empty rather than creating filler documents.

- [ ] **Step 4: Add folder resource packaging**

Add to `host/project.yml` beside `Resources/DesignGuide`:

```yaml
      - path: Resources/BundledSkills
        type: folder
        buildPhase: resources
```

- [ ] **Step 5: Implement live services and trusted fallbacks**

Create a main-actor service that owns the registry and settings store:

```swift
@MainActor
final class LiveSkillServices {
    let registry: BundledSkillRegistry
    let settings: SkillSettingsStore
    func snapshot(enabledIDs: [String]? = nil) -> AgentSkillSnapshot
}
```

Load `Bundle.main.resourceURL/BundledSkills`. Define the trusted core ID set in Swift and embed concise fallback Chinese Markdown for both core Skills. Feed `services.snapshot` through `AgentKit`/chat registry construction so every request reads the shared global preferences.

- [ ] **Step 6: Run resource and package tests**

Run:

```bash
python3 -m unittest scripts.tests.test_bundled_skills -v
cd host/EditRunKit && swift test
```

Expected: all tests pass.

- [ ] **Step 7: Generate the Xcode project and verify resources are included**

Run:

```bash
cd host
xcodegen generate
grep -n "BundledSkills" OnDeviceSwift.xcodeproj/project.pbxproj
```

Expected: generation succeeds and the folder resource appears in the Resources build phase.

- [ ] **Step 8: Commit bundled resources and live wiring**

```bash
git add host/Resources/BundledSkills host/Sources/Agent/Skills host/Sources/Agent/AgentKit.swift host/Sources/UI/EditorRootView.swift host/Sources/UI/ProjectListView.swift host/project.yml scripts/tests/test_bundled_skills.py
git commit -m "feat: bundle six Chinese agent skills"
```

---

### Task 6: Add the Global Skills Settings UI

**Files:**
- Create: `host/Sources/UI/Settings/SkillsSettingsView.swift`
- Modify: `host/Sources/UI/Settings/SettingsStack.swift`
- Modify: `host/Sources/UI/Settings/SettingsRootView.swift`
- Modify: `host/Sources/UI/Settings/SettingsIcons.swift`
- Modify: `host/Resources/zh-Hans.lproj/Localizable.strings`
- Modify: `scripts/tests/test_host_localization.py`

**Interfaces:**
- Consumes: shared `LiveSkillServices.registry`, `.settings`, and registry issues.
- Produces: `SettingsDestination.skills`, a root Settings row and an accessible list/detail UI.
- Preserves: all strings participate in the existing Simplified Chinese localization checks.

- [ ] **Step 1: Extend localization tests first**

Add required keys for “Skills”, the explanatory footer, “Built-in”, “Core Skill, Always On”, “Unavailable”, “Enabled”, and “Disabled”. Add a source assertion that `SettingsDestination.skills` is reachable from `SettingsRootView` and that the detail view uses Markdown parsing rather than monospaced plain text.

- [ ] **Step 2: Run localization tests and verify failure**

Run `python3 -m unittest scripts.tests.test_host_localization -v`.

Expected: failure because the new settings UI and strings are absent.

- [ ] **Step 3: Add navigation and the root row**

Add `.skills` to `SettingsDestination`, add `SettingsIcon.skills` using `wand.and.stars`, and add a “Skills” row in the existing tools section. Pass the same `LiveSkillServices` instance into `SettingsStack` and its destination; do not create a second store.

- [ ] **Step 4: Implement the list and switches**

Use a `List`/`Form` ordered by `registry.skills`. Each row shows Chinese display name, ID, Chinese summary, version and “内置”. Core rows show a noninteractive “核心技能，始终启用” label. Optional rows use a `Toggle` bound to `SkillSettingsStore`; save immediately and post an accessibility announcement containing the Skill name and new state.

Unavailable optional resources remain visible using registry issue metadata and show “资源不可用”; do not show raw bundle paths or decoder traces.

- [ ] **Step 5: Implement safe Markdown detail rendering**

Open a detail screen from each valid row. Parse with:

```swift
let attributed = try? AttributedString(markdown: markdown,
    options: .init(interpretedSyntax: .full))
Text(attributed ?? AttributedString(markdown))
```

Render locally loaded text only. Do not add WebView, remote-image loading or HTML execution. Set navigation title to the Chinese Skill name and enable text selection.

- [ ] **Step 6: Run localization and Swift package tests**

Run:

```bash
python3 -m unittest scripts.tests.test_host_localization -v
python3 -m unittest scripts.tests.test_bundled_skills -v
cd host/EditRunKit && swift test
```

Expected: all tests pass.

- [ ] **Step 7: Commit the settings UI**

```bash
git add host/Sources/UI/Settings host/Resources/zh-Hans.lproj/Localizable.strings scripts/tests/test_host_localization.py
git commit -m "feat: add bundled skills settings"
```

---

### Task 7: End-to-End Regression and Acceptance Verification

**Files:**
- Modify if a regression is found: only the files introduced or touched in Tasks 1–6.
- Update: `docs/superpowers/specs/2026-12-14-bundled-skills-design.md` only if verified behavior required a documented correction.

**Interfaces:**
- Consumes all earlier deliverables.
- Produces build/test evidence covering package validation, Agent behavior, settings persistence, localization and app compilation.

- [ ] **Step 1: Run all lightweight guards**

```bash
python3 -m unittest discover -s scripts/tests -p 'test_*.py' -v
cd host/EditRunKit && swift test
```

Expected: every Python and Swift test passes.

- [ ] **Step 2: Lint localized strings and regenerate the project**

```bash
plutil -lint host/Resources/zh-Hans.lproj/Localizable.strings
plutil -lint host/Resources/zh-Hans.lproj/InfoPlist.strings
cd host && xcodegen generate
```

Expected: both plist-format string files report `OK`; XcodeGen succeeds.

- [ ] **Step 3: Build the iOS app for the simulator**

Run from repository root:

```bash
scripts/sim-package-build.sh
```

Expected: `xcodebuild` completes successfully with the bundled Skill resources copied into the app.

- [ ] **Step 4: Perform manual settings acceptance**

Launch the generated app and verify:

1. Settings shows the Skills row and all six Chinese names.
2. Both core Skills show “始终启用” and have no usable switch.
3. All four optional Skills start enabled in fresh defaults.
4. Disable `localization`, leave and reopen Settings, and confirm the state persists.
5. Open each Skill detail and verify Chinese headings, lists and code formatting render without clipping at an accessibility text size.
6. With VoiceOver, confirm each row reads name, enabled/core state and availability.

- [ ] **Step 5: Perform Agent acceptance**

In one existing chat:

1. Enable `localization` and send a localization request; confirm the request record contains its Chinese summary but not the full `SKILL.md`.
2. Confirm the Agent can call `read_skill` and receives the Chinese body.
3. Disable `localization` and send another request in the same chat; confirm it disappears from that request's catalog and direct reads return `skill_disabled`.
4. Confirm `build-fix-verify` remains listed and readable.
5. Confirm the chat's frozen `AgentPrefix` did not change.

- [ ] **Step 6: Review the final diff for scope and secrets**

Run:

```bash
git diff --check
git status --short
git diff --stat HEAD~6..HEAD
rg -n '(api[_-]?key|secret|token)\s*[:=]\s*["'"'][^"'"']+["'"']' host/Resources/BundledSkills host/Sources/Agent/Skills
```

Expected: no whitespace errors, no unrelated file changes staged by this feature, and no embedded credentials. Existing user localization edits may remain visible but must not be reverted.

- [ ] **Step 7: Commit any verification-only corrections**

If Steps 1–6 required corrections, stage only those files and commit:

```bash
git add -p
git commit -m "fix: complete bundled skills verification"
```

If no corrections were needed, do not create an empty commit.
