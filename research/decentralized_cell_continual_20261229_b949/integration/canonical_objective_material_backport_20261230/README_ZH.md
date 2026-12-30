# Canonical Objective 原始材料接通：分阶段回补

基底：`0d20b798efef7537781ee0dc15c8a0557014375a`。复用源：`f564ad396e3142fa306b6a40305c6c24b33f539d`。本变更采用两个可独立审阅的提交：真实材料入口与回归；随后补完整 live Prompt owner 与默认 provider 兼容回归。

## 已实现的入口

真实 `ObjectiveStart` 完成签名校验、compile/publish、journal 回读和当前 AuthBus 校验后，构造不可由外部调用者自行构造的借用材料，保留同一个 live Prompt owner。State 在进入 provider 前核对材料与完整 RunStart；provider 返回后，逐值核对原 envelope、profile、context，随后走原有 invocation、七 owner、独立签名评估与最终 admission。

`build_published` 默认调用原 `build`。旧 provider 仍可实现原方法，但在真实发表路径返回的三项 objective 输入也必须完全一致。material 不从摘要重建源文本，不开放 caller 自选信任、scope 或 evaluator 的入口。冷恢复仍等待原有已认证 ObjectiveStart 重试。

首次提交 `4ad9dd0910ceefb9dff71233ea582f3a54f8c428` 修改七个生产文件；另有三个现有文件的 cfg(test) 夹具接线和一个新回归文件。独立提交复用既有原始 owner、日志、签名及注册逻辑；没有引入 Cell V3 或 CommittedRun。

## 回归和执行状态

第二阶段补入 robust 的真实 Prompt 注册/准入/撤回夹具和旧 build 默认委派回归。共有八个新增测试函数；这是源码覆盖项数量，不是运行通过数。

首批回归覆盖真实控制 socket、真实持久发表回读、精确幂等重试、错误签名、错误代际、撤回信任、半配置、Production 缺 owner，以及 provider 返回被替换的 envelope/profile/context。夹具明确返回 remaining owners not ready，并断言没有创建运行，不冒充已完成的 provider。

本地仅完成源差异和 whitespace 检查。当前执行器没有 `just`、`rustfmt`、`cargo`；依 root 的统一 Mac 验证队列约定，本分支没有另开 Rust 执行。这里没有编译通过、Rust 测试通过或模型质量通过的主张。应在合并到固定源后按仓库约定运行 `just fmt` 和 `just test -p codex-hepta-agentd`。

## 保留的边界

- provider 回调仍沿用原同步边界；本提交没有移植 robust 的 owned material 和统一执行预算。
- 原目标提交只有预先提供、按实际选中 candidate/context 重新验签的评估材料；动态 selected-evaluation port 和真实 committed-cell owner 另行集成。
- 当前 RunStart 后续路径没有完整 robust 的 durable-objective deadline/最终写锁时钟约束；material 相等不能代替这些时效检查。
- native campaign 仍是 feature width ≤ 64、action 数 ≤ 16；通用 CellHead 输入上限 4096、输出上限 16。四 seed Python quadratic 的 560 维/256 输出不能因此装入 native campaign。
- 原四 seed 云任务沿用唯一 request `b949-quadratic-frozen-four-seed-20261230-v1`。输入恢复和此接口回补均不替代其未知远端结果。

可核对来源：[原始生产入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0d20b798efef7537781ee0dc15c8a0557014375a/codex-rs/hepta-agentd/src/objective_runtime.rs)、[复用材料校验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd/src/objective_canonical_input.rs)、[复用 Prompt 当前性读取](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd/src/prompt_runtime_registry.rs)。
