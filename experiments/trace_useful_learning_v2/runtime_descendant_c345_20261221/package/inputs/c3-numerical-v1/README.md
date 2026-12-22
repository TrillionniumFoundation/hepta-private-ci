# §9C.3 original-anchor readout 数值候选

状态：独立三文件 overlay，尚未编译、测试或获得 normal just fix / just fmt 资格。本环境没有 rustfmt；正常门槛由 root 审阅组合后执行。没有触碰运行中的 §9C.2、publisher、旧证据包或 retired target。

本片只提供纯数值候选，不证明来源授权、发布、安装、canonical CNS 或整个多代系统完成。实际 g2 slot 和双来源重验由另一个 host wrapper 提供。

## 精确接口

    fit_fixed_anchor_readout_successor_v1(
        statistics: &HeadStatisticsV1,
        anchor: &CellHeadV1,
        deployed: &CellHeadV1,
        regularization_q24: u64,
    ) -> Result<FixedAnchorReadoutFitV1, FixedAnchorReadoutErrorV1>

全部字段私有，只读 getters：

- head() -> &CellHeadV1：g3 数值候选。
- training_fit() -> &HeadRidgeFitV1：原 g1 空间 solver 结果及诊断，其 head 不是 g3。
- anchor_head_digest()、deployed_head_digest()、numeric_snapshot_digest() -> Digest32。
- numeric_snapshot_bytes()、regularization_q24() -> u64。
- has_action_change() -> bool：只与实际传入 g2 的 action 权重/bias 比较。

snapshot 身份在入口实际调用 statistics.snapshot_binding() 计算，不接收调用方另贴 metadata。同 contract、sample_count、最终参数的不同 snapshot 仍有不同身份。numeric_snapshot_bytes 是规范统计快照长度，不是原始轨迹大小、RSS 或资源预留。

## 实质不变量

只接受 g1 anchor、g2 deployed，要求同 cell、encoder、input/action shape。fit_cell_head_ridge_v1 仍直接对原 anchor 求解；原 contract、prior、objective、lambda 与数值检查不变。没有把 g2 改名为 g1，没有使用 moving prior，也没有放宽旧 V1。

目标是累计统计对应的 sum-squared loss，加一次 lambda 乘到原 g1 action 参数（含 bias）的平方距离。adapter 只取拟合的 action 参数；value、uncertainty 的全部 weights/bias 和 abstain threshold 都保留 g2。随后用真实最终参数及 generation 3 生成规范 head digest，经原 CellHeadV1 构造器校验。

NoUpdate 判定必须相对 g2 action，不能相对 g1 或全 head digest。参数可不同于 g1 却等于 g2，也可回到 g1 却不同于 g2。generation 变化导致 digest 不同，不等于 action 变化。has_action_change=false 仍保留 snapshot，不能用于丢弃新唯一来源行或撤回闭包。

同维度不能证明 action 顺序、normalization、feature 意义、实际部署或来源当前有效。slot wrapper 必须从实际持有的 g2 和 prepared input 取值，核目标及 current source closures。V3 payload 应使用 head() 并直接核 snapshot、anchor、deployed、lambda；数值结果不铸造授权。

## 六个已编写但未执行的单测

| 测试 | 边界 |
|---|---|
| original_anchor_solve_preserves_the_deployed_auxiliary_head | 非零 g1 的独立精确解；全部 g2 辅助参数保留；输入不变 |
| no_update_is_relative_to_deployed_actions_despite_new_generation | 与 g1 不同、与 g2 action 相同，必须 false |
| change_back_to_anchor_is_not_mistaken_for_no_update | 回到 g1、与 g2 不同，必须 true |
| distinct_snapshots_remain_bound_when_parameters_do_not_change | 同 contract/count/output 的不同 sample 身份仍保留 |
| rejects_wrong_generations_and_deployed_identity_or_geometry | 非 g1/g2、错 cell/encoder/width/action width 拒绝 |
| moving_prior_cannot_be_relabelled_as_the_original_anchor | g2 statistics 直接拒绝；仅改 generation 仍因 prior 拒绝；lambda 错配拒绝 |

第一项取 x=−1,+1，y=x，lambda=2，g1 action weight=1/4、bias=−1/2。附 bias 的 Gram 为 2I，所以拟合 weight=5/8、bias=−1/4；期望值不是调用同一个 solver helper 生成。测试显式导入 pretty_assertions::assert_eq，避免之前的宏歧义。

## 应用与资格

仅新增 fixed_anchor_readout.rs、sibling tests，以及 neuron lib 的 private mod 和三个导出。head_ridge.rs、head_learning_contract.rs、旧 CellHeadRidgeLearnerV1、Cargo/lock 不变。

按 candidate.patch 的 hunk 合入，不用整文件 lib 覆盖其他增量。BASELINE_PINS.json 保存实际读取的 AGENTS 与依赖；PACKAGE_MANIFEST.json 只绑定本片文件，不冒称组合后整棵 codex tree 身份。

拟定正常门槛：

    just test -p codex-hepta-neuron --lib -E 'test(fixed_anchor_readout::tests::)' --locked --offline
    just fix -p codex-hepta-neuron --locked --offline
    just fmt

按实际 AGENTS 和 root 资源安排运行并保存真实退出、选择数及日志；本片没有启动这些命令。纯数值范围仍是原 bounded floating-point solver，不是共识原语、普遍 BP 替代或训练速度实测。
