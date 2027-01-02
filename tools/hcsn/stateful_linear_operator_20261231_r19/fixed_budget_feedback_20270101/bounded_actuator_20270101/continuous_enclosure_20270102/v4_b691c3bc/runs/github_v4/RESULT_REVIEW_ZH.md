# 连续有界反馈 V4：完整原件与独立回读

## 已闭合的具体问题

本次固定单 cell、全观测、单事件窗口：T=0.75≤h=1，起点0.6，beta=0.2，D=0.5，lambda=0.8，事件费用c=0.1，执行器U=1。沿用原 stage-held、空间线性插值的反馈，dual=1.2，风险门epsilon=0.35。未重解PDE、重拟合dual或补采轨迹。V4只重排精确有理数运算，并保持原120秒面板CPU上限。

真实 GitHub Actions run [53264046943](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53264046943)，源码commit `1eec29478941f142584031e5fde697aeed10728f`、science binding `b691c3bc80652e237875df76afdc7bd973a71c0a`。辅助1474/1474项、8487次精确标量比较通过；完整面板2584/2584格、34时间片、176初值迹格和11511项C1连接检查完成。原件32项合计2,243,350 B，全量保留在本目录。

| 连续量 | 严格下界（小数展示） | 严格上界（小数展示） |
|---|---:|---:|
| 首达风险q | 0.2766203919635275 | 0.3243182328966097 |
| 停止前能量 | 0.09588464365245995 | 0.1302515896038318 |
| 原目标J=cq+E | 0.1235466828488127 | 0.1626834128934927 |

判定使用PANEL_RESULT.json中的精确有理数，不使用表中四舍五入值。风险上界比原epsilon低0.02568176710339032。惩罚最优值下界0.4846420957067138；该反馈惩罚费用上界0.5215542777063853；惩罚次优差上界0.03691218199967156。机会约束原目标最优值下界0.06464209570671381，当前可行反馈的对应差上界0.0980413171867789。

## 为什么这次结果可以采用

独立 root 回读完成8285项检查，核对32原件的大小、SHA256及Git blob，17块的连续索引、全部2584格的精确有理数几何、176初值迹格、34时间片和最终区间聚合公式。对V3已保存的前1368格，九块解压后JSON字节与V4逐字相同；gzip压缩字节不同不影响其数学内容。V3的CPU超限及原件保留为原失败记录。

ROOT_READBACK_SUMMARY.json列明范围，ROOT_READBACK_CHECKS.json.gz保存全部检查，verify_v4_originals.py保存复核源码。本次回读没有再次执行完整多项式包络或模型调用，不能把重复算术检查称为另一套独立控制求解器。

原执行的累计子进程CPU32.993725秒，wrapper墙时33.120727655秒，其中完整面板墙时32.181648767秒。CPU120秒门没有提高。输入及源码12文件和binding在执行前后均校验不变。CI_ENVIRONMENT.json是执行前环境快照，其full_panel_executed=false不是最终结果；PANEL_PARTIAL/PROGRESS同样保留过程状态，最终完成以PANEL_RESULT及CI_RUN_RECEIPT为准。

## 对建模决策的含义

这次闭合的是固定连续有界反馈的严格可行性，以及该反馈的保守费用区间。它支持继续使用受限Hamiltonian/BSDE接口评估执行器约束；没有证明任意耦合FBSDE都有解析解，也没有证明全HCSN重构能全面提升能力。

原细网格上的同风险Newton增益约0.032%仍小于当前连续费用误差宽度；matched_risk_newton_gain_verified继续为false。真实NDU总成本、多个reset周期、多cell共享资源、部分观测和端侧执行仍需各自原合同与完整原件。

## 云路由与原件归属

已优先尝试HeptaRuntime Colab：request hcsn-ee51-continuous-v4-20270102-a完成allocation/bind，但submit_local返回SCIENCE_ROUTE_UNAVAILABLE，原profile任务ledger确认科学任务未提交。collect释放被FOREIGN_OR_BUSY_KERNEL保护拒绝；没有强制解除或声称资源已释放。Kaggle三个既有账户本次评估均401，未分配。随后在保持science source/input/threshold及CPU门的前提下使用明确命名的GitHub CI包装器完成同一面板。

Colab的未提交/待清理状态与本CI成功分别记录。CI原件不冒充Colab原件，旧unknown请求不会因新任务成功而关闭。
