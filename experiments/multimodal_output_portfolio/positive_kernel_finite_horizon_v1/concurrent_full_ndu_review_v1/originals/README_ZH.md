# 全局 NDU 标量反向链：实际资格与跨样本价格规则修复

## 已完成结果

本包接续既有 `ndu_full_ndu_pullback_v1` 源码草案，在独立工作树修复跨行费用合同检查，并对冻结后的源码执行完整纯标量资格。它把原二原子、负风险符号的 C0、动作与情境 CE、共享有限 DAG 的反向链连在一起。

| 项目 | 实际结果 |
|---|---:|
| 固定语义组 | P01–P10 全部完成 |
| 具名请求 / 完整保留返回 / 预期拒绝 | 89 / 80 / 9 |
| 检查 | 133 通过 |
| 两步长有限差分比较 | 22 |
| C0 前向 / 反向 | 59 / 9 |
| CE 前向 / 反向 | 37 / 13 |
| 有限 DAG 前向 / 反向 | 11 / 3 |
| 运行退出码 / wall | 0 / 13.914921282 秒 |
| 子进程 CPU / 峰值 RSS | 13.546886 秒 / 20,692 KiB |
| 原生向量、foundation encoder、硬 codec 执行 | 0 |

原始返回和失败前缀全部保存在 `pure_actual_v2/ACTUAL.original.zip`。归档为 2,955,382 字节，SHA256 为 `faf2f4036012a49b45cb799a3fcd4ef6ca4d80370c6a9b1b73dc552759b984ca`。独立只读核验逐一读取了 2,619 个成员并核对长度、SHA256、CRC、完整成员清单；所有 133 个检查均为真。返回索引包含 2,595 个文件，其中 2,592 条 record。

这些结果确立有限测试矩阵中的完整实数标量/图反向链。生产 MM4 向量反向、完整模型梯度、硬输出泛化改善及全参数域机器误差仍需要各自的实际资格。

## 修复的具体问题

旧 `modal_finite_objective.aggregate` 要求两行使用同一 `resource_policy_sha256` 与 `old_fee_record_sha256`。草案 `mm4_live_reverse.forward` 仅逐行检查 fee，漏掉了这个跨行情境条件。

修订后，`forward` 在任何 terminal 或 native-session 调用之前先验证两个完整 fee 合同，再比较这两个规则身份。相同规则下两行的实际费用可以不同。由此防止同一个全局情境 CE 拼入两种不同价格定义。

`tests/test_fee_policy_admission.py` 的四项回归均通过：两个规则身份分别不匹配时拒绝；相同规则但实际费用不同可到达 native 准入边界；第二行非法费用在该边界之前拒绝。此测试只执行真实 forward 的准入前缀，native 边界为 sentinel，范围不包括向量执行。

## 反向链的数学对象

原二原子律权重为 `w_- , w_+ > 0`，归一化后为 `q,p`，增量差为 `d=x_+-x_->0`，child 值为 `v_-,v_+`。固定二原子局部求解为

\[
Z=\frac{v_+-v_-}{d},\qquad
(1+\rho)y+\kappa y^3=qv_-+pv_+-A\tanh^2 Z.
\]

记 `D=1+rho+3*kappa*y^2` 与 `r'(Z)=2*tanh(Z)*(1-tanh(Z)^2)`，则

\[
\partial_{v_-}y=\frac{q+A r'(Z)/d}{D},\qquad
\partial_{v_+}y=\frac{p-A r'(Z)/d}{D}.
\]

代码同时保留 raw weights、两增量和三个系数的九输入反向；共同值域门保证所用 child 单调性。不能把该二原子简式直接用在一般多原子或多维协方差模型中。

对 `eta=4` 的 CE，令 `alpha_i` 为风险倾斜后的概率，`pi_i` 为原概率。归一化 CE 的导数为

\[
\partial_{v_i}C=\alpha_i,\qquad
\partial_{\ell_i}C=(\pi_i-\alpha_i)/4.
\]

raw CE 的 log-weight 导数则为 `-alpha_i/4`。两种模式明确区分，不能丢掉 raw 总质量偏移。后置 fee 的反向为 `-seed`；未来费用先进入 child 再经过非线性递归。共享 DAG 按逆拓扑汇总所有使用边的 cotangent，然后反向每个节点一次。

## 源码与复现

`SOURCE_MANIFEST.json` 冻结 13 个 Python 源文件，SHA256 为 `69c598a56272066c790f74b234f907730cf947507e7eafc674827a33aa643143`。其中原始严格前向依赖保持原字。部分源文件的“source-only / unexecuted”说明记录草案交付状态；本 README 与实际回执说明本次验证范围，未执行的向量接口仍按源码候选处理。

在一个全新目录复制 `source/`、`PROTOCOL.json`、`SOURCE_MANIFEST.json`，运行：

```bash
python3 -I -B source/run_once.py /absolute/path/to/fresh-qualification-root
```

该 supervisor 明确为 Linux profile，要求单 CPU affinity、512 MiB 地址空间、至少 512 MiB 可用暂存空间，并采用固定的工作/CPU/返回大小限制。输出目录必须不存在。完整源码、协议、原始成功与拒绝返回会先持久保存，再评估结果。

本次首个 workspace 尝试因磁盘只剩约 60 MiB，在 child 启动之前被固定空间门拒绝。原 `actual_v1`、失败回执和归档保留。随后使用同一 manifest 与协议，在独立内存暂存区执行并成功；`RELOCATION.json` 记录这一变更，没有改动任何科学阈值。成功结果位于 `pure_actual_v2/`。

## 后续真实接线范围

`mm4_live_reverse.py` 的目标是一次 fresh session 中 8 个 native forward 与 8 个 native VJP，返回 34 参数块及两行 input/embedding bars。`mm4_training_port.py` 当前只将其中 11 个新增块送入原 proposal 构造器；原 23 块和 foundation encoder 没有更新。

固定 hard payoff 的参数导数与硬 codec 的质量导数不同。对确定 argmax/codec 的输出不能凭空填入连续梯度；需要明示可微 terminal，或定义随机硬输出分布并对概率求导。实际模型的训练与独立前瞻比较应保留这个区别。
