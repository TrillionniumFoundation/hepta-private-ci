# MUNI FINISH / CONTINUE Euler 接线合同

## 1. 本次交付范围

本目录新增 `muni_euler_field.py` 与 `muni_finish_execution.py`，接收**调用方已经载入、冻结、完成资产准入**的 field、初始状态、caption context 和 image mean/std。接口不下载权重、不编码 caption、不采样世界噪声、不调用 target scorer、不训练。旧 `finish_budget.py`、`finish_hazard.py` 及其原工程 gate 保持原字节。

当前状态是 source/合同/工程 verifier **候选静审，尚未运行 Torch 或自然模型**。工程验收仅使用显式标记的、无随机数的 affine field probe；通过后也只能证明接线、算术和账本，不构成 MUNI 自然质量或 caption 训练结果。

依据已逐字读取的固定源：

| 对象 | 仓内 Git blob / 上游身份 |
|---|---|
| MUNI | commit `581bcab7921f2046342c294dc4559c806d5e301c` |
| FlowSampler | `1a159225ca2c8322f024a24d00e5d55afc52e662`，原 `muni/modules/flow.py` |
| MLPFlowDenoiser | `78250faa1392b28dc4f49c034592a083459ddccb` |
| 既有 quality_components / run_quality | `1b61738753f7738f0b7c263694757be2267faa2f` / `d2a7a385eaf417c589adf3a409b2e927ae3f52fa` |
| 冻结预算拓扑 | `a98a8f811ffd4295b7ae9dc4b674e40a09a74356` |

数学训练目标与估计范围沿用 [自然训练补遗](NATURAL_POLICY_TRAINING_ZH.md) 和 [NDU 范围说明](NDU_SCOPE_ZH.md)；这里实现的是其中固定 field、policy-only FINISH 的执行接口，未实现一般 recursive NDU / BSDE 后端。

## 2. 精确 field profile

状态为 F32 `[B,1,768]`，单 context 为 F32 `[B,768]` 或 `[B,1,768]`。mean/std 为 `[768]`，std 严格正，所有输入有限、无梯度并处于同一 CPU/CUDA device。online 只允许 B=1；offline bank 允许 1≤B≤64。步数 S 为 1..64 的整数，明确以 F32 `linspace(0,1,S+1)` 构造网格。

固定 noise_scale=1、prediction=v、CFG=4、rescale=0、linear schedule、Euler。每次实际 field 查询按上游算术计算
`scale=u+(1-u)`、`raw=z*scale`、`time=u/scale`，然后：

1. conditional：`model(raw, grid_pos, time, y=0, context=c)`；
2. unconditional：同一个 y=0，仅 `context=None`；
3. `v = v_uncond + 4*(v_cond-v_uncond)`。

这正是固定上游直接 velocity 分支；没有另走 x0 重构或 denom_eps 截断。一个完成的 field 查询有 **2 次实际 batch backbone 调用**，对应 2B 个 sample NFE。非有限输出或中途异常保留 started / returned / completed 的差别，不记成完成查询。

CPU/CUDA autocast 均拒绝，所有设备要求 float32 matmul precision 为 highest；CPU 还要求 MKLDNN matmul 的有效 fp32_precision 明确为 ieee（未显式准入的 none 也拒绝），CUDA 还要求 matmul/cudnn 的 allow_tf32 为 false。构造、预付 query 前、每次 backbone 调用前后、Euler/反标准化和 seal 都检查相关边界。接口不修改调用方全局配置；调用方必须在独立准入阶段明确设置并记录配置。混用新旧精度 API 引起的查询错误也失败关闭。该合同不推导不同设备 bitwise 相同。

这项 CPU 条件有固定版本来源：[PyTorch v2.14.1 Context.cpp](https://github.com/pytorch/pytorch/blob/v2.14.1/aten/src/ATen/Context.cpp)（blob1198069340f1c51765938e15a28a6af34f1dac02）中 high/medium 同时配置 MKLDNN 的 TF32/BF16；[mkldnn backend](https://github.com/pytorch/pytorch/blob/v2.14.1/torch/backends/mkldnn/__init__.py)（blob6c7326496a50727ad782e51891d245fc996908ba）提供有效精度接口。因此不能把这些设置概括成与 CPU 无关的 CUDA 开关。

## 3. 一次 paid field 的两种合法用途

`session.query(z,k)` 返回 `PaidField`，记录该状态与实际 velocity：

- `paid.at("next")`：用当前 velocity 前进到本网格下一点；
- `paid.at("finish")`：用当前 velocity 一次完成剩余区间直到 u=1。

两者的 dt 采用上游的 normalized-time 公式。它们共享**同一已付费当前 field**；不允许从尚未查询的未来 velocity 构造特征或终点。每个目的网格点的 Euler 代数只计算一次，重复取回仅克隆缓存；末段 next 与 finish 的目的点相同，因此只算一次代数。底层 u=1 query 不调用 field、不增加 NFE，返回已完成状态；收费执行拓扑的 terminal 始终满足 k<S，不会为 u=1 再收费。

FINISH 的输出是完成剩余 Euler 区间后的状态，随后恰好一次 `raw_feature=z.squeeze(1)*std+mean`。不能把未完成的 z 当作自然输出。1、7、25 步 baseline 各自使用自己的完整网格和状态链；不从另一个网格抽取点冒充完整 baseline。

## 4. Online 与离线 bank 的账本

`Budget` 中 init / policy / field / output 是预声明的**每输入逻辑工作量**，不是实测 MAC、FLOP、时间或电费；`Fees` 是独立的精确有理效用收费。初始化及 mean/std/condition 准入由调用方完成，接口只保留其输入 manifest 绑定；报告明确 `initial_encoder_executed_here=False`。

online 先扣 init 并预留一次真实 field 和 output。仅当预算还能承担 policy+一次 CONTINUE field 且未到末段，才：
支付 policy 的逻辑工作/费用，调用策略，随后执行选中的 paid field 更新。
策略选择 FINISH 同样已支付这次 policy。预算/末段 forced FINISH 不调用策略、不收 policy 费、不增加虚构 STOP 概率因子。

若在 k 处结束，实际 field 查询 k+1，output 变换 1；voluntary terminal 的 policy 次数 k+1，forced terminal 为 k。固定完整 `fixed_plan` bypass policy，按实际 init+(k+1)field+output 收费，不假扣未执行策略。其全部费用合法性在修改 session 执行账本前验证。

offline bank 只生成唯一 CONTINUE 前缀及其全部合法 FINISH 候选，不执行 policy。令 K=潜在决策次数，则 field K+1、output K+1、policy 0；per-input 工作量为 init+(K+1)(field+output)。这可以超过单次 online 预算，报告不截掉真实 bank 成本。每个候选另保留其 counterfactual online 费用，供 hazard 目标使用，不能把 offline 总开销冒充单条部署费用。

报告 `work_spent` / `fee_spent` 采用上述 per-input 基准，另给 B 倍算术总额；batch/sample NFE 分别按实际调用计数，B 倍逻辑总额不声称等于批处理硬件开销。失败发生前已实际开始的 field 或 callback 保留尝试收费和真实计数；域/精度预检查拒绝时不会伪造 backbone 调用。

policy 费用合同包括准入的 feature 构造、head 计算和动作选择；代码目前独立计 callback 数量，**没有独立测量任意 feature 函数的 MAC/时延**。哈希、张量克隆、校验、日志也实际消耗资源，纳入 session 的总 wall 时间但未写进上述逻辑预算。该时间不是去除审计开销的推理 latency；任何真实资源约束必须另给完整计量/预算和准入，不可把这些操作当免费。

## 5. Feature bank 与可见信息

`Observation` 只有当前 prefix state、caption context、prefix index、当前 path time、扣除 reserve 后但尚未支付当前 policy 的 remaining。offline 与 online 在同一前缀采用同一个观察定义。在线回调收到克隆的 detached 张量，持久修改其 state/context 会使执行失败；未访问的 target、未来 velocity、未来 FINISH 输出不在回调参数中。

未来 feature 函数须单独冻结 source、输入字段、dtype、成本及 admission；当前模块**不擅自选择自然特征**。若要使用当前 field，则必须先付 field 成本并重新证明动作/缓存/预算合同，不能把这个默认的“先策略、后 field”接口悄悄改成看免费的 velocity。

外部 target 仅允许进入训练监督或独立 heldout scorer。bank 返回的 terminal tensors 与 observations 必须分别传给 scorer/loss 和 feature builder；只收到 Observation 并不证明恶意 Python callback 的闭包无法访问全局 future/target，调用方必须审阅并冻结闭包/外部依赖。输入 SHA 同样不是这样的信息流证明。

显式 uniforms 是唯一动作抽样输入，数量固定为 K；提前结束后未用项不算实际决策。field 与 callback 的合同要求无额外随机抽样。代码比较全局 CPU/CUDA Torch RNG 边界状态，未声称能监控所有 Python、NumPy、外部服务或恢复原状态的隐藏随机调用。

## 6. 身份、失败与数值界限

expected_state 必须来自外部已核验 admission，逐 tensor 绑定名称、shape、F32 dtype 和逻辑字节 SHA256。自然模式还核对固定 checkpoint/model blob、MLP 类名、69,275,136 参数和 75 个 state tensors。initial/context/mean/std 逐张量绑定，并保留外部 manifest SHA；接口不会把用户传入的两个相同哈希自动升级为可信来源。

构造和 seal 对完整模型状态、输入张量、device/eval/frozen 属性核验；每次实际 backbone 调用核验 supplied inputs 未被持久修改。它们是**观察边界检查**，不能证明检查之间未发生又恢复的修改、动态代码未被替换、任意 hook 无副作用，也不能只凭类名证明官方 Python 实现。source/依赖/weights/state/read-only 生命周期的准入仍属调用方责任。

`ExecutionFailure` 携带原 report 和已生成 partial tensors；代码不丢弃失败样本、不重采样、不自动回退再宣称原 law 无偏。非法 precision、NaN/Inf、输入修改、模型/RNG 改动、callback 异常均是该次执行失败。运行方应把原始 JSON、partial tensors、stdout/stderr、source pins 和资源 receipt 一并归档。F32 范围检查不提供全域数值误差定理，也不把失败后的选择性保留称为自然总体结果。

## 7. 工程 gate 的预声明范围

独立 verifier 采用无 RNG 的 768 维 affine probe，固定 dyadic inputs；不载入 MUNI/CLIP/tokenizer 或下载数据。它必须同时对照未改写的固定 FlowSampler AST 定义、独立整数/有理费用账本，以及探针自身的实际调用记录。

计划覆盖：paid field 双端点复用、u=1 零调用、S=64 末端小于旧 denom_eps 的 direct-v 分支；合法 batch/context layouts；online 全 terminal 路径与 forced no-policy；offline 超 online cap 的真实成本；不同完整 baseline 网格；固定费用预拒绝不改账本；观测/模型修改、非有限输出、半次 CFG 失败及精度变化的留档。失败证据与通过证据都保留。具体 source、cohort、资源上限和 source 前后身份由 parent 审查并冻结后，才允许唯一一次有界 gate。

即使 gate 通过，仍需资产/字幕 split、实际 MUNI F32 field 对照、可见 feature 函数、外部固定质量与真实成本准入，以及 fresh actual-law candidate 验收，才能讨论自然训练或部署质量。当前 L/14 target cosine 只衡量指定 image-feature 对齐，不能代替官方 B/32 指标或生成图片质量；本接口也没有自然音频/视频输出能力。
