# 共享文本头 pure8：独立源码审查

## 结论与精确范围

审查对象为不可变 Git packet `394711ddd2080c4b1acd77540bdf6d64c6ac5638`，science manifest `5d51d12de1cea8e5b6b2d4135ca0529b570d6a5da964cdec4f4795c72cfde23c`，executor manifest `6f604357224005e4b1fedecb5e7b403226d7599d057ff76edbc0fbdff5a38246`。全部 13 个 science 文件（含清单）与 9 个 executor 文件（含清单）逐字核对，清单成员、UTF-8 长度与 SHA256 一致。另从原 packet `dc5b839bbdda7f946766dab3bef2f12dfe538c91` 独立读取六个文件，确认五个原 payload 及改名后的原 manifest 均为原字。新代码没有修改原有界构造器。

在这套固定合成输入、精确 Fraction 代数、转换后词的实数 affine 检查，以及所声明的保全和成功门范围内，未发现确定的发布阻断。本审查是源码与数学审查；审查者没有导入候选、执行 AST/compile、运行八组资格、求解实际矩阵、读取银行/训练/eval/真实 feature、调用模型/codec 或更新 Git ref。所有计划数都不是已执行结果。是否发布与首次执行仍由根代理决定。

## 1. 右逆、盒约束与理论范围

候选从八个 16 维 canonical F64 字串构造精确有理行，再补偏置 1。标签是确切 Python int 的 ASCII 33..126，bool 被拒绝，位置是 0..62。feature 的有限性与绝对值不超过 2 是本候选的额外输入合同，不替代真实来源验证。

令 Phi 为 8×17 增广矩阵、Y 为八行 one-hot 标签矩阵。满行秩时 G=Phi Phi^T 正定，W*=Phi^T G^-1 Y 满足 Phi W*=Y。代码通过带行交换的精确 Gauss–Jordan 产生 inverse，并在构造 right inverse 前完整保存和核验 G inverse=I。按 alpha=min(1,4/max|W*|) 共同缩放，alpha>0，1598 个词均在 [-4,4]，每行的期望类别为 alpha，其他类别为零。源码直接检查所有 752 个输出值，而不是以近似 residual 代替等式。

该结论只给固定 feature、固定一个位置、绝对参数盒、实数 affine/argmax 子类的存在性；未证明相对当前参数的 trust 域可达。矩阵 rank 不足、算术预算耗尽、位长拒绝或转换间隔消失，均不证明整个多类头不可行。

理论中联合质量对文本质量的斜率介于 1/8 与 5/8，完整 min 项保留，跨最小模态切换不使用恒定 5/8。固定完整费用与正经验权重时逐行质量不降推出 pooled CE 不降；只要有严格行改进即严格。逐行独立最优标签由满行秩共享构造同时实现时，才得到该单位置固定 feature 实数子类的最优性。这不是 dynamic C0、全网络、总体或样本外结论。

## 2. 独立参考与三个正常组

参考没有导入 candidate，且不调用其 Work、消元、Gram inverse 或 _affine。它独立采用 H(r,k)=(-1)^popcount(r&k) 的正交列闭式式子。固定行置换不改变 H H^T=8I。七列乘 epsilon、九列为零、偏置列为 1，因此
G=8 epsilon^2 I+(1-epsilon^2)J。
每个实际使用的类别列，其七个权重为 alpha H(r_i,k)/(8 epsilon)，偏置为 alpha/8。这个参考与候选消元路径不同；它仍共享预设夹具假设，并不覆盖任意真实矩阵。

三个组分别固定 epsilon=1、1/64、3/4，alpha=1、1/2、1。第二组触及权重 ±4，偏置 1/16，检验共同缩放而没有放宽盒。三组分别位置 0、62、17，核全部 94 个物理行索引 257*j+c、每行 16 权重与偏置、全部 1598 个原有理参数及转换词。

epsilon=3/4 时权重为 ±1/6。参考使用预固定字 0x1.5555555555555p-3 和符号，不进行另一遍 Fraction→float 计算来产生期望词。其幅度比 1/6 小 1/(3*2^55)。独立精确 affine 因而得到 winner=1-7*2^-57，其他七个实际使用类别为 2^-57，未用类别为零，最小间隔为 1-2^-54。代码同时核字、全 logits 与该间隔公式。该检查证明的是保存词的实数运算，不能推出 NumPy/BLAS 的实际运算顺序与舍入输出。

## 3. Rank1、次正规数、预算与拒绝

rank1 组的八行均为 bias-only，Gram 全 1。消元完成第一 pivot 后在第二 pivot 返回 NOT_FULL_ROW_RANK_FOR_THIS_CONSTRUCTION，明确不宣称标签无解。所有标签均 33，bias33=1 已是一个共享分类见证；资格没有把这个构造的 rank 条件升级成一般必要条件。该组 2176 次 Gram 算术、16 次归一除法与 224 次消元乘减，共 2416 个 named 操作。

下溢组传入手工合法见证 alpha=2^-1074，参数中的非零幅度是 2^-1077；它明确不是 exact_plan 对该夹具所选择缩放的输出。rounded_plan 先重新验证原 752 个精确输出。随后所有 1598 参数转换为零，其中 28 个负参数变为负零、1570 个词为正零；资格逐词检查符号，而非只比较数值等于 0。所有八行间隔为零，返回 ROUNDING_MARGIN_NOT_PRESERVED、candidate_adopted=False。这保留了最小次正规正间隔与参数转换坍塌的区别。

算术额度组实际循环调用 Work.add(0,0) 65536 次，将每个已完成返回放入完整前缀；第 65537 次尝试先递增 attempted，再在运算之前拒绝，completed 保持 65536。没有修改固定 cap 或伪造初始计数。位长组实际乘出 2^65536（65537 bits），先计入 completed，再由 post-operation bit 门拒绝并保留结果。记录器用有界 canonical hex，能无损容纳该故意超界值，不使用 F64 或绕过十进制限制。

最后一组的篡改见证仍有完整合法形状/类型/盒，但一项参数改变。消费者重算全部 affine（25568 named 操作）后拒绝不一致；公开 status/dict 并非凭证。布尔标签则在 input 保存之后、named 算术之前拒绝。一个完全自洽但来自另一来源的声明仍需外部来源认证，这个纯接口没有伪称承担该责任。

## 4. 固定计数逐项重建

| 组 | public 请求 | 正常返回 | 预期异常 | candidate stage |
|---|---:|---:|---:|---:|
| P01、P02、P03，各 exact+rounded+reference | 9 | 9 | 0 | 60 |
| P04 rank1 | 1 | 1 | 0 | 4 |
| P05 下溢消费者 | 1 | 1 | 0 | 5 |
| R06 算术/位长 | 2 | 0 | 2 | 2 |
| R07 callback 故障 | 1 | 0 | 1 | 2 |
| R08 witness/bool | 2 | 0 | 2 | 3 |
| 总计 | 16 | 11 | 5 | 76 |

成功 exact 有 15 个 stage：input、gram、8 个消元阶段、inverse check、right inverse、scaled parameters、exact logits、proposal。完整 rounded 有 5 个 stage。R07 在 gram 完整保存后主动抛出固定 RetainerFault，不执行后续消元。其两个阶段都记录 received/retained，但故障回调没有标成 returned_to_candidate。

119 条唯一原件由 16 REQUEST、11 RETURN、5 EXCEPTION、76 STAGE、8 GROUP、1 QUALIFICATION_RETURN、1 PHASE_REQUEST、1 PHASE_RETURN 组成。stage 名可重复，但记录器用全局单调四位 ordinal，不覆盖。公开操作角色为 exact6、rounded5、reference3、work2；预期异常为 CandidateFailure2、RetainerFault1、ValueError2。

每个成功 exact 的 named 上界为 34599，完整 rounded 为 51880。全计划上界：
3×34599 + 2416 + 2176 + 4×51880 + 25568 + 65536 + 1 = 407014 completed，
以及 quota 的一次运算前拒绝使 attempted 上界为 407015。
消元跳过零系数会降低真实数；实现报告从实际阶段读取的计数，不把上界当实际量。夹具、闭式参考、比较、转换、bigint 内部与 I/O 不在 Work named 计数中，文档明确不称其免费或总 FLOPs。

## 5. 原件保全与故障语义

Harness 在调用前写完整 REQUEST，正常返回或预期异常都先保存再做资格断言。Stage 保存完整收到值后才向候选确认；故障注入位于 gram 已写入之后、回调成功返回之前。因此它是 callback 传播资格，不是操作系统短写/fsync 故障注入。

text_records 对 int、Fraction、F64、tuple/list/dict 使用严格类型与 canonical 编码。Fraction 分母必须正、约分后字串相同；F64 canonical hex 保留负零；字典键唯一有序，嵌套有界。不使用 pickle 或任何可执行反序列化。固定记录门为 160 attempts、单件 8MiB、合计 32MiB、131074-bit 整数域。故意的 65537-bit 返回在记录域内。

checked_io 使用 create-only、完整 write 循环、零进展拒绝、fsync、完整字节读回。Store 写前留下 pending 身份，实际写入/字节门失败不会记作 completed；失败诊断尽力记录已经写出的文件身份。已完成算术不会因后续保存失败退款。正常已完成返回先保存，再进行下一协作期限检查；如实际 OS 写入失败，不能保证所有已返回内容都已持久，协议正确限定为保留可取得前缀并拒绝成功。

子进程 readback 对每件原件重新 hash、typed decode/encode，再核 119 记录和 label 数。外层另逐原件核 manifest、完整请求/返回顺序、stage 对应的 open call、异常类型、group 与两次完整 phase/qualification 返回相等；没有调用被测求解器重放。

## 6. 来源、环境与最终成功门

运行前核完整 science/executor 清单及实际出版回执，按 exact executable SHA/version/platform 绑定现有 CPython3.14.4。要求 -I -S -B、四线程变量为1、nice15，子进程 affinity 只有一个允许 CPU。子/外层 setrlimit 后都有 getrlimit 的实际读回。唯一正常 h runtime job 身份在前后环境中绑定；没有清除或伪造 owner/job。

子进程在候选导入前保存 source/env/limits admission，实际四个被导入模块文件逐字对应 frozen source，拒绝 NumPy、自然模型、银行/训练/QVI 模块。结束后再次核源与环境；close、counts、PROCESS、archive、receipt 的错误各自保留，并共同否定最终 passed。写出 RESULT 并不能覆盖后续封口失败。

外层用新 session 启动唯一 child，并在 Popen 紧前核剩余入场时间；超时杀原进程组，之后读取真实 returncode。只有实际 child exit0、无 timeout、完整 child RESULT/PROCESS/ADMISSION/limits/前后环境/计数、无 inventory/finalization errors、完整 typed 原件和 child ZIP SHA/EOF CRC 一致才继续。outer archive 又完整枚举、核字与 CRC；异常时仍独立尝试保存 EXECUTION、archive 和 receipt。正常 h 的最终终态与 durable logs 仍需 root 独立读取，文件中的 passed 不能替代它。

固定 work25s、child wait30s、outer admission/wait45s、normal h60s；子 CPU20/22、AS256MiB，外 CPU35/40、AS512MiB；child/outer ZIP 门分别48/96MiB。协作与 wait 预算不是任意 OS I/O、调度或归档的硬实时完成证明；保存失败或外层被终止仍须保持实际失败。单记录/总记录门与 ZIP 门也不是所有输入普遍完成证明。

## 7. 后续实际接线仍未被本资格认证

这八组只认证合成 feature 条件下的有限代数/转换/拒绝/保全合同。尚未证明当前真实八行满行秩、实际 feature 来源、完整 owner 归属、真实 BLAS argmax、同一目标/费用/硬 payload 的配对，以及任何实际 CE/NDU 改善。真实应用仍须在同一个 frozen owner 下认证特征与行序，只改1598个授权词，完整支付新 static8生成、确认实际码与其他输出、执行固定B和真实硬质量/严格区间门；dynamic 需要另核其全部后继与C0。旧single-j、all-nine、checkpoint与任何失败原件不被此源码审查改写。

## 审查判定

没有要求修改本候选的阻断项。保留上述执行、参考独立性和来源范围，不将未执行的8组写成通过。审查记录与全部字节核对结果随独立 JSON 一起保存，Git仅创建不可变blob，未创建tree/commit/ref。
