# PRED 原失败面板的冻结诊断切片

## 当前状态与最小问题

**源码与协议已冻结，Python 实际执行为 0。** 本稿规定可运行的旧样本诊断；它不是新的科学结果、holdout、拟合、生产准入或 HIA/native 资格。独立保存态核对器已经编写，但也尚未执行。实际环境断线时不另投 provider。

问题限定为：原 regime 候选在两个已知失败族中，观察预测与当前隐态评分为何可能不同方向？为后续判断补齐原先缺失的逐步联合状态，同时核对重放是否保留原终端决策和累计观察损失。诊断不改权重、候选、原十族门或选择参照。

固定选择原 completed panel 的 markov_iid 与 markov_high_hazard。每族 128 个完整符号镜像对、256 条旧记录，两族共 512 条、256 个配对单位；每条 64 个原观察，共 32,768 步。选择依据是本次重放前已经公开的两项失败，不是独立验证集。不能从这里外推全部十族或人口层面的改善。

## 原字节与输入边界

原归档 HCSN_Regime_Panel_Completed_20261231.zip 为 670,011 字节，SHA256 为 d3fae97045993bf4b274ae2d5de81f954fd51cc78360ac10668b1f41d8c340c2。读取器核整个归档、六成员、原 manifest、原 PROTOCOL 与 RECORDS 哈希；再从全部 2,560 行重导原 INPUTS 字节哈希，检查固定顺序和镜像身份。只选择原索引 256:512 与 1024:1280。不得生成新 seed、重新生成隐藏路径或按结果删行。

唯一重放的 actor 是原 regime NPZ。固定 9e729709548e47714dac2fb6bd0cd24b0893f2f8 中 research/hcsn_rsi_continuation_20261231/regime_freeze/regime_rho_1_128.npz 的 2,682 个字节已只读取得，Git blob 为 3492a3d56d85ea72d1cbe8b14063ac78d0ada7fa，SHA256 为 e4ec15b17cbf6d7bcb3faf75b98c696e8ce8c916ed06bd8762e12d278f21c4fd。

原 model identity 为 ee218ed3b6e446a3fbe01cb81e78d32b629785e012e0adfe596476fa07055630；原 runtime identity 为 f1b54ab0345706c54a24475c4f2d20455d913887754a55edbe886bb1fe174768。两份原 model.py 按原摘要复制到隔离导入目录，内容不变；只增加明确的空 package 标记，不导入原生成器、compiler、controller 或历史 HCSN 运行器。

base 原容器没有用于本切片。base 与 HCSN fast 只引用面板已经保存的终端 score、正确性和累计观察 NLL；不把重造容器、派生输入或新运行称为原 baseline。HCSN score 没有被擅自转成隐态概率。

## 时点和完整联合状态

对每条记录保留初态及每次观察后的完整 F64 log_joint 和其 joint 投影，共 65 个状态。状态轴 t 对应已经消费 t 个观察；forecast[t] 在第 t 个零基观察之前取值，outputs[t] 与状态 t+1 对应。末端不增加一次 hazard 或静默状态转移。

原 actor 的方法只接收一个观察符号及自己的状态。family、seed、mirror、终端 label、真实 p/h 和未来观察不传给这些方法。完整输入标识和标签由外部评分器保留；这是本冻结程序的数据流合同，不是进程级内存隔离证明。

对 cursor > 0，设 J(m,+/-) 是原联合状态，w_m 是该假设总质量，mu_bar 是当前隐符号均值，gamma_m=(2p_m-1)(1-2h_m)。记录以下分解：

2 P(Y_next=+ | history)-1
= [(1-rho) E_w gamma + rho E_pi gamma] mu_bar
  + (1-rho) Cov_w(gamma, mu).

p/h、rho 和 pi 均从原 NPZ 字段读取。首观察没有 latent/hypothesis 推进，因此单列 gamma=2p-1、effective_rho=0。完整联合状态允许复算条件隐态和假设质量；分解本身不证明某个协方差项造成错误，也不支持把真实相关性强制置零。

这是概率语义恒等式及 F64 实现核对。分解残差的冻结绝对门为 1e-12，不称每个位精确或连续时间误差证明。

## 已知律 oracle 的权限和精确递推

诊断 oracle 获得相应族的真实参数 p=4/5，h=1/8 或 1/4。它获得的是 actor 没有的参数信息，不能作为部署候选、事后调参器或新的主参照。它仍不读 seed、mirror、label、真实隐态或未来观察。

由于完整镜像面板对观察者隐藏初始符号，oracle 的初始正号先验取 1/2；它不利用未镜像生成器固定为正的私有初态。令 q 为上一步正隐态后验。首观察前 q_prior=q；以后 q_prior=h+(1-2h)q。预测下一正观察的概率为 a=(1-p)+(2p-1)q_prior。观察正号后 q'=p*q_prior/a；观察负号后 q'=(1-p)*q_prior/(1-a)。

主实现使用 Fraction 的标量形式；保存态核对器独立使用正负两质量的形式。两者不调用原 actor 或 compiler。若约分前旧分母为 d，保守地每步新分母不超过 40d；64 步从 1/2 起小于 2*40^64，低于 342 bits。程序另设 1,024 bits 的拒绝界，不四舍五入；浮点投影和精确终端分子/分母同时保存。

## 能评分与不能评分的内容

原文件只有末端 latent label，因此：

- 每步只计算观察前 forecast 对实际观察的 log-loss 和 Brier score。
- latent log-loss、Brier 与分类正确性只在真实保存的终点计算。
- 没有逐步 latent score、隐藏路径重建或伪造标签。
- latent log-loss 从完整 log_joint 稳定求和，避免先把极小概率舍入成 0 再取 log。
- 原 signed-score 决策必须与保存结果相同，包含原先 score=0 时的负号规则。

按族保留全部 128 个镜像对差分及描述均值，记录 regime 与 oracle 的 proper-score 差，和 regime 相对保存 base/HCSN fast 的观察 NLL、末端准确率差。镜像成员不作为独立样本计数。这里不计算新的总体置信资格，不删除原失败，不改原十族 gate。

即使 oracle 在这些旧样本上改善，也只支持继续研究已知律错设或联合校准；它不能单独证明因果归因。若 oracle 没有改善，或预测/隐态指标仍不同向，应保留阴性结果。任何修复候选都需要另行冻结，不能用本切片的结果回调原字段。

## 二进制形状与容量证明

所有数组为 little-endian F64 的 .npy，不使用 object/pickle。

| 数组 | 固定形状 | 数据字节 |
| --- | --- | ---: |
| log_joint | 512 × 65 × 12 × 2 | 6,389,760 |
| joint | 512 × 65 × 12 × 2 | 6,389,760 |
| forecast_plus | 512 × 64 | 262,144 |
| outputs | 512 × 64 × 2 | 524,288 |
| decomposition | 512 × 64 × 10 | 2,621,440 |
| oracle_posterior_plus | 512 × 65 | 266,240 |
| oracle_forecast_plus | 512 × 64 | 262,144 |
| 合计 | 7 个数组 | **16,715,776** |

每个 NPY header 实际必须不超过 256 字节，因此数组文件合计上界 16,717,568 字节。所有其他原件合计严格限制 8 MiB，故封包前上界 25,106,176 字节。使用一次 ZIP_STORED，保守再留 16 KiB 归档元数据和 8 KiB 终态，上界 50,236,928 字节，小于总限额 64 MiB。执行中每八条记录 flush 数组并检查配额；不承诺进程被强杀时最后未 flush 的部分完整。

已读 Library 原归档不整体复制到公开新包。新包只含这次选择的原合成记录、原公开权重/源码、诊断轨迹及回执，不执行或重新发布归档中的 controller。

## 全部过滤成本与有界执行

完整成功时，原 actor 有 1 次权重 load、512 次 initial、32,768 次 forecast、32,768 次 step 和 32,768 次 outputs。按原冻结源码，每次 forecast/step 各执行一次 message，总 65,536 次是源码推导的内部调用数，不能称独立计时的硬件指令数。

主 exact oracle 有 32,768 次 forecast 和 update。保存态核对器另外有 1 次原始权重 decode、32,768 次独立概率域 reference step 和 32,768 次独立 Fraction oracle update；这些是新增诊断计算，单独列账。核对器不导入 actor。实际入口计数包含失败的已进入调用，部分失败计数也保留。

上限为该进程 CPU 180 秒、main 窗口 wall 240 秒、输出总量 64 MiB。main 窗口包含 NumPy/原模型加载、重放、保存态核对和归档回读；脚本解析及 main 前 stdlib 导入、最终回执/stdout 在窗口外。记录 CPU 窗口差值，不把 RUSAGE_SELF 累计量误称窗口成本。实际耗时须等真实执行，当前没有估作结果。

不复投 provider，不以更小子集重试来掩盖超预算；如失败，保留全部已有文件和 FAILURE.json。输出目录必须全新，不对未明旧任务续写。模型和 gate 的重放偏差门在执行前固定：原终端 score 1e-12、累计观察 NLL 1e-10、完整 joint/预测/读出/分解 1e-12；原终端符号决策必须一致。独立浮点 reference 在距零不超过 1e-12 时单独记录符号不确定，不能以它覆盖原实际决策。

## 恢复后唯一执行命令

先将本协议、三份新源码和两份原 model.py 按各自 SHA 写到一个完整根目录，并取得原 ZIP 与原 NPZ。以下环境变量由真实路径填写，不代表已执行：

~~~bash
timeout --signal=TERM 245s python -B \
  tools/hcsn/pred_old_panel_diagnostic_20261231/replay.py \
  --root . \
  --archive "$HEPTA_PANEL_ZIP" \
  --weights research/hcsn_rsi_continuation_20261231/regime_freeze/regime_rho_1_128.npz \
  --protocol research/cell_system_review_20261231/pred_old_panel_diagnostic/PROTOCOL.json \
  --protocol-sha256 119ec91fd7e8a3a50dc43cece1c38540b344933fc785f61ef9ca04eb5d7ffad5 \
  --output "$HEPTA_PRED_DIAGNOSTIC_OUT"
~~~

运行前需要原源码/协议身份审阅通过及实际 Python 执行器可用。现有 authored 状态不会通过换用 V8、纸面计算、未知远端任务或伪造回执升级为执行资格。

## R1 记录与运行边界修订

R0 的三个源码及协议原字节保留。R1 只在导入本地 contract 之前禁用 bytecode；保存态核对器新增 cursor=64、原终端 label、无逐步 latent truth 标记及 base/HCSN fast 全部原保存字段和值类型的核对；写完成功回执后、取消 alarm 前再次检查原 wall 截止。数据、oracle、容忍度、调用预算和原十族门均未改变。

若末次截止检查失败，程序仍保留先前写出的成功意向回执与随后 FAILURE.json；只有真实外层进程 exit 0、没有失败回执且完整原件一致，才能认定这一次实际执行成功。单独一份内层 success JSON 不足以证明最终成功。
