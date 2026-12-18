# 并发 NDU 研究前沿的语义对账

观察：2026-12-18 07:43 EST（12:43 UTC）。只读固定 `research/ndu-controlled-generation-20261213` 的 `88e968f19ef0b35e3acd12ad4e4b4cd619624446`，相对旧观察 `afff73a9b9a4eae58c8c0f760f164f1694b3e6c2` 增加29个提交；不写该活跃分支。main另保持 `009f20254945e6a3b7220c9f43a22a0522d35940`。

## 已补上的接口与实际验收

| 范围 | 当前事实 | 有限边界 |
| --- | --- | --- |
| joint经验CE | joint_entropic从不可变模型内部查询count/N原子，固定正eta、完整后继，中心化/expm1/log1p及补偿求和保留配对 | 原e873实际编译，6项joint_entropic、6项joint_world_model通过；完整crate为54/55 |
| owner来源 | owner_terminal_joint从真实签名Decision/Outcome按episode配对，保留原digest、target、action，拟合及每次使用重验数据 | 源与4项拟定owner测试已发布；当前尚无新源工程成功结果 |
| 原工程失败 | run50272875469唯一失败为旧loaded跨进程测试读取prediction；just test退出100，fmt未进入 | 旧失败完整保留，不能用12项新测试代替全crate通过 |
| 新工程门 | bc450909以各child独立create_new文件绑定PID与1→7→1载入/回滚；2cdf5457冻结门 | 本次实时只读run50287439796为queued，未重复启动 |
| 隐藏收益滤波 | 理论和实现保留普通belief、风险质量、参考坐标和mass的不同作用 | 8cd7996/3b40b9e实际完成6组、134策略、16,402原路径；本次未重跑 |
| 数值与总体 | 严格经验区间参考及冻结payoff总体误差路线均已存在 | 生产point的numerical_error_bound和population_error_bound仍为None |

## 目标坐标必须一致

owner的新目标是**已完成终端观测的原单位经验CE**，内部terminal marker是统计表征，不证明实际decoder交付、预算重置或全局费用已结清。它不额外加入费用/continuation。这确实补上一个真实来源接口，不能继续称“owner-derived联合接口不存在”。

其固定eta备份计算reward+continuation。本分支全局折扣控制保留每个原子的(r,D,C,S')、物理费用及子风险etaD；稳定U头和CE值也属于不同坐标。直接把U头塞入固定eta CE continuation会混合目标。后续生产接线须选择明确profile并验证完整变换，不能由digest或同维数组替代。

风险滤波中nu(s)=E[exp(-eta C_past)1{S=s}|H]并非普通posterior。物理观测分母由普通belief b计算；倾斜质量的和不能当物理概率。参考rho另除q，恢复同history条件值还需likelihood。mass可由正齐次性从action排序提出，但报告完整目标仍须保留。有限反例的正确partition是1/2，丢失历史信息的压缩策略是9/16；这不是自然系统的hidden law已被学习。

已观察的计算折扣可通过可见时钟改写为根单位reward。未知joint law、encoder充分性、新内容误差、共享NN的受限策略类和实际媒体交付，仍须各自验证。新有限接口既不能忽略，也不能扩大成全模态系统已经完成。

## 本次实际读取范围与来源

全文读取joint_entropic 263行、owner_terminal_joint 272行、状态/阻塞稿、风险滤波理论/217行核心/实际结果、owner交付及工程交付、原crate实际报告。另定点读取learning-ledger production.rs的read_dataset_records，返回Vec<&LedgerRecord>；记录由owner借出，因此没有局部循环临时引用的新增生命周期错误。此定点读取不计为production.rs全文审计。

另分支状态页仍有早期queued文字，本页采用后续原件的54/55与新门queued。一次workflow列表URL形态被connector拒绝后，改用purpose-built commit-workflow只读工具获得新run；没有重发执行或修改权限。

- [joint_entropic](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/88e968f19ef0b35e3acd12ad4e4b4cd619624446/codex-rs/hepta-bellman-operator/src/joint_entropic.rs)，blob `c674248f084d67d5691dde8d0e8f4042ca377ee7`。
- [owner联合接口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/88e968f19ef0b35e3acd12ad4e4b4cd619624446/codex-rs/hepta-bellman-operator/src/owner_terminal_joint.rs)，blob `090af9af66f2bafd7bcc068251923d952a8b5457`。
- [原54/55实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/88e968f19ef0b35e3acd12ad4e4b4cd619624446/experiments/multimodal_output_portfolio/control/continuation_20261217/joint_crate_actions_v1/actual_50272875469/ACTUAL_RESULT_ZH.md)，blob `5f3a1abd0aad35c72835caa49ce4670cbc5c36a5`。
- [风险滤波理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/88e968f19ef0b35e3acd12ad4e4b4cd619624446/experiments/multimodal_output_portfolio/control/continuation_20261217/FINITE_RISK_WEIGHTED_FILTER_CONTROL_ZH.md)，blob `f1c8589028a296b8593b0430174042c6c0fb8d7c`。
- [风险滤波实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/88e968f19ef0b35e3acd12ad4e4b4cd619624446/experiments/multimodal_output_portfolio/control/continuation_20261217/fixed_eta_risk_filter/ACTUAL_RESULT_ZH.md)，blob `220a86e458b235891c1ee5a1036eb94d35f2e4ea`。
- [新owner工程门](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50287439796)，事件提交 `2cdf545726dc38f81e572c9be0cb5ba79e2f62af`、固定测试源 `bc450909458a68e53d38d0dfb5d0023eb1411456`。

本页校正当前审计理解，不覆盖其他线程的工作，不重复已有科学运行，不修改其接受判据。实际自然控制消费者、全局时钟/费用、有效误差与质量收益仍是后续集成事项。
