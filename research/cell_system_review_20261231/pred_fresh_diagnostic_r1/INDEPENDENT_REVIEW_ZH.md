# PRED 新固定 seed 联合状态诊断 R1：独立静态审查

## 审查结论与身份

在下列冻结 R1 的数学、源码数据流、调用计数和保存边界内，未发现必须先修复的阻断。本审查没有导入候选 actor、生成任何观察、执行过滤或启动科学作业；它不是该诊断的运行通过记录。外层运行环境、完整原输出及真实终态仍须由后续唯一执行证明。

协议为 7,019 字节，SHA-256 `628824151919f01b9f16e11af384ee6ed08733abc9f8a2ed781179ecb9feef48`。完整 SOURCE_PACKET 为 63,698 字节，SHA-256 `b094af20113e1bdd97dcb31b9c26cd9ecd2767e5744e59ceaefb95c93f92e13e`。逐字阅读三件新代码及两个原运行时：

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| diagnostic_contract.py | 5,079 | 07c8a34ec2b715e8b3947b45e7742f2e6c8f00a9631787fe6baef2d682dab692 |
| run_diagnostic.py | 13,954 | b90205b62c87276245695e3e95cb0663bf8d0631eb1ca4670745be4ce9d1417c |
| verify_diagnostic.py | 8,755 | 5d9957630604fb360c58fc301f54c1b28b5d0de410e69e8def4c3bc79b704842 |
| numeric_belief_20261231/model.py | 9,293 | e13a6d1c8fb72e215a20316be9d20d89736a461086083794975e61a9c026b2ee |
| regime_belief_20261231/model.py | 7,479 | 30bf7c70e9359cf3e80db14c010d9e7097d84204bd6f118ad3a468df4ca23565 |

仅用标准库读取两件原 NPZ 的 ZIP/NPY 头、F32 字节及元数据，确认其原哈希、12 个假设、实际对称转移/发射、正负指示 readout 和唯一 reset 字段差异。该读取不调用模型。两原 runtime 字节拼接的 SHA 为 `f1b54ab0345706c54a24475c4f2d20455d913887754a55edbe886bb1fe174768`，与协议一致。

旧 512 样本诊断 R1 仍是原调用 UNKNOWN、原输出不可恢复。本新问题、R0 未执行稿、R1 未执行冻结稿与旧 UNKNOWN 身份严格分开；本审查没有补造旧结果或批准其重跑。

## 时间顺序、oracle 与评分

生成器先取均匀初始隐态；首观察前不转移，后续每步按 h=1/8 或 h=1/4 翻转隐态，观测以 p=4/5 匹配当前隐态。主 oracle 的首步保留 q，之后先计算

\[
u=h+(1-2h)q,\qquad f=\tfrac15+\tfrac35u.
\]

正观察后 \(q'=(4/5)u/f\)，负观察后 \(q'=(1/5)u/(1-f)\)。独立整数质量 oracle 先按 \((d-1)A+B,\ A+(d-1)B\) 更新，再对相应质量乘 4，与此精确同构；不读取真隐态。两 oracle 都使用观察之前的 f 计算 observation score，使用观察之后的 q 计算当前 latent score。

对 d∈{4,8}，更新后 q 保持在 [1/29,28/29]。整数总质量首步为 5，此后每步至多乘 4d≤32，因此 64 步的未约分分母上界小于 \(5\cdot32^{63}<2^{318}\)；冻结的 342-bit 拒绝界是保守界。保存数组中的“零 oracle 投影容差”比较的是两条精确有理路线各自转成同一 binary64 的结果，不等于 binary64 本身没有舍入。

actor forecast 先于 actor step；step 只接收原整数观察和自身状态。真 latent、名义参数和 oracle 后验仅留在宿主评分代码。完整路径与 actor 同进程，协议正确把这一点称作数据流约束，而非内存隔离。latent NLL 来自原 log_joint 的对应隐态边际，Brier 来自原 readout；动作继续使用原 `plus > minus`，不会以 0.5 阈值、参考实现近似值或归一化后的数替换实际动作。

## 协方差分解及其适用域

实际存储的 transition 和 emission 均满足二状态对称形式。记当前联合质量为 \(J_{k,z}\)，\(w_k=\sum_zJ_{k,z}\)、\(s_k=J_{k,+}-J_{k,-}\)、\(\mu=\sum_ks_k\)，并令 \(\gamma_k=(2p_k-1)(1-2h_k)\)。首步删除 h 因子并令 rho=0。

原 redraw 保留当前隐态边际，再对假设按 pi 重新分配。因此预测观测的符号均值为

\[
m=(1-\rho)\sum_k\gamma_ks_k+\rho\mu\sum_k\pi_k\gamma_k.
\]

写 \(g=(1-\rho)\sum_kw_k\gamma_k+\rho\sum_k\pi_k\gamma_k\) 与 \(C=\sum_k\gamma_ks_k-(\sum_kw_k\gamma_k)\mu\)，即得到 \(m=g\mu+(1-\rho)C\)。主代码保存这十个分量，独立概率域 reference 用中心化协方差和另一条矩阵更新路线复核。实际 F64 归一误差由冻结绝对容差处理，不把数值恒等式称作生物机制证据。

需要保留一个重要解释边界：原 bank 的 p 是约 0.600006、0.75、0.899994，h 是 0、约 0.020004、0.100006、0.300003；名义真值 p=0.8、h=0.125/0.25 不在原离散网格。已知律 oracle 与候选的差距含模型错设、假设不确定性和更新机制的共同影响。冻结 rho 配对可描述该参数在这些同样观察上的差异，但单凭 gain/covariance 分量与损失的关联，不能认定整个退化只由某一个分量造成，也不能推出新架构已优越。

## 样本、计数与保存校验

两家族各 64 个 seed，每个 seed 保留完整正负镜像，共 128 个镜像对、256 条流，每流 64 步，合计 16,384 个供应观察。原 rho=1/128 与原 rho=0 文件是两个固定同 schema 候选，除 reset 外数组相同；rho=0 不能改称原 numeric base 或 HCSN fast 的重执行成绩。

| 冻结调用接口 | 完整工作量 |
|---|---:|
| actor load / initial | 2 / 512 |
| actor forecast / step / outputs | 各 32,768 |
| 主 Fraction oracle / 独立整数 oracle | 各 16,384 |
| 独立权重解码 / 概率域 reference step | 2 / 32,768 |
| 一次完整输入生成 | 1 |

这些是明确接口的 entered/completed 调用计数，并非 FLOP、全部内部 helper 数量或聚合 CPU 资源证明。每家族先平均同一 seed 的镜像对，再对 64 对等权平均；步之间、镜像之间都不能当作独立样本。协议只给固定家族描述性结果，不使用置信区间、显著性或多家族采用门。

六个数组共 1,257,728 个 F64 数值，即 10,061,824 字节纯数值载荷，另有 NPY headers、JSON、归档副本和最终回执。完整形状、dtype、finite、镜像、reference joint/forecast/readout、oracle、各评分与原 terminal fraction 均在保存文件上重核。checker 验证 seed 元数据及镜像关系，但没有重新生成 PRNG 路径；其随机输入来源依赖冻结生成器、原 INPUTS 和执行保管链，不能把它说成独立 RNG 重放证明。

R1 允许原 readout 的域和归一误差至多 1e-12，保存原值、不 clip、不更换 strict 动作，并由保存数组重算两个最大误差。观测和 oracle 概率维持 interior；latent NLL 保留 log 路线，避免把 readout 微小越界改写为新概率。

## 资源与终态边界

bytecode 在候选导入前禁用；源目录全库存前后相等、两 NPZ 原哈希及 runtime ID 均有 guard。数值线程环境在 NumPy 导入前严格核对为 1。CPU 180 秒软限/185 秒硬限、main wall 240 秒、outer 270 秒、1 GiB 地址空间、64 MiB 输出均为冻结门；不授权超限后调预算补跑。

RESULT 的计时截点早于末尾 manifest、ZIP、回读和最终 receipt，不能写成全部保管阶段端到端耗时。主 alarm 保持到成功 receipt 写入后的最后一次 deadline/output 检查；完整外层退出与日志仍是最终成功依据。SIGKILL、CPU 硬限或源检查在 try 之前失败时，可能只能保留外层终态及部分文件，不能凭先落地的 accepted_diagnostic 字段接受。

结论限于此冻结 R1 的静态正确性和明确拒绝域。运行后仍必须核实际源、环境、全部 256 条记录、两套调用计数、完整原件和外层终态；发现失败则保留，不事后挑选分支、改候选或挪用旧 UNKNOWN。
