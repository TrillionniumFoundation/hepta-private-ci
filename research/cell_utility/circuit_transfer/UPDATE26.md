# 2026-12-26 10:12 UTC 两仓增量与偏置恢复核对

[前一节](UPDATE25.md) · [增量树](main26.json) · [上游提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/da9e4800954dba524804a4e5ad93ca60c29af66e) · [独立检查](wsp26_review.py) · [分数包络](wsp26_review.json) · [测试](test_wsp26_review.py)

Hepta 主线新增 52 项、改动 2 项，都在 research。重建后为 20,263 个非目录路径，根树 2360c7f27a87ae5201c9249144898092b43b6f37。53 项发布清单逐项匹配本次提交的对象。Chain 主线仍为 660e56ddb933c9a30740599d86ea932d07dc6f5e。两仓的研究工作继续保留在各自独立分支。

### 已获得的证据

[原生偏置往返](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da9e4800954dba524804a4e5ad93ca60c29af66e/research/wsp_continuation_20261225_3b67/native_bias3_owned_roundtrip_context_recovery_v3/public_actual_q1/RESULTS.zh.md)保留了过期上下文在执行前被拒的原记录。新的上游执行包含两个保护检查和两次正式原生计算，前向和逆向状态均为 0。32 字节候选标识与第 24 节选点、第 25 节留出一致。逆向结果标识与原始 32 字节父值一致。收尾无未完成调用和活动租约。179 个原生证据文件由 66 个复用和 113 个新传回组成。两次调用使用各自的缓冲区，不能据此证明同一常驻分配的热更新。工作区生产 checkpoint 写入为零。

[独立根分布](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da9e4800954dba524804a4e5ad93ca60c29af66e/research/wsp_continuation_20261225_3b67/e6_selected_actor_distribution_local_event_v2/public_actual_q1/README.zh.md)使用先前保存的 1,386 行完整 Actor 动作，其中 160 行动作变化。128 个训练世界各传播一次，上游报告全部联合分布与事件法严格相等。没有新模型前向。公开点的平均回报 0.22142015、风险 1.19764929、调用数 5.30880790、目标 −0.13108025 均按精确分数与第 24 节第 160 区间相等。动作变化行数和区间编号含义不同。

### 离散风险的阈值质量

损失严格超过阈值 η 的概率为 p，达到或超过的概率为 h，尾部比例 α=1/20。核验 p≤α≤h，再取阈值点的 (α−p)/(h−p) 作为所需比例。风险为 η + E[(损失−η)₊]/α。固定候选的 η 约为 1.17。

| 量 | 公开值复算 |
|---|---:|
| 严格超过阈值 p | 0.03596731 |
| 含等号 h | 0.05122198 |
| 需要的阈值点概率质量 | 0.01403269 |
| 阈值点应纳入的比例 | 91.9895% |
| 若按全部达到或超过求条件平均，风险偏差 | −0.00065961 |
| 若只按严格超过求条件平均，风险偏差 | +0.01078741 |

复算只读取已发布的精确分数、计数、协议和摘要。没有读取私有原始世界与检查点，没有独立重放全部分布或 HIA 执行。此处将两种常见的条件平均误差列为敏感性结果，上游记录本身使用了正确的尾部计算。

### 仍未获得的证据

[新留出归档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da9e4800954dba524804a4e5ad93ca60c29af66e/research/wsp_continuation_20261225_3b67/e6_fresh_holdout_archive_prepare_v1/public_q1/RESULTS.zh.md)记录 8,382 份载荷，共 47,491,569 字节。加清单为 8,383 项。原始科学结果与第 25 节相同，未新增熵、科学调用或通过判定。当前仍缺正向独立质量确认和真实宿主采用证据。

[并行 Hepta 路由](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/44a3e3cc33967570a1fcbce57257ea011b5c06e4/research/cell_utility/neuro_joint/relay/direct_flight_socket/PROOF.md)给出同日按观测变化传递的条件，预测不能压制新证据。[重复决策](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8565bac8733dec983bebd2f80190105d1f7db567/research/cell_utility/neuro_joint/student_teacher_roc/DEPENDENCE.md)研究最大相关情形下的启用边界。[Chain 并行检查点](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/77eb162997a4bb382cfebaa4d63d288c9739030b/qualification/trajectory-useful-learning/public_step.md)报告单个诚实持久化权威下，两个进程的竞争、丢失响应和恢复均做了合成测试。该研究明确没有覆盖本地日志变化后、对外保存前的失效窗口。这些是并行提交的结论，不替代多独立控制方的实测。

令 WS、W25 和 OLDWS 分别指向上述第 26、25、24 节固定提交的 research/wsp_continuation_20261225_3b67 目录。

~~~sh
python3 -B -m unittest test_wsp26_review
python3 -B wsp26_review.py "$WS" "$W25" "$OLDWS" | cmp - wsp26_review.json
~~~
