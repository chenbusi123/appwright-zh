# Appwright 内置 Skills 设计

## 背景与目标

Appwright 当前通过固定系统提示词和内置工具指导 Agent，但没有可发现、可配置、可按需读取的 Skill 机制。第一阶段要随应用内置六个以说明和参考知识为主的 Skill，让用户能在全局设置中理解并控制它们，同时避免把所有 Skill 全文塞入每次请求。

本阶段目标：

- 随应用打包六个内置 Skill，并提供完整的简体中文名称、能力摘要和说明。
- 所有 Skill 首次启动默认启用，其中两个核心 Skill 始终启用。
- 在全局设置中查看 Skill 说明并切换可选 Skill。
- Prompt 只包含启用 Skill 的名称、中文摘要和使用规则。
- Agent 需要时通过 `read_skill` 读取 Skill 正文或清单声明的参考资料。
- 设置变更从当前对话的下一次请求开始生效。
- 为未来 GitHub 安装、版本更新和完整性校验保留数据结构扩展点。

本阶段不支持第三方 Skill 安装、脚本执行、二进制插件、自动更新或项目级覆盖。

## 已确认的产品决策

- Skill 由用户在设置中管理，不做自动匹配或自动注入全文。
- Skill 设置为全局设置，适用于所有项目。
- Skill 资源包采用 `manifest.json + SKILL.md + references/`。
- 每个 Skill 必须有简体中文能力摘要和完整中文说明。
- Prompt 只列名称和中文能力摘要；Agent 按需调用 `read_skill`。
- 六个内置 Skill 首次启动全部启用。
- `build-fix-verify` 与 `security-privacy` 是核心 Skill，用户不能关闭。
- 可选 Skill 的开关保存后，从当前对话的下一次请求生效。

## 总体架构

### BundledSkills 资源目录

每个 Skill 使用独立目录：

```text
host/Resources/BundledSkills/
├── build-fix-verify/
│   ├── manifest.json
│   ├── SKILL.md
│   └── references/
├── security-privacy/
├── swiftui-ui-review/
├── localization/
├── device-verification/
└── release-readiness/
```

第一版资源只允许 Markdown 和 JSON。不得包含或执行脚本、二进制文件或本机插件。

### SkillRegistry

`SkillRegistry` 负责从应用 Bundle 加载内置 Skill，并提供经过校验的只读目录。它验证：

- ID、版本、名称和摘要字段。
- 英文与 `zh-Hans` 文本均存在。
- 入口固定为 `SKILL.md`。
- reference 已在清单中显式声明。
- 路径为规范化相对路径，不能包含绝对路径或 `..`。
- 文件不是符号链接，大小未超过限制。
- ID 不重复，且与应用内可信策略一致。

资源清单中的 `required` 仅用于展示和诊断；核心属性由应用内可信 ID 集合决定，防止资源修改后改变安全策略。

### SkillSettingsStore

`SkillSettingsStore` 使用应用现有的全局持久化方式保存可选 Skill 的启用状态。未保存过状态时六个 Skill 均视为启用；核心 Skill 始终返回启用，写入关闭状态也不产生效果。

设置页和 Agent 请求共用同一存储。每次新请求生成 Prompt 与工具上下文时读取最新快照，因此现有对话不需要重建，下一次请求即可生效。已经发送的消息和正在运行的请求不被回写或中断。

### Agent 集成

Appwright 现有对话会冻结 system prompt 和工具定义，以保证已签名思考块可以安全重放。因此，system prompt 只增加稳定的 Skill 使用规则和始终存在的 `read_skill` 工具说明；每次请求则增加“当前可用 Skills”上下文目录，只包含：

- Skill ID。
- 简体中文名称。
- 简体中文能力摘要。
- 核心 Skill 标记。
- 何时以及如何调用 `read_skill` 的规则。

目录随该请求的用户消息一起持久化，既不会改变历史消息，也不会改变对话冻结的 system prompt。Prompt 上下文不包含 `SKILL.md` 全文。Agent 判断任务相关时调用 `read_skill`；工具结果进入当前请求上下文。一次调用读取一个资源，同一请求内可缓存相同的不可变内容。生成下一次请求上下文时以新设置快照为准，禁用项不再出现在目录中，也不能继续读取。

## 设置界面

全局设置新增“Skills / 技能”页面。页面顶部说明：

> Skill 是提供给开发 Agent 的专业工作规范和参考知识。启用后，Agent 会在相关任务中按需读取，不会自动执行脚本或安装软件。

每一项显示：

- 简体中文名称与英文 ID。
- 简体中文能力摘要。
- 版本号与“内置”标记。
- 启用状态。
- 打开完整 Markdown 说明的入口。

核心 Skill 显示“核心技能，始终启用”，不提供可操作开关。其余四项使用即时保存的开关，不增加“应用”按钮。资源无效的可选 Skill 显示可理解的中文错误状态；不向普通用户暴露底层 Bundle 路径或解析堆栈。

第一版不显示无效的“安装 Skill”按钮，也不提供项目级设置。

## 六个内置 Skill

| 中文名称 | ID | 默认状态 | 可关闭 | 中文能力摘要 |
|---|---|---:|---:|---|
| 构建、修复与验证 | `build-fix-verify` | 启用 | 否 | 规范项目检查、构建、错误定位、最小范围修复和回归验证流程。 |
| 安全与隐私检查 | `security-privacy` | 启用 | 否 | 检查凭据、权限、网络请求、用户数据和危险操作。 |
| SwiftUI 界面审查 | `swiftui-ui-review` | 启用 | 是 | 从 SwiftUI 结构、平台习惯、适配性、无障碍和视觉一致性方面审查界面。 |
| 本地化与中文支持 | `localization` | 启用 | 是 | 建立可维护的本地化结构，补充简体中文并检查格式和布局适配。 |
| 真机与模拟器验证 | `device-verification` | 启用 | 是 | 选择合适的模拟器和真机验证方式，并如实记录环境、步骤和结果。 |
| 发布就绪检查 | `release-readiness` | 启用 | 是 | 发布前检查版本、签名、权限、隐私、资源、测试状态和产物。 |

### 构建、修复与验证

- 修改前了解项目结构和现有约束。
- 根据真实构建日志定位根因，保持修改范围最小。
- 完成前运行相关构建或测试。
- 明确区分已经验证和尚未验证的结果。

### 安全与隐私检查

- 不在代码、Prompt 或日志中写入密钥、令牌和账号信息。
- 权限遵循最小化原则，用户数据使用安全存储和传输方式。
- 删除、覆盖和发布前确认目标范围。
- 发现高风险问题时停止执行并说明原因。

### SwiftUI 界面审查

- 优先使用原生 SwiftUI 组件和平台语义。
- 检查深色模式、动态字体、不同尺寸和方向。
- 检查触控区域、VoiceOver 标签和颜色对比度。
- UI 改动尽可能通过运行结果或截图验证。

### 本地化与中文支持

- 用户可见文本使用可维护的本地化资源，简体中文使用 `zh-Hans`。
- 保留参数和插值语义，正确处理复数、日期、数字和单位。
- 中文表达自然简洁，不逐词直译。
- 检查文本长度变化引起的截断与布局问题。
- 新增文案同步基础语言和简体中文，并说明未覆盖项。

### 真机与模拟器验证

- 区分编译、模拟器和真机验证结果。
- 相机、通知、权限和性能等能力优先真机验证。
- 记录设备、系统版本、复现步骤、预期结果和实际结果。
- 条件不具备时明确标记“未验证”。

### 发布就绪检查

- 检查版本号、构建号、Bundle ID、签名和配置差异。
- 检查图标、启动界面、本地化资源和权限说明。
- 检查隐私清单、第三方依赖和发布产物。
- 签名或真机验证未完成时不得声称“可发布”。

## Manifest 格式

```json
{
  "schemaVersion": 1,
  "id": "localization",
  "version": "1.0.0",
  "name": {
    "en": "Localization",
    "zh-Hans": "本地化与中文支持"
  },
  "description": {
    "en": "Guides localization structure and language support.",
    "zh-Hans": "帮助项目建立可维护的本地化结构，补充简体中文并检查布局适配问题。"
  },
  "required": false,
  "entrypoint": "SKILL.md",
  "references": [
    "references/apple-localization.md",
    "references/chinese-writing.md"
  ]
}
```

约束：

- `schemaVersion` 第一版固定为 `1`。
- `id` 只允许小写 ASCII 字母、数字和连字符。
- `version` 使用三段式语义化版本。
- `name` 与 `description` 必须同时提供 `en` 和 `zh-Hans`。
- `entrypoint` 固定为 `SKILL.md`。
- `references` 只能声明本 Skill 目录下的 Markdown 文件。
- 单文件上限 256 KiB，单个 Skill 总上限 1 MiB。
- 解析严格拒绝未知 schema 版本、重复 ID、非法路径和符号链接。
- 数据模型预留来源、内容摘要和兼容版本字段，但第一版不要求第三方来源值。

## `read_skill` 工具

工具接口：

```swift
read_skill(skill_id: String, resource: String? = nil) -> SkillContent
```

默认读取 `SKILL.md`。返回结构的 JSON 语义为：

```json
{
  "skillId": "localization",
  "version": "1.0.0",
  "resource": "SKILL.md",
  "content": "...",
  "language": "zh-Hans"
}
```

`read_skill` 的工具定义始终存在，以保持现有对话冻结的工具列表稳定。工具只能读取本次请求快照中启用的 Skill。`resource` 只能是入口或清单显式声明的 reference。稳定错误码包括：

- `skill_not_found`
- `skill_disabled`
- `resource_not_declared`
- `invalid_resource_path`
- `resource_too_large`
- `invalid_manifest`

核心资源损坏时，注册表使用编译进应用的可信最小后备说明，并记录诊断；可选资源损坏时不注册给 Agent，并在设置页显示不可用状态。

## Prompt 格式

System prompt 固定说明何时使用 `read_skill`，每次请求的受控上下文目录示例：

```text
当前可用 Skills：

- build-fix-verify（核心，始终启用）
  中文能力：规范项目构建、错误修复和完成前验证。
- localization
  中文能力：建立本地化结构、补充简体中文并检查布局适配。

使用规则：
1. 任务与某个 Skill 相关时，先调用 read_skill 读取完整说明。
2. 必要时再读取该 Skill 声明的 reference。
3. Skill 不提供额外权限，也不能执行脚本。
4. 不要读取未启用或未列出的 Skill。
```

目录顺序稳定：核心 Skill 在前，之后按内置清单顺序排列，以便测试和 Prompt 缓存稳定。

## 错误处理与安全边界

- 注册表加载单个可选 Skill 失败不影响其他 Skill 或应用启动。
- 核心 Skill 加载失败时使用可信后备内容，不能静默移除安全规则。
- `read_skill` 不接受 URL，不访问网络，不读取任意文件系统路径。
- Skill 内容不改变 Appwright 的文件、网络、构建和用户确认权限。
- Markdown 仅作为文本和受控展示内容处理，不加载远程图片或执行 HTML/脚本。
- 诊断记录错误码和 Skill ID，不记录可能包含敏感内容的完整正文。

## 测试与验收

### 单元测试

- 正确解析六个合法 manifest。
- 拒绝重复 ID、非法版本、未知 schema 和缺少中文说明。
- 拒绝绝对路径、`..`、符号链接、非 Markdown 与未登记资源。
- 验证单文件 256 KiB 和单 Skill 1 MiB 上限。
- 首次启动六个 Skill 全部启用，两个核心 Skill 无法关闭。
- 可选 Skill 状态持久化，设置变化在下一次请求生效。
- 禁用 Skill 不能通过 `read_skill` 读取。
- Prompt 只包含摘要，不包含 Skill 正文，且顺序稳定。
- 核心资源损坏时使用可信后备内容。

### 集成测试

- 本地化任务能够发现并读取 `localization`，再读取已声明 reference。
- 关闭可选 Skill 后，当前对话下一次请求不再列出或允许读取它。
- 可选资源损坏时设置页显示中文不可用状态。
- 现有 Agent 工具、聊天历史和项目行为不受影响。

### 界面验收

- 设置页展示六个 Skill 的中文能力说明。
- 核心 Skill 显示为始终启用且不能关闭。
- 其他 Skill 可即时切换，重启应用后状态保持。
- Markdown 说明正确显示中文、标题、列表和代码块。
- VoiceOver 能读出 Skill 名称、状态和核心属性。

### 完成标准

- 六个 Skill 资源随应用打包。
- 注册表、清单验证和可信核心后备内容可用。
- 全局 Skills 设置页可用。
- `read_skill` 已注册为 Agent 工具。
- Prompt 列出当前启用 Skill 的中文摘要。
- 自动化测试和应用构建通过。
- 中文设置界面和六份 Skill 说明经过实际检查。

## 后续阶段

GitHub Skill 安装作为独立阶段设计，至少需要仓库或 Release 下载、锁定版本、内容哈希或签名校验、权限声明、安装前预览、兼容性检查、升级与卸载。本阶段只预留模型字段，不实现或展示这些操作。
