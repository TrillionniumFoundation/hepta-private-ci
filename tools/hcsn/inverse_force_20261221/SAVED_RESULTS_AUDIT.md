# v2 保存结果的独立审计

审计日期：2026-12-21，America/New_York。审计对象为同一 workspace CPU 上一次性执行的 v2 inverse-force 和 reverse-SGD 对照。完整结果归档 SHA-256 为 fb59a7aa13244c79c9b1281063090a52ff76f00eeae32cf9681a122eaca5d113。

**保存文件的一致性审计通过；inverse-force 没有接受任何候选，没有改变模型，也没有建立训练加速优势。** 24,032 项身份和算术核对未发现不一致，结果 ZIP 的 88 个文件逐字节核对。完整条目、源码身份、时间和限制见 [SAVED_RESULTS_AUDIT.json](SAVED_RESULTS_AUDIT.json)。

本审计没有运行原模型、forced law、优化器或原 solver，也没有重新编译。只读取保存的输入身份、logits、features、目标、部分充分统计量、参数与回执，独立验算其算术关系。原执行目录的文件哈希全部保持不变。

## 四个候选为什么没有进入回归

| scale | 首个失败样本 | time，零基 | cell，零基 | inverse-sigmoid target q |
|---|---:|---:|---:|---:|
| 1 | 17 | 64 | 7 | 1.000001530690337 |
| .5 | 17 | 68 | 7 | 1.0005778111653063 |
| .25 | 17 | 73 | 7 | 1.0002300007923228 |
| .125 | 793 | 77 | 6 | 1.000106877582451 |

四个记录的 desired boundary 和 velocity 仍在各自范围内，但 q 严格大于 1，因此有限 sigmoid drive 不可达。由保存的 desired boundary 与 velocity 恢复前一步边界，再计算 q，与失败记录一致。部分行数、retained forward 数和 phase 次数都吻合各失败位置。最小超限约 1.53e-6，不是末位舍入造成的 1+epsilon。

所有候选按冻结协议整项拒绝，第一轮结束即停止。**本轮回归候选数和 KKT 系统数均为 0**；没有 REGRESSION、candidate checkpoint 或 candidate free-fit 输出。先前的 KKT 静态审阅不能写成此次动态资格。最终 checkpoint 与最初 raw 全文件逐字节相同。

## 目标下降与自主模型结果分别核对

2,048 个保存的 feature displacement 坐标与固定头公式一致。四个 scale 共 1,024 个样本目标的 CE 都下降，且满足包含 +alpha*e^T*d 的浮点残差修正界。固定头目标的平均 CE 分别为 .7871912913464533、.8088271386846704、.8198288763415065、.8253759222804193；原 fit CE 为 .8309538351994306。这些是目标 features 的数值，未被不可达的自主 body 实现。

每条路线的全部 1,495 条 development 预测、合计 29,900 个 logits，均重新计算 CE 和 argmax；另核对 768 条保存的 fit 预测。保存的逐行 CE 与独立重算最大差 1.7764e-15。inverse 的保存 features 经冻结 head 重建 logits，最大差 3.5528e-15。

| 模型 | fit CE | fit correct / 256 | development CE | development correct / 1495 |
|---|---:|---:|---:|---:|
| raw；亦为最终 inverse | .8309538351994306 | 195 | .8831986418328498 | 1135 |
| 24 步 reverse-SGD | .8303602765773314 | 194 | .8825206903201480 | 1135 |

此次 raw development 的 CE 有保存的原生 logits 支持，已真正重算；不是沿用旧训练任务中仅有初值 summary 的证据。开发集曾被曝光，仍不能称为新的独立 test。

reverse 的 24 步全部 32 个原始坐标更新，共 768 个标量更新，逐位满足 after=before-.01*gradient；前后链和最终 checkpoint 逐位相等。固定 panel 的 768 个训练样本位置恰好是 256 样本三遍。两条路线的 134 个冻结参数、其中 90 个 head 参数均逐位不变。这里只核对保存梯度的更新算术，没有重新评价这些梯度。基线结果的 passed=true 是 counter 与冻结参数门，不是任务质量门。

## 工作量和完整时间

| 工作量口径 | inverse | reverse |
|---|---:|---:|
| omitted forward examples | 1751 | 2007 |
| retained forward examples | 52 | 768 |
| body VJP examples | 0 | 768 |
| 显式 forced whole-law attempts / completed steps | 4122 / 4122 | 0 / 0 |
| 显式 forced phase calls | 16499 | 0 |
| 最终 development 评估 | 1 | 1 |

一条 forced step 是完整 8-cell 的 law_step，不是一个 cell。forward examples 与内部律步属于不同单位，不能简单相加。inverse 的八次 worker 调用均返回 exit 0 和完整计数；所有被拒绝候选的已发生工作都进入合计。相同的缓存 raw fit 指标在多个 round/candidate 字段出现，没有重复计费。

| 本地执行阶段 | 完整子进程墙钟，秒 | CPU，秒 |
|---|---:|---:|
| 编译 inverse | 2.615963097 | 4.575245 |
| 编译 reverse | 3.346531824 | 6.404892 |
| inverse owner | 4.808201613 | 3.834425 |
| reverse executable | 5.549568622 | 5.074627 |
| 四阶段合计 | 16.320265156 | 19.889189 |

本地外层在最终 receipt 和 archive 写入之前计时为 16.548183291 秒。inverse 内部含结果写入的 owner 时间为 4.589263481 秒；reverse 为 5.375652674 秒，其中 SGD 训练段 1.282844498 秒。内外计时和分项没有倒置或重复相加；这些是原 executor 测量，本审计只核对其算术和范围，没有重新测时。

此前 desktop 上传超时，没有创建 remote runner 或启动远端训练。该失败仍保留 later-chunk 状态 unknown，也没有保存其完整耗时。因此包含失败上传及最终归档的全工作流时间仍为未知，不能填 0；累计 child RSS 又包含编译器，不能称为某个训练路线的独立峰值。

inverse 较短的 process elapsed 对应的是提前拒绝且零参数改变；reverse 完成了实际更新。查询预算、参数度量和最终 CE 均不同，不能据此宣称等质量提速。保存的 forced 完整状态轨迹不足以独立重演每一步 law；lower-state 和 feature-target 的 prefix error 保留为原执行报告，不冒充此次重新计算的状态轨迹。
