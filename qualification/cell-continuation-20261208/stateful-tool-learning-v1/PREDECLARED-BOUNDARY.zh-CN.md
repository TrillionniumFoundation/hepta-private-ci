# ToolObservation 准入与条件 belief：预先限定的数据入口

本阶段只读取已经封存的 SQLite 工程夹具：源码 `e2826a7f8f8250c2e50612ecb5fe1cbd94c19ba5`，结果 `afeb8de49128926982965de8862225344382bd62`。输入是原二十次调用的原件，不新增工具调用、环境动作、模型 forward 或科学 cohort。三进程工具夹具不会重跑。

## 私有审计与可训练观察分端口

owner 准入端可读取完整 PLAN、工作者请求、进程回执、调用尝试、调用响应及 SQLite 原表，逐字节核对原来源。这些资料停留在私有审计端。它输出一个新的、完整的 `hepta.policy-eligible-tool-exposure.v1` 文档；未来独立原生 Observer 核对后可将这份文档作为 Memory 正文。当前 Python owner 核对不冒称原生 Observer 托管。

训练 child 的实际 stdin 与策略输入都只能包含这种完整可用观察。它们不得收到原世界 SHA、私有回执 SHA、原 PLAN SHA、私有配置/映射、原件路径、进程 stdout、数据库副本或未来 PLAN 内容。仅在最终模型输出时删除这些信息不够，因为读入时已构成额外信息。

每个原环境配置由 owner 分配一个独立随机的公开 `context_id`；同一世界另有 `world_id`，同一任务过程另有 `episode_id`。每次曝光另有 `source_id`。全部使用独立 256-bit 随机 nonce，不从私有世界或原件 SHA 派生；私有审计端保存 nonce 到原件的对应。子进程只看 nonce，不能把低熵摘要当作可枚举状态的 oracle。随机分配身份不算新环境样本。

完整可用正文仅允许这些顶层字段：`schema`、`source_id`、`context`、`world_id`、`episode_id`、`request`、`observation`、`origin`。`context` 仅含公开部署 ID、公开 revision、随机 context ID、公开八 token 列表和公开假说 profile。`request` 只含公开 request ID、请求部署/revision、操作和公开参数；`observation` 只含 resolution 与公开 outcome。来源固定为 `content-bound-external-unanchored`。任何多余字段均拒绝。

原始环境承诺也不进入 learner。真实调用时，工具 proxy 在 owner 端把公开 handle 解析为实际环境与承诺。原生 Memory cut、Dataset descriptor、Observer 原签名及访问权检查留在原生端；Python 不通过调用方的布尔字段获得权限。未来 live-entry 应提供实际正文原字节及其 SHA，完整 prior checkpoint 也只含这类已允许资料。当前阶段不伪造 native envelope。

## 新观察类型与 UNKNOWN

这是一条有状态工具曝光，不是 `finite_test_failure`，也不是原生 Decision/Outcome、IPS 记录或采用证据。`new`、`replayed`、`conflicted`、`quarantined` 与 `unresolved` 分开保留。缺失响应只能产生 UNKNOWN 曝光，不能被假设为无错误。原先二十条完整回应的事实不会变成二十个独立学习样本。

ACK 的 ACCEPTED 不证明 durable goal。probe 和 read 的实际数值才是对应公开观察；回放的旧 read 不是当前状态。请求冲突保留先前实际效果及全部曝光，不能覆盖旧请求或秘密删除失败。原生 Replay 权利撤回和外部模型的事实撤回是不同管理动作。

## 首个条件 belief 的最小范围

公开假说类是原后端声明的八个整数变换：`x+1`、`x-1`、`2*x`、`-x`、`x*x`、`x//2`、`x%5`、`x+7`，并假定同一 context 的八 token 与八变换形成双射。它是一个明确的条件模型，不是有限观察对任意 Python 程序的普遍语义证明。

第一版只从完整、`new`、`OBSERVED` 的 probe 中提取 `(token,input,actual_staged_value)`。stage/commit ACK、read、拒绝、冲突与回放仍计入曝光，但不被偷换成新的变换训练标签。跨调用 stage→read 的归因需要额外证明期间没有未观察写入，暂不据此增加事实。

所有支持按公开部署、revision、context ID 分层；对象状态另按 world ID 区分。同一 request ID 的合法 replay 不重复增加事实。冲突 key 的事实被隔离并保留来源历史；不会把同 context 下不同新 request 的合法观测误当成相同操作。不同 context 的映射不合并。

每个 token 的可行函数集合由真实 probe 的输入输出求交，再要求存在全局双射。无一致双射时整个 context 返回 `INCONSISTENT_UNKNOWN`，不伪造一个最佳答案。只输出兼容赋值数、每个 token 的可能函数、原始支持 ID 和曝光计数，不将这些数字解释为校准概率或 qualified risk。

对原二十条曝光，四个公开 probe 输入均为 11，输出为 12、10、22、−11。根据公开函数类，这应分别识别 k0、k1、k2、k3，剩余四个 token 对剩余四个函数有 4! = 24 种兼容双射。这个数是精确有限假说推导，不是新的环境验证或泛化收益。若实际原件或实现得不到该结果，保留失败，不能修改旧工具输出。

## 正常入口准备与验证范围

实现分阶段封存：先做 owner 原件准入与严格可用文档；再做纯公开资料的条件 belief reducer；最后提供 stdin 全字节 SHA、期望源码/运行时身份、完整 prior 和实际 live-entry 正文列表的子进程 ABI。子进程输出公开 checkpoint、实际读取的公开正文清单与成本；native authority 永远为 false，原生 owner 在外部处理权限及 CURRENT。

必要边界检查包括：私有字段注入在入口即拒绝、跨 context 不混合、合法 replay 不重复计数、同 key 冲突隔离、不一致假说返回 UNKNOWN，以及子进程实际输入不含任何 owner 私有摘要或原件。原件准入、参数推导和冷恢复分别计成本，保留失败。科学 cohort 仍等待真实 Hepta adapter 与强普通对照接通后另行冻结。
