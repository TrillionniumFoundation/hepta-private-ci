# 显式 borrowed Core 预算：隔离实现与未执行资格

## 1. 本次改动的边界

这是 Hepta Git `4c1b7b8775acbbf4d68b36a42a313bb3a362e7a3` 上的独立源 overlay。原始恢复目录保持原字。本目录没有运行测试、Core、native、LDL、浮点 oracle、模型、world、fit 或 TEST。`PREPARE_OVERLAY.py` 只核原件 SHA、执行精确文本替换、AST parse 和写出候选源码/差分；它不导入 Hepta。

已资格旧运行包含 310 个 Python 文件，完整 Git 含 311 个。root 已独立确认唯一差异为 `hepta/hia_episode_root_coin.py`；排除该项得到旧 package SHA `b704385a7c3808646848a6006db5e82633e319ff12dba7618204a0e1eb236d54`。本 overlay 可以施于这些被逐字核验的同名原件。下一执行应在独立组装的 310 原件闭包上加本 overlay，新增 policy 模块后为 311 个 Python 文件。完整 Git 原件不删除；新身份也不冒称旧资格身份。

需要这个改动的实际原因是旧 borrowed 路径 `_vm_observation` 硬编码每例 10,000,000 Core ticks，而固定 full53 LDL 的一个成功例已由源码计数给出超过 10M 的下界。单纯改调用方的 `steps=` 不能改变这一硬编码，原 ledger validator 又独立拒绝大于10M的限制。这里明确修改被审核的合同，而非绕过原门。

## 2. 公开字段和管理员选择

管理员构造新服务时显式选择：

```python
HIAAgentService(
    state_root,
    artifact_roots=artifact_roots,
    core_step_profile="hepta.hia.agent.borrowed-core-budget.research.v1",
)
```

工具 `hia_context` 的 `budget` 新增可选字段：

```json
{"max_core_steps_per_case": 100000000}
```

| 服务选择 | 未提供字段 | 提供字段 |
|---|---|---|
| 原默认 constructor | 原 borrowed 10M；原 context/ledger 无新增 policy 字段 | 必须为 exact int，范围1..10M |
| 显式 research constructor | borrowed仍10M，但记录显式 profile | exact int，范围1..100M |
| 没有 borrowed exports 的 workload | 保留原 scalar 行为 | 拒绝字段 |

`bool`、浮点数（即使是100.0）、字符串、零、负数、超上界及未知 profile 都拒绝。现有 JSON-schema integer 实现会接受 integral float，因此新字段另经严格 `type(value) is int` 门，不能沿用旧字段的 `int(...)` 规范化。wire 只能请求 count，没有设置管理员 profile 的字段。profile 是服务配置中的 authority 选择，不是调用者提交的 capability，也不声称能防止已控制 Python host 的人任意改程序。

catalog 与 MCP projection 同步加入字段，projection 的 catalog SHA 重新绑定；后续输出仍使用既有公开 response schema。新信息放在被 hash 的 context、backend/compiler profile、reference report、Core ledger、measurements 工件中。普通 CLI/worker 没有新环境变量或隐式默认，原构造形式仍选10M。

## 3. 完整传播路径

1. constructor 在 AgentStore 创建前核管理员选择及不支持的 producer 混用；显式 research 遇到旧 selected execution-observation owner 时拒绝。
2. `hia_context` 先核实际 workload 的 borrowed exports，再从 budget 与管理员选择生成封闭的 policy。policy schema/profile/count 及管理员 marker 写入原 context 工件，context SHA 连同 workload、installation、catalog、compiler/target 一起固定。
3. `_context` 重新从保留 budget 和当前管理员选择推导 policy，要求字段存在性、profile、count 完全相同；跨选择、删字段、改count都不接受。
4. `_hia_evaluate` 向 baseline 与 candidate 的 `run_reference_batch` 传同一个保留 policy。没有从 candidate 或 native 报告反推新预算。
5. parent runner 校验 policy 只用于 borrowed reference mode；新字段写入 parent 创建的 request pipe。child 在 Core verification/执行前重核 mode、exports、policy；native/selfhost模式收到该字段即拒绝。
6. `_vm_observation` 仅对列入 borrowed exports 的函数读取 policy count。mixed workload 中 scalar case 仍走原1M默认 scalar路径；public `execute_program` 的最大10M gate 完全未改。
7. adapter 将相同 count 和 policy 交给 `_Machine`；实际 limit 必须等于 policy count。tick 仍在函数进入、每条 op 和 terminator 执行前计数。超过限制时实际 steps 为 limit+1，保留当时的真实 workspace/output 字节。
8. Core ledger 附显式 policy；validator 只在已检查 research profile下允许上限100M，所有资源守恒、trap分类、step-stop等号等旧不变式继续检查。
9. child report 附同一 policy；parent 同时核 top-level 与每个 borrowed row 的 policy、function、实际 steps、有限 stop prefix 和 complete。无新增 policy 的旧默认报告保持原结构。
10. research request journal binding 加管理员 profile 与实际 worker/backend/catalog SHA；保留 replay 前重新核完整 installation。相同 request 重放只返回原件，改 profile/count/source 与原 key 不相容。context SHA 已将 count 纳入后续请求身份。

所有 policy 构造/验证返回新字典；运行时 count 是 immutable int。不把调用者可变字典的后续修改当成改变已经保留的执行预算。

## 4. selected owner 与故障

原 selected execution-observation ABI 只有七个参数，其源策略最大10M。当前新研究 profile 不声称该 native owner 已支持100M。constructor、context、runner/adapter 的早门以及最终 validator 都拒绝显式 policy 与该旧 owner 的组合。不存在从显式 selected owner 失败后转回 Python reference 的 silent fallback。

新 policy 不扩大任何 wall、CPU、address-space、heap、call-depth、候选数量、native lease、slot、quality、patch 或 adoption 权限。原 child process group、parent death、timeout kill、终态确认和 snapshot 读回不变。计步预算与 wall/CPU 是不同限制；满足90.91M静态tick上界也不证明某个墙钟配额可完成。

任意 Core 步数/墙钟资源失败仍保留 budget_exceeded 或未完成实际 prefix。不同预算下重新执行必须另有冻结与批准，不能在本次 key 失败后自动加预算或换 key。正常非零数学状态码的 output 保持证明，不延伸到被杀进程在最终 output copy 中断的场景。

## 5. 默认行为及范围

新源的 worker/catalog 身份必然改变；“保留默认”指旧无字段请求的语义、限制和 ledger shape，不指新 worker 冒用旧 SHA。已运行 RN32/RN64/division 与旧 kernel compile 证据只作为来源，不能自动作为新源执行资格。

本目录未来的小型工程测试只使用六 ticks 的拷贝函数与一个三 ticks scalar：检查有限 stop 在写入前后分别保存原字/已写字，检查实际 child 报告、source/selector replay、schema与cap。它不执行full53，不选择数值候选。全十二符号菜单仍须 root 的独立协议/实际批准；全量数值成功之后也只是 fixed-λ 数值 proposal，还需要 exact residual/球/gap 与独立质量门。

`preparation_v1/` 保留首次 source preparation 原件。随后只补 report 错误字段的严格类型/分类校验，使畸形 `ledger.error` 归入明确拒绝；初版没有执行测试，修订没有改 cap、算术、context或runner路径。最终 freeze 绑定当前完整 overlay，不把初版 preparation receipt 当当前 helper 的最终 pin。
