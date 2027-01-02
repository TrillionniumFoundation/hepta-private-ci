# 九根实际资格：独立只读读出

结论：实际资格通过。源冻结 4b4055df1c4e3f697646cb27fe92b66e14162153aa86ba934d3ac6126f3c202e，source_generation 10994071727236ddb1d0ef4636a478e01dbb3b9d8d04177e9b47a272037c5376。根代理报告唯一 H 作业 1a2d48c0189-5600-3f48，exit 0；本独审直接读取该作业收回的 CASE0–3、RESULT 和 RUN_RECEIPT，不重新运行科学。

完整 ZIP 48,924 bytes，SHA256 b065256bf65b5dfb75e3367d347892e724fd20c7b88c12b011e83baab50c78ba。四个 CASE 的字节/hash 与 RESULT 的 artifact pins 独立相符。

| 案例 | 可行 N | 选择 | 新setup ticks | scan setup ticks | 完整NDU净增益 |
|---|---:|---|---:|---:|---:|
| bear/full | 10 | image1_video4 | 1302547 | 1322923 | 1.997837835900603e−6 |
| blackswan/full | 10 | image1_video4 | 1302547 | 1322923 | 1.997836772623177e−6 |
| bear/A2 cap | 6 | image1_video2 | 1302547 | 1313867 | 1.111024022757605e−6 |
| bear/zero cap | 1 | image0_video0 | 1302547 | 1302547 | 0 |

表只显示有限位数，原件完整 Decimal 字符串保留。四项所选 generation 值与旧 R4 对应值精确 Decimal 相等；独立读出重算净差与全部精确有理上下界，均通过，没有新增逆根或 H 求值。

两条 full query 同属 cell0，支持分别10/11，不能称跨cell数值实验。120项为20个支持train capture×6预算端点的离线反事实有理检查，**不是120次实际owner查询**。独立重新核对其500条 margin 的 Fraction 恒等式及正号；scooter-gray 所在singleton cell自排除后明确拒绝，未伪称21个train query全部支持。

实际工作为36个fast根＋2个缩预算比较根=38根，共10754次inverse residual evaluation；另36次Decimal110诊断H。四个objective/gain/tolerance/owner-capability变异均被拒绝。原字段 original_R4_roots_reexecuted=false 只指**旧全目录scan未重跑**；四个fast确实各自重求所选八根及setup。旧full外层值被复用，两个缩预算比较外层根单独计入资格工作。

保存的110位诊断最大残差约1.033e−84，低于1e−65资格阈值；这不是directed-rounding interval证明。本独审未重算这些H残差。

RUN_RECEIPT记录一CPU affinity、cpu.max=100000/100000、512MiB memory.max及AS，单进程runpy，一次science dispatch，无自动重试。科学段1.6044387649890268秒，wrapper至收据1.6230585379962577秒；RESULT内部资格1.5663751670072088秒。各时间范围不同，不合并成未观测的外部全生命周期。

收益来自原价格下的标量求解工作费减少，**不是输出质量改善**。无新神经调用、无权重更新，未测真实条件校准、generated-output feedback或新schema的owner集成。各 CASE 仍为 owner_commit_eligible=false、production_adoption=false。


复核文件：[原始公开证据包](ACTUAL_PUBLIC_EVIDENCE.zip)、[逐成员清单](PUBLIC_EVIDENCE_MANIFEST.json)、[资格与执行器静审](../content_conditional_control_20270101/theory/DOMINANCE_QUALIFICATION_REVIEW_ZH.md)。
