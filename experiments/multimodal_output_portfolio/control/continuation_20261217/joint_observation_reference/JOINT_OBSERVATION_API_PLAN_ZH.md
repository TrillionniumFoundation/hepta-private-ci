# Joint-observation 最小兼容接口方案

状态：固定 `8e49e8b6d8ce994d898e19e336b2aa9c6884374c` 的源码阅读与前瞻设计；0 Rust 修改、AST/import、数值运行、H/ref。用途是保留现有真实数据接口中的联合观察，不是新增训练实验。

## 已有能力与新增缺口

`WorldModelSampleV1` 已有 sample/state/action/next_state/outcome/evidence。`Group` 将其压成 outcome_sum、count、next_counts；`TransitionEstimateV1` 提供整体 mean_outcome 与 next-state branches。风险中性加性备份 `E[r+gamma V]=E[r]+gamma E[V]` 对此没有语义缺陷，原 Q32 舍入合同不变。一般 `E[Phi(r,V)]` 或 `E[exp(-eta*r)Z]` 则还需要配对。

原 `world_model_identity_binds_exact_rows_and_is_permutation_invariant` 测试已经明确：交换 outcome 后数值均值/branches 不变，model/estimate digest 会变。opaque digest 绑定身份，但不提供被压掉的联合矩；不能说完整旧 artifact 两环境相同，也不能称旧风险中性实现已 bug。

## 精确源与接点

所有路径在 `codex-rs/`：

- `hepta-bellman-operator/src/world_model.rs`：`556313af114ccfcc3e1215f4da8cd20529f9ae24`，全文；原 Sample/Group、fit_transition_model、controlled_v3、predict_transition。
- `hepta-bellman-operator/src/dataset_bound.rs`：`7ae41bc0310d08ebb7bfb2913c4da60f805b3615`，全文；verify_world_model_dataset_v2 验 receipt/evidence-set 后原样交 samples，fit_transition_model_verified_v2 调旧 fit。
- `hepta-bellman-operator/src/lib.rs`：`84a4e816121e2534a000906ba3a2c56993284bf1`；`src/learned.rs`：`d3c69947553c8c108c7c7dc3cfc33ee1ccb40f22`，均全文；既有 re-export 和 TabularOperatorSampleV1.target。
- `hepta-bellman-operator/src/world_model_tests.rs`：`290d18a6a5fa4b9c9c16f0bdb8126dcb52ac5a58`，全文；三观察 fixture 与 outcome-reassignment。
- `hepta-shadow-qualification/src/lane_e_closure_tests.rs`：`b01992c355c8bc4a1c37ce8198b4a0b0ec459f28`，本作者仅 grep 第425行 fit；`tests/lane_e_api_contract.rs`：`d431b321b34f9ce88ab16c0d34da49fb7c93c9df`，仅 grep 第93/94/104行符号接口。不冒领完整消费者审阅。

## 最小并列 API，不改旧 V1

建议新增 `JointAtomV1{next_state_id,outcome:FixedQ32,count:u32}`，以及 `JointTransitionEstimateV1{state_id,action_id,sample_count,atoms,estimate_digest}`。新 fit/predict 与旧类型、digest domain、函数和结果并列；不向旧结构加入必填字段，不替换旧经验表。

输入复用原 joint samples；仅合并 `(next_state_id,outcome.raw())` 完全相同的观察。atoms 按此键排序，count 正且总和为 sample_count；主要概率保留为精确 count/sample_count，不先对每原子做 Q32 量化。新拟合后模型应保留 private integrity、synthetic=true、DENY_ALL、unknown pair 拒绝及 evidence 唯一性。初版 verified 域可沿原16384样本上限，并单独固定每 pair 至多1024 joint atoms；超限拒绝，不合并不同 outcome 或丢样本。新增域不缩改旧 API。

一个不可变 semantic contract 绑定 state/observation 定义、outcome 的净增量/费用单位、时间预算与合法集来源、terminal completion、objective/driver。它只是声明的身份，外部 producer 的语义认证不能由非零 hash 替代。原 verified wrapper 的 evidence membership 也不独自证明 typed outcome 与原记录内容的语义映射。

原样本没有 terminal 字段。查询须提供覆盖全部 next_state 的冻结 continuation 与 terminal 规则，不能默认每个 next_state 已完成。若所有终端 payoff/费用已在 r 中，value 续值是0而 partition 续值是1；否则使用正确的 decoder/费用/随机 G completion value。隐藏过去 reward 的风险信息态条件引用既有 encoder/belief 合同，这个新表不会自动解决。

## 只做可验证的联合求和

对 N 条原观察，分组计数 n_j，任意冻结原子函数 f 有逐项恒等式：

`(1/N) sum_i f(r_i,s'_i) = sum_j (n_j/N) f(r_j,s'_j)`。

参考查询先只接每原子的精确有理值或认证区间 `[l_j,u_j]`，返回 `sum n_j*l_j/N` 与 `sum n_j*u_j/N`；绑定 model/continuation/aggregation 身份。此层不内建浮点 exp、任意执行插件或 BSDE solver。entropic 正因子与一般 Phi 由各自冻结 producer 提供。恒等式适用于经验表，不构成对真实环境的置信保证。

单个冻结 continuation 的更短接线是：从每条原始 joint observation 生成正确 transformed target，再交已有 `TabularOperatorSampleV1.target`。须绑定 continuation、量纲和 Q32 数值误差。更新 continuation 时，必须保留原始 rows 或新增 joint atoms；旧 marginal 表不能重建新 target。

## 可手算且严格改变动作排序的例子

取 eta=log(2)、Z(x)=1、Z(y)=1/2，两个环境各有两条等权观察：

| 环境 | 配对 | E[r] | P(x),P(y) | partition |
|---|---|---:|---|---:|
| A | (x,+1),(y,-1) | 0 | 1/2,1/2 | 3/4 |
| B | (x,-1),(y,+1) | 0 | 1/2,1/2 | 9/8 |

outcome 原字为合法的 +/-2^32，半概率也精确可表示。对应 terminal value V(x)=0,V(y)=1，两环境加性均值都为1/2；旧风险中性摘要正确回答该目标。与确定总回报0、partition1的动作相比，A更好而B更差，entropic 排序严格翻转。model/evidence hashes 可以不同；相同的是旧数值投影。此为证明反例，不是训练或采样试验。

## 可迁移参考器的具体必要性与冻结范围

建议研究目录 `continuation_20261217/joint_observation_reference/`，仅标准库整数/Fraction，一份约200行 reference 加约150行 verifier；不修改未读 Rust 消费者。目的仅是检验“原联合观察→新联合表→非线性 target”新增通路，避免再次退回两个 marginals；不是再训练 toy policy。

固定三个检查组即可：

1. 复用原 Rust 三观察 fixture：raw outcome10/20/30、next-state计数2/1；核 sample_count3、raw mean20、旧概率原字2863311531/1431655765，新视图同时保留三个 joint atoms。
2. 上表 A/B 的合法原字和一个固定 continuation；直接逐行求和与原子求和独立得到3/4和9/8，旧数值投影相同。另保留原 outcome-reassignment 结构与 canonical 排列不变性。
3. 只加新增边界所必需的拒绝：重复 sample/evidence、未知 continuation/不匹配 contract、篡改 atom/count。摘要不能自授 authority，所有输出保持 synthetic/DENY_ALL。

若 root 接受这个接线范围，再冻结具体 source/cases/pins/资源，复用现成10秒框架一次验收；目前尚无 reference 数值执行。Python 身份/记录规范不冒充 Rust Digest32 编码一致性，typed Rust 移植仍需 owning crate 的 conformance 检查。该门不证明真实 producer 语义、总体泛化、全神经最优或一般 NDU 训练收益。
