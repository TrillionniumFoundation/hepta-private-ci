# KL 最优策略 Jacobian：保存值收紧 v2

## 1. 状态、对象和执行权限

本包是独立 **source-only** 保存值分析器。作者仅做文件身份核对和两个 Python 文件的 AST/compile；未导入分析 helper、未调用新分析入口。root 是唯一实际执行者，一次请求、一个 create-only 输出目录，无自动重试。原 solver、v1 reader、残差分析、v1 Jacobian、原 ZIP 和全部实际结果保持不变。

分析对象仍为固定正先验、eta/tau>0 的有限动作目标
`CE_eta(Q;p) - tau*KL(p||prior)`。最优组合的数学 Jacobian 与将同一隐式公式代入 `hat_p` 的估计分别保存。后一对象不是优化器程序的精确导数。没有新的 exp/log、求根、组合优化、有限差分、模型、native、codec、目标或远端调用。

已接受的完整推导和独立 peer 原字在 `provenance/`。只读输入由 `INPUT_BINDINGS.json` 的 **29 件、1,331,541 B** 精确路径/bytes/SHA 固定，包含原 729,670 B ZIP、14768-check reader、残差结果及完整 bounds、v1 的 20 个输出成员与 manifest、root 独立 admission、原进程和两流。输入不是用户提供的新 Q 或任意概率盒。

## 2. 冻结的五案例和调用账

| 原案例 | 动作数 | 新处理 | 线性填充 | 显式区间交集 |
|---|---:|---|---:|---:|
| C01 | 3 | 正 gamma，原共同 Q；最优和 hat 各一组 | 8 | 171 |
| C02 | 3 | gamma 非正；保留原全局 gap、无本接口 Jacobian 保证 | 0 | 0 |
| C03 | 3 | 正 gamma，最优和 hat 各一组 | 8 | 171 |
| C04 | 3 | 正 gamma，最优和 hat 各一组 | 8 | 171 |
| C05 | 5 | 正 gamma，最优和 hat 各一组 | 8 | 369 |
| 合计 | 原形状不变 | 5 请求、5 返回、5 durable 返回 | **32** | **882** |

每个 enclosure 的四次填充是 S 下/上界、mu=E_r Q 下/上界。每次排序最多 5 个坐标，只精确填充已保存有理端点的剩余概率质量；没有网格、循环寻优或扩大原科学矩阵。恰 4 个案例 × 2 个 enclosure × 4 次 = 32，运行时独立记录 requested、durably requested、attempted、returned、durably returned、exceptions。上限判断在下一个调用前执行。

区间交集数由源码分支推导：每个正 gamma 案例的最优分支 `12+10n+5n²`，hat 分支 `12+9n+5n²`；相加 `24+19n+10n²`。交集记录包含名称、两输入区间、实际返回或异常。空集是真实失败；不会忽略旧区间、改用另一个公式或继续下一案例。

一个固定 **纯分析 helper** 原字复制到 `vendor/v1_analysis.py`：22,680 B，SHA256 `268aa8ed0f986c72f5444dfec3e3a25606eb7f21946885c8ccb925e71d8e9749`。实际仅通过精确本机文件路径导入该模块一次，记录请求/尝试/返回/durable 返回；不执行其 `__main__`、`main` 或原 `analyze_case/enclosure`。使用其严格 JSON/Fraction/区间算术、原已接受输入准入、`decode_case`、保存端点误差和恒等式检查。标准库导入不冒充候选导入；报告明确 `analysis_imports=1` 对应四个计数字段，candidate imports 为 0。

## 3. 精确准入与旧结果关联

先逐件全字读回固定 29 个输入，再联合核对 v1 manifest 的 20 成员、root admission、原 exit0/无超时、完整 stdout/stderr、前后源码身份、152 条旧检查全部 true、5/5/5 计数。每件新 case request 包含原 solver case、原 residual case、v1 完整 typed return 及其身份；必须与 v1 原 request 逐结构 canonical bytes 相同。

原 ZIP 还逐成员 streaming 检查 21 个成员的完整 SHA、CRC 和 EOF，原始展开总界 8 MiB、单成员 4 MiB，不执行 ZIP 中任何源码。a 来自**同一已准入 Q/eta/共同 shift 的严格指数区间**，不是任意独立正数组。因此成对 Cov 的非正符号才可使用。hat log 由同一原 `kl_terms / hat_p` 区间恢复，未重新算 log。

gamma、距离 d、epsilon、原 objective gap 与 v1/residual 完全一致；d 仍为 `min(2,epsilon/gamma)`。C02 的四个空字段和原状态原样保留。非正 gamma 不是“没有最优组合”，仅是不具备此充分条件下的灵敏度保证。

## 4. 收紧的数学顺序

所有新乘加除与平方都使用原 v1 `Fraction` 精确操作后向外取 192-bit dyadic 包络。区间平方跨零时下界为 0。保留同一输入的精确常数与相交端点；无浮点近似、超越函数或平方根调用。

1. 原概率盒必须满足 `0<=lo<=hi<=1`、`sum(lo)<=1<=sum(hi)`。S 的两个极值按 a 的原下/上端分别做精确线性质量填充，和原 S、全局 `[m,M]` 相交。
2. W、R 和原对应范围相交；R 同时受 `[0,1]` 限制。kappa 用成对平方形式，与旧 `sum(p*w*w)-1`、新常规表达式及 `[0,eta*(tau-gamma)]` 相交。V 的成对形式同时与新 `r-p` 和原 V 相交。zeta 必须与原范围和 `[gamma/tau,1]` 相交且下界严格正。
3. 新 T、B_Q、b_eta 都与原对应范围相交。mu 用归一化 R 盒的两个精确线性范围，并与普通 dot 和原 dot 表达式相交。Cov 用成对式、常规式、v1 原中间量对应表达式及非正符号相交。
4. Q 与 eta 用已审的新等价公式，同时与收紧 T 的原矩阵/向量乘积及 v1 最终导数相交；prior logits 仍为 tau*T，并相交 v1。
5. **仅最优 tau** 使用 `V/(eta*tau²*zeta)`，与收紧 T 乘原最优 log 包络和 v1 最终 tau 相交。**hat tau 只用 `-T*saved_log(hat_p/prior)`**，不使用最优驻点简式。
6. 每个最终 Q/prior/eta/tau 区间的最后操作都是与保存 v1 对应导数相交；此后只序列化，不再次向外量化扩大。

全部 882 次显式 meet 的输入、输出或异常都在完整 case 返回/异常前缀中。一个案例内部失败时，之前已成功的独立填充请求/返回仍各自 durable，交集前缀写入该 case 的 EXCEPTION；不会只有最终摘要。

## 5. 先保全，再检查

每次线性填充先 create-only 保存完整 REQUEST，file fsync、父目录 fsync、全文读回完成后才进入算法；返回之后先保存完整 RETURN 并相同 durable 读回，才检查归一性、盒约束、完整排序、原始目标恒等式和**不存在改善方向的质量交换**。这是独立最优性证书形式，不仅复写排序过程的输出。

每个完整 case 同样先持久化 typed RETURN 后才做区间/误差检查。预声明成功普通检查数为 **1173**：32×5=160 条填充检查；原恒等式/共同 Q 检查 152；与旧中间及最终区间的逐项 subset 656；归一/零和/符号 40；旧新逐项和范数误差上界比较 164；C02 无保证检查 1。没有将普通保存值检查称为新的科学实验。

误差仍是 `max(abs(real.lo-hat.hi),abs(real.hi-hat.lo))`，随后按原 v1 求列和最大/向量 L1。每个新上界必须不大于旧值。旧上界为 0 时新/旧比例为 null，绝不除零。此门只保证非增加，**未运行前不承诺任何严格收紧幅度或训练容差**。

## 6. 资源、输出与失败

固定一个进程、CPU soft/hard **20/25 s**，工作 alarm **30 s**，AS **256 MiB**；root 外层请求上限 **45 s**。没有子进程或继承 CPU hard-limit 的二次设置。输出单件 **2 MiB**、总 **16 MiB**、最多 **112 件**，单 case 最多 2048 次交集记录；成功路径预声明 **90 件**。这只是硬上限，不是速度/内存成功保证。

固定输出是包内 `first_readback_v2`，exclusive mkdir；既有目录拒绝，不覆盖或自动换 key。每个输出均 create-only、file/目录 fsync 和完整读回。requested/attempted/returned/durable 各自计数，文件已经存在不被追认为 ACK。发生任何异常立即停止新的案例或填充，保留完整异常和已有返回。alarm 结束或主异常后，仅做有界原输入/源码全字复核及结果/manifest 封口；root 外层 45 s 仍覆盖该收尾。CPU hard kill/I/O 全故障可能只有前缀，不能据已存在 RESULT 声称成功。

最终成功还要求实际进程 exit0、无超时、完整两流、无 finalization error、固定全部计数/1173 检查、前后源及29输入同字、输出完整 manifest。root 可在读回后制作外部原字 ZIP；该归档不回写已封 science 返回或改变本分析计数。原原生进程/云状态不由此脚本合成。

## 7. 留下的边界

这是原固定公共数学案例上最优策略的实数导数包络和 hat 公式代入误差，不是整个 IEEE 求解器图的导数、hard codec 梯度、B2 物理收益梯度、全局网络最优或最新 main CI 证明。候选源码、原实验/阈值和 CPU28/N7 链均未改。进一步提高 solver 精度或新温度/输入需要独立新实验，不由本包默许。
