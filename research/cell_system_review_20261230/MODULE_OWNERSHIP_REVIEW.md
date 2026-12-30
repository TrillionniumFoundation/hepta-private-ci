# hepta-compiled-use 模块归属独立审查

日期：2026-12-30。基线：`adb081b28a1daa46552f022510e37db7a520270b`。本项只审查 `codex-rs/hepta-compiled-use` 是否具有足够明确、唯一的现有 canonical module 归属依据；不以 registry 通过代替架构决定。

## 1. 结论与实际修改

**当前源码不足以唯一判定现有 owner，保持未登记。** 已检查 crate 的 README、Cargo/BUILD、全部公开入口、固定动作 ABI、队列、sandbox trait 与唯一示例，核对全部 40 个 canonical module 的职责、rootBindings、依赖、写域和禁止项，并检查最相关模块的技术指南。未找到产品消费者或已声明的实现归属。

本次仅创建本报告。`MODULES.json`、`CARGO_BINDINGS.json`、验证脚本、CI 门限与 crate 源码均未修改；未提交或推送。严格 registry 仍应报告一个 unclaimed package，不能把本审查完成写成 registry 已通过。

另外确认了一个具体操作边界：**当前 registry 并不使用 MODULES.json 的 rootBindings 作为 Cargo package 归属的优先来源。** `CARGO_BINDINGS.json` 已存在，`scripts/hepta_module_registry.py::compare_registry` 因此选择显式 Cargo registry；只有没有该文件时才 fallback 到 module roots。即使未来已有明确 owner，仅给 MODULES.json 加路径也不会关闭本次 strict failure。

## 2. crate 实际职责

| 事实 | 可复核源码 |
|---|---|
| README 将本包定位为 Experiment 6 的 proposal-only computer-use hot-path scaffold | `codex-rs/hepta-compiled-use/README.md` |
| 只有一个直接依赖：`codex-hepta-types` | `codex-rs/hepta-compiled-use/Cargo.toml` |
| 五种动作是读取 accessibility tree、点击、输入有界 UTF-8、滚动、截取有界区域；固定 256-byte frame | `src/action.rs::ActionOpcodeV1`、`ActionArgumentsV1`、`ACTION_FRAME_BYTES_V1` |
| 校验 generation、已供给 grant 的 digest/mask、序号及有界编码；并不签发 authority | `src/lib.rs::ActionVerifierV1` |
| 名为 SharedMemoryQueue 的当前实现是进程内 `VecDeque`，不是 OS shared-memory adapter | `src/lib.rs::SharedMemoryQueueV1` |
| `CompiledUseProposalV1` 只包装 typed frames，authority 为 `DENY_ALL` | `src/lib.rs::propose_compiled_use_v1` |
| `SandboxActionPortV1` 是接口；当前唯一实现 `DenyByDefaultSandboxV1` 始终返回 `NotConfigured` | `src/lib.rs::SandboxActionPortV1` 与其实现 |
| 唯一 runner 使用自行构造的演示绑定，预期 sandbox 拒绝；不是产品 owner 组装 | `examples/compiled_use_runner.rs` |

`#![forbid(unsafe_code)]`、无动态代码加载和无实际 OS/browser 调用，与上述定位一致。这些边界说明该 crate 是类型化提案/传输原型；它既不是浏览器效果所有者，也不是计划持久化所有者或神经动力学实现。

## 3. 消费者与来源核对

1. 对工作区全部 Cargo manifests 解析普通、开发、构建及 target 依赖，包括别名的 `package` 与相对 `path`，没有发现任何 manifest 消费 `codex-hepta-compiled-use`。
2. 对固定 HEAD 的 Rust、apps、sdk、tools 检索 crate 名和公开提案/sandbox 符号，排除本包后未找到产品调用。
3. 对 docs、experiments、scripts、Bazel manifests 与 workspace Cargo 再检查，本包外明确命中为 `codex-rs/Cargo.toml` 的成员登记。这说明它被构建工作区列入，不等于存在产品消费者或模块 owner。
4. `docs/design/shared-stem-multimodal-ndu-fastpath.md` 的 FastPath 设计把提案、ActionIR 验证、局部执行/观察、receipt 与 Guardian/TaskFlow/Agentd owner path 分开，明确热路径优化不替代既有 owner。该设计没有将本 Rust crate 唯一登记给其中一个模块。

“未找到”限于本次读取的工作区、固定 HEAD 和上述符号/依赖范围；不声称审阅了仓库外未提供的应用。旧文稿、包名和实验名称不是独占所有权证据。

## 4. 现有规则如何约束判定

已读取根 `AGENTS.md`；没有为本包给出特殊 owner，也没有允许按名称推断模块归属。

`docs/modules/MODULES.json` 的规范规则包括：每个主要 source root 一个 module、每个持久域一个 authoritative writer、需要 primary/deputy、composition facade 不得拥有 domain facts、source binding 状态与技术文档必需、文档不代表实现。其 `authorityScope` 为 `module_identity_ownership_dependency_and_writer_source`。

`docs/modules/README.md` 的 Cargo registry closure 段明确：MODULES.json 管 canonical identity；Cargo.toml 管 compiled package identity；CARGO_BINDINGS.json 管 package-to-module 映射。`scripts/hepta_module_registry.py` 顶部与 `compare_registry` 的行为与这份说明一致，不是验证脚本失效。

相关模块指南进一步要求 cross-owner 变化具有明确 co-owner 或独立集成工作包，工作包不得自行扩张模块职责。这里不是等待某个形式审批，而是尚缺可由实际代码验证的唯一归属关系。

## 5. 候选归属为什么仍不唯一

| 候选模块 | 可能的相关性 | 尚缺依据或存在的职责冲突 |
|---|---|---|
| `platform.wire` | 固定 frame、版本和有界 codec | 当前模块是 transport-neutral framing/codec 边界，禁止 domain runtime；本包同时包含特定 UI 动作、可变队列和 sandbox 接口。若未来拆出纯 codec，可能合理，但不能把整个包未经划分直接当通用 wire |
| `browser.servo` | 点击、输入、滚动与浏览器动作有重叠 | browser.servo 已有独立 JS action/bridge/runtime/journal/private-worker 协议；本包没有 Servo/browser profile、页面生命周期或该 owner 的实际调用，通用 accessibility/capture 也不限于浏览器 |
| `automation.taskflow` | TaskFlow 可调度动作提案和效果 | 其已有职责是 schedule/occurrence、durable run/outbox 与 registered effect owner 的编排；本包没有该持久模型，也没有被其消费。编排层不应仅因未来可能调用就自动取得所有 effect ABI 的所有权 |
| `runtime.codex` | computer-use 可能经过 Codex 执行脊柱 | 该模块具体负责 App Server/thread session、intent/terminal/reconcile adapter；本包无 App Server 或 thread 依赖，也没有相应 caller 绑定 |
| `neuron.runtime` | README 使用 Cell/低延迟措辞 | 本包没有 CellKernelV1、动力学、可塑性或 neuron checkpoint；名称不能把动作传输归为学习基座 |
| `intelligence.control` | 可组织候选提案 | 其任务是组合已有七个 owner 的 intelligence ports；本包没有进入该组合，也不是它的事实/执行所有者 |
| `kernel.authority` | 有 capability mask 与 generation 校验 | ActionVerifier 接收外部给定绑定，不具备 authority lease/revocation 的所有权；把输入校验等同 authority owner 会混淆职责 |

其余模块的已声明数据域、输入输出与本包没有更强的直接实现联系。没有哪一候选同时满足“明确产品 caller、同一职责、同一生命周期/写域、既有规范声明”的充分组合。

## 6. 关闭该项需要的最小架构事实

可以沿以下任一真实产品路线形成有依据的决定；本报告不替产品选择路线：

- 如果作为 browser.servo 的私有快路径，先给出该 owner 的实际 adapter/caller，将 frame 的 session/page/generation、final-use、terminal/reconcile 对接既有 browser owner，再明确本包只承担其内部 transport。不能替换原 effect 所有权。
- 如果作为跨多个效果 owner 的共享协议，先分清纯 ActionIR/codec 与队列/宿主 adapter，说明共享 ABI 属于哪个现有契约模块、其余实现由谁拥有，提供实际消费者和兼容性边界。
- 如果作为 TaskFlow/Codex 的专用实现细节，先形成该 owner 的真实消费关系，明确持久身份、失败/未知结果与恢复归谁负责，避免新并行 owner。

有明确决定后，compiled package 映射需要写入 **CARGO_BINDINGS.json**；source roots、SOURCE_BINDINGS、技术指南及受影响的依赖/端口投影按现有契约一致更新。严格 registry 只验证这些声明之间的结构关系，不会替代职责正确性验证。

本项采用“有充分唯一依据才登记，否则记录歧义”的审查判据，因此没有临时任选一个 owner，也没有删 workspace 成员、放宽 strict 或添加例外来消除失败。这是对实际职责证据的要求，不是要求用户再次批准已授权的开发。

## 7. 核验身份与前后结果

首次运行命令：`python3 scripts/hepta_module_registry.py --strict --pretty`。

- exit code：`1`；stderr 为空。
- canonical modules：`40`；发现 Hepta Cargo packages：`53`；已绑定：`52`。
- 唯一 unclaimed：`codex-hepta-compiled-use` / `codex-rs/hepta-compiled-use`。
- ambiguous roots、unregistered bindings、unknown modules 均为空。
- stdout SHA-256：`2e858b31f71102a1488e541687468dbde4681ce32db6e90c306d3f8122035205`。

未修改前的身份：

| 文件 | SHA-256 |
|---|---|
| `docs/modules/MODULES.json` | `be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5` |
| `docs/modules/CARGO_BINDINGS.json` | `2a7f361a5c701801ae5ec49bfa8dd7152f998f4222dbc77b6a0afca494e1ccb3` |
| `scripts/hepta_module_registry.py` | `bf82618b0102fe12f059ac96fd0d870350af50ee179d4389656d5c87dd61cd87` |
| `codex-rs/hepta-compiled-use/Cargo.toml` | `696b4e139387c64626c86f2d1857b2ae1abc6a40d6714162d05e12b6a2a80fbc` |
| `codex-rs/hepta-compiled-use/src/lib.rs` | `f2a95c611893cbe576a31cf3fa33c4a47e7713726defc40c5c86eacca99439fe` |
| `codex-rs/hepta-compiled-use/src/action.rs` | `e5d7c0dde645d12f4ff9e885d4c39434b57e482003a8568af3466050e00dbfe8` |


### 最终复核

审查结束后再次运行同一 strict 命令，exit code 仍为 `1`，stderr 为空，stdout SHA-256 与首次完全相同。上表 6 个文件的字节摘要全部保持不变。本次仅新增本报告，没有修改注册表、crate、检查脚本或 CI 门限。

两次完全相同的原始报告：

```json
{
  "ambiguousRootBindings": [],
  "boundCrateCount": 52,
  "canonicalModuleCount": 40,
  "cargoHeptaCrateCount": 53,
  "declaredRootsWithoutCargoPackage": [
    "apps/hepta-browser",
    "apps/hepta-control-ui",
    "apps/hepta-native",
    "codex-rs/codex-app-server",
    "external/HeptaBao",
    "third_party/servo-patches",
    "tools/hepta-engineering-control"
  ],
  "modulesWithoutCargoPackage": [
    {
      "module": "browser.servo",
      "paths": [
        "apps/hepta-browser",
        "third_party/servo-patches"
      ]
    },
    {
      "module": "ui.control",
      "paths": [
        "apps/hepta-control-ui"
      ]
    },
    {
      "module": "ui.native",
      "paths": [
        "apps/hepta-native"
      ]
    }
  ],
  "schema": "hepta.module-registry-drift.v1",
  "status": "drift",
  "unclaimedCargoCrates": [
    {
      "package": "codex-hepta-compiled-use",
      "path": "codex-rs/hepta-compiled-use"
    }
  ],
  "unknownModules": [],
  "unregisteredBindings": []
}
```
