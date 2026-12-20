# Fresh 校准实验：正式结果独立复核

## 核心结论

**工件与算术复核 PASS；Coupled8 的新任务学习质量 blocker 仍开放。** 独立校准确实使 Coupled8 的总体概率分数优于 uniform，但旧任务收益掩盖了新任务平均 NLL 与 Brier 仍差于 uniform 的事实。所有方法获得同一合法校准后，Coupled8 相对 Independent36 在 7/8 seed 更差，相对普通 replay logistic 在 8/8 seed 更差。不能据此关闭细胞耦合的有效性或优势问题。

独立 reader 没有 import 实验 runner/core，没有选择 alpha、改训练超参数、换 seed 或生成新确认数据。24 个 case 全部保留，统计单位为 8 个 seed。独立 GRU、proper scores、ECE、seal、clock、原选择和实际 owner 记录均核对通过，最大数值差为 **7.105427357601002e−15**。第一次 review 执行即通过，stderr 为空；原始 stdout/stderr、argv、起止时间与该次复核源码快照保存在 `attempts/1/`，没有被隐藏的复核失败或数据重跑。

## 1. Proper scores 与普通对照

| Arm | Raw NLL ↓ | 校准后 NLL ↓ | 校准后 Brier ↓ | 校准后 Accuracy ↑ | 校准后 ECE ↓ |
|---|---:|---:|---:|---:|---:|
| Frozen | 1.347014171 | 0.678436777 | 0.242903022 | 55.973% | 0.029040 |
| Independent8 | 1.177705075 | 0.669393457 | 0.238922546 | 58.040% | 0.033558 |
| Independent36 | 1.157476314 | 0.665722983 | 0.237135464 | 59.131% | 0.032135 |
| Coupled8 | 1.088037233 | 0.669923422 | 0.238810947 | 57.861% | 0.038163 |
| Replay logistic | 0.569332524 | 0.569302147 | 0.194336885 | 70.068% | 0.047072 |
| Uniform | 0.693147181 | 0.693147181 | 0.250000000 | 48.193% | 0.018717 |

Brier 使用 binary mean((p1−y)²) 约定。Accuracy 按 margin>0 选择类别 1，零 margin 选择类别 0；uniform 的 48.193% 是本组标签中类别 0 的比例，并非随机解平局的理论 50%。ECE 使用 10 个等宽 confidence bins，先在每个 seed 内合并 768 行，再对 8 seed 等权平均。

| 预先声明比较（NLL 差，负为前者较好） | 独立复算均值 | 改善 / 更差 / 持平 seed |
|---|---:|---:|
| 校准 Coupled8 − Uniform | -0.023223758570 | 8 / 0 / 0 |
| Raw Coupled8 − Uniform | +0.394890052166 | 0 / 8 / 0 |
| 校准 Logistic − Uniform | -0.123845033969 | 8 / 0 / 0 |
| 校准 Coupled8 − 校准 Logistic | +0.100621275399 | 0 / 8 / 0 |
| 校准 Coupled8 − 校准 Independent36 | +0.004200439006 | 1 / 7 / 0 |

这组结果支持“统一校准后，原 raw NLL 的相对优势消失并逆转”。它与 logit 尺度失配的解释一致，但不单独证明尺度失配是全部因果来源。普通 logistic 的 raw NLL 已是 0.569332524，校准后仅轻微改变；其结果并非主要依靠校准器挽救。

ECE 也不能代替 proper scores：uniform 的 ECE 最低，却无条件判别信息；logistic 的 ECE 略高于部分复杂模型，但 NLL、Brier 和 accuracy 明显更好。

## 2. 新任务质量仍未通过

| 校准后的 Arm | 旧任务 NLL | 新任务 NLL | 旧任务 Brier | 新任务 Brier |
|---|---:|---:|---:|---:|
| Frozen | 0.645819767 | 0.711053787 | 0.227389546 | 0.258416498 |
| Independent8 | 0.640972612 | 0.697814303 | 0.225508194 | 0.252336899 |
| Independent36 | 0.645177033 | 0.686268933 | 0.227482108 | 0.246788820 |
| Coupled8 | 0.643401707 | 0.696445137 | 0.226321299 | 0.251300594 |
| Replay logistic | 0.544629340 | 0.593974953 | 0.184058659 | 0.204615110 |
| Uniform | 0.693147181 | 0.693147181 | 0.250000000 | 0.250000000 |

**Coupled8 新任务 NLL = 0.6964451367743236，比 uniform 高 0.0032979562143783；Brier = 0.2513005935655136，比 0.25 高 0.0013005935655136。** 新任务的 8 个 seed 中只有 3 个 NLL 优于 uniform，5 个更差。新任务 accuracy 为 53.353%，ECE 为 0.053381；有一些分类方向信息，不等于概率预测已满足门槛。

新任务 Gaussian NLL=0.7048398264、Brier=0.2552806256；shifted-Laplace NLL=0.6880504471、Brier=0.2473205616。失效发生在已经用于 calibration 的 Gaussian family 对应新确认样本上，不能归结为仅在外部分布变化时失败。两个 family 等权后，新任务仍不及 uniform。

| Seed | 校准 Coupled8 总体 NLL | 相对 Uniform | 相对校准 Independent36 | Coupled8 新任务 NLL |
|---|---:|---:|---:|---:|
| 2026122081 | 0.670400488 | -0.022746693 | +0.004732468 | 0.686382102 |
| 2026122082 | 0.682771291 | -0.010375889 | +0.002126605 | 0.704381667 |
| 2026122083 | 0.653482080 | -0.039665100 | +0.000079203 | 0.706643886 |
| 2026122084 | 0.660302935 | -0.032844245 | +0.018330856 | 0.661913974 |
| 2026122085 | 0.681065707 | -0.012081474 | +0.004477309 | 0.693724571 |
| 2026122086 | 0.649242525 | -0.043904655 | +0.005440949 | 0.723204621 |
| 2026122087 | 0.680892342 | -0.012254839 | -0.002187841 | 0.688776177 |
| 2026122088 | 0.681230007 | -0.011917173 | +0.000603963 | 0.706534095 |

## 3. Gaussian 与 shifted-Laplace 分项

| 校准后的 Arm | Gaussian NLL | Laplace NLL | Gaussian Brier | Laplace Brier |
|---|---:|---:|---:|---:|
| Frozen | 0.683878653 | 0.672994901 | 0.245324869 | 0.240481176 |
| Independent8 | 0.676605330 | 0.662181584 | 0.242173412 | 0.235671680 |
| Independent36 | 0.672619661 | 0.658826305 | 0.240174740 | 0.234096188 |
| Coupled8 | 0.674104458 | 0.665742385 | 0.240677219 | 0.236944674 |
| Replay logistic | 0.583006788 | 0.555597505 | 0.199631168 | 0.189042602 |

这些 family 均值仍同时包含旧与新任务，不能用它们替代上节的新任务分解。所有 raw/calibrated 分项及 error、ECE 均保存在 `INDEPENDENT_REVIEW.json`；各分组的每 seed proper scores 在 `DIAGNOSTIC_SUMMARY.json`。

## 4. Alpha 与实际回退

| Arm | α 最小值 | α 中位数 | α 最大值 | α=0 case | α=1 case |
|---|---:|---:|---:|---:|---:|
| Frozen | 0.000000 | 0.105754 | 0.261746 | 2 | 0 |
| Independent8 | 0.009795 | 0.158736 | 0.427849 | 0 | 0 |
| Independent36 | 0.018972 | 0.145405 | 0.518916 | 0 | 0 |
| Coupled8 | 0.000000 | 0.156841 | 0.649686 | 1 | 0 |
| Replay logistic | 0.768176 | 1.000000 | 1.000000 | 0 | 21 |

120 个 calibration receipts 全部使用已封存共同 calibration 标签；独立核对其 5,521 次导数查询、399 次候选 BCE 查询及最终选择，没有对 confirmation 重拟合 alpha。Coupled8 的 α 中位数约 0.157，Frozen 约 0.106；原 logits 大多需要显著收缩。Coupled8 有 1/24 case、Frozen 有 2/24 case 真正退回 uniform，全部保留。Logistic 有 21/24 case 选择 α=1。

alpha>0 在精确算术中保持分类方向；alpha=0 触发统一 class0 平局规则。因此校准并未创造新的判别特征，少数回退也可以降低实际 accuracy。

原四组合与 SQLite 采纳同时核对：Independent8 为 HOLD 4、single 9、group 11；Independent36 为 6、8、10；Coupled8 为 5、9、10。72 个原 owner 数据库的 10,440 个 committed intent、5,808 个消费记录与所选 mask 一致。校准 profile 和普通 logistic 没有新的 owner adoption qualification。

## 5. 独立 GD 与完整成本

24 个 ordinary linear checkpoint 均从原已生成 warmup64+train24 重新构造 26 维特征，在独立代码中从 beta=0 重演固定的 256 次 GD。最终 beta 最大误差 **1.1102230246251565e−16**，257 个目标值的最大误差 **3.3306690738754696e−16**。这是期望轨迹的独立重演，不是声称直接观察到原执行中未保存的中间 beta。最终梯度范数平方为 2.64e−12 至 1.34e−10。

| 阶段 | 实际声明范围内 dense MAC | 内部 wall 秒 | 全进程 CPU 秒 | 外部 subprocess wall 秒 |
|---|---:|---:|---:|---:|
| fit | 406,950,624 | 110.421305811 | 64.538708100 | 111.350506531 |
| calibration | 16,318,592 | 7.460682001 | 6.216210301 | 9.126386861 |
| confirmation | 31,223,808 | 14.156217335 | 12.410341607 | 15.289092890 |

三阶段实际 dense MAC 总和为 **454,493,024**。`raw_coupled8_training_reserved_dense_mac=15,629,184` 是预留账目，已经从执行量求和中排除，不能再加一次。

线性 replay 的 256 主更新为 1,171,456 MAC/case，加入最后一次 objective/gradient、L2 范数及末梯度范数后为 **1,182,740 MAC/case**，24 case 合计 **28,385,760**。其主更新训练行访问为 **540,672**（88×256×24），其中包含历史样本反复访问。

Calibration forward 独立计为 15,611,904 MAC，归一化导数 dot 为 706,688，合计 16,318,592。Confirmation forward 为 31,223,808，含普通线性和四种 raw 模型；calibrated margin 复用 raw forward 后乘 alpha，并未再运行模型或填充无效预算。所有标量/调用/行访问/文件验证计数原样保留在 `recorded_costs`，不将其伪装为全硬件 FLOP 或能源。

完整验证了 **1,013 个结果工件、51,742,268 字节**，包括 96 个 per-case seal 目录。内部 stage 计时涵盖验证和恢复，排除 Python 启动/import 与最终外层 JSON 写盘；外部 subprocess wall 则保留了完整命令跨度。两个 fit worker 的局部 process CPU 区间会重叠，不应求和当总 CPU。

## 6. Pin、协议与冷恢复证据

- Candidate pin：`97a059ee159afef551a06a5b971429ccc0aefae9b13117ebed12410732c0c532`。
- Calibration pin：`2339bae86f79728b005a6e55c945cdc08053fdf827f9875a5ee2a3b4016363e1`。
- Result pin：`fff06b166e973bebc594bddd6b428fe0a7851d324d7f8b6ce9c1e89a86b22bf6`。
- 冻结输入 protocol SHA：`9306f6956a4682a0fd26c1fd76e6c47990c9e09a299ab89470554d300b3e50ee`。
- 运行序列化 PROTOCOL SHA：`beb480d3c6f9b84543fa77b68ea554079b2c931dab84320b77df7b46ca4e3daa`。

两份协议的解析对象完全一致；不同 JSON 序列化导致不同字节哈希，RESULT 正确绑定运行版。104 个 frozen 文件及外部 manifest pin 已全量核验，源发布提交为 `dedf995011fde4871229014bbd20d1890e40f1be`。

外部记录的 UTC 顺序已核对：fit 完成→candidate 外部 pin→calibrate 完成→calibration 外部 pin→confirm。三次都是独立 `subprocess.run` argv 和成功 exit，并恢复完整 168 个 raw pair 与 24 个 linear model 后才开放该阶段标签。内部三次 PID 都为 6；这是隔离执行下可复用的编号，不用 PID 数值不同证明冷启动，也不把跨执行环境的 monotonic clock 当统一时间轴。

## 7. 对方法与架构的含义

本轮关闭的是特定的证据链和实现检查：独立 calibration、真实 uniform、可见完整序列的普通对照、封存后确认、可重算的输入/预测/GD/成本。**新任务质量、Coupled8 相对普通学习方法的优势，以及校准 profile 的生产 owner 接入仍未闭合。**

普通 logistic 拥有历史 replay，约 1.18M 主训练路径 MAC/case 也高于约 0.65M 的原候选训练，因此不能说它是同成本、同历史访问控制。它仍是必要的普通强对照；统一校准的 Independent36 才保留原先近似候选 MAC 对齐的比较，而该比较已经对 Coupled8 不利。

生成器的 teacher logit 对公开 6×2 数值历史是线性的，26 维 context-logistic 属于其函数族。它的优势限定于这个有限基准，不能推广成 GRU 普遍无用。相反，本轮说明在声称更强细胞范式之前，应先把概率尺度、强普通对照、新任务分项与真实信息/成本条件纳入评价。

后续研究不得在这些确认标签上再调 alpha、L2、特征或 seed；若提出新的学习/保留机制，应重新冻结假设和 fresh 确认。当前结果没有显著性、一般任务优势、长期持续学习或 RSI 的结论。

