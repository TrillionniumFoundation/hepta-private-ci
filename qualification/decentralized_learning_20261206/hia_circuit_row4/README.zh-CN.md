# HIA Circuit 单行整数证书：x230 原生资格结果

## 结果与范围

冻结的 row4 程序在 x230 上完成实际 HIA Core 解释执行、直接机器码发射、完整字节重导检查及原生执行。24 个预定输入各有 baseline/candidate 两次同程序测量：48 次 VM 调用、48 次原生调用，所有返回值与冻结整数算术预期一致。baseline 和 candidate 是同一份 13,712 字节 ELF；结果为 unchanged、adopted=false、优化收益未证明。没有神经网络 forward、训练、权重编辑或 Chain 贡献。

源程序集 SHA256 为 7ddf35a51a2d66888d0bbcc2a60a86f1a25db17c400332e899c9eeb30a8c0a25；规范 Core 为 c4de9381c488bc6eecb56ab018380bc307b6c74ed39414855b0b8f2f3c017e6f；实际原生文件为 1d96f593a3ba115d8aa2912de331b01b82e2160c10ec968bf393aba3d2ec3520。完整候选、原生字节、工具合同身份、精确参数、四种执行观察、构建和检查收据都保留。

## 它检查什么

12 个 u16 参数按 a0,w0,a1,w1,a2,w2,a3,w3,own,scale,qnum,qden 排列。程序先将算术参数扩展至 u64，并返回下列领域条件与不等式的合取：

- 四个来源权重、目标 own 和 scale 严格为正。
- 0 <= qnum < qden。
- (a0*w0 + a1*w1 + a2*w2 + a3*w3)*qden <= qnum*scale*own。

对所有 u16 输入（包括非法域），左侧最大 4*65535^3=1125848368021500 < 2^50，右侧最大 65535^3=281462092005375 < 2^48，因此源级整数表达式无需溢出；这项算术推导与“24 个原生案例通过”是不同证据。程序无循环、分配或外部调用。VM 账本记录每次 40 steps、0 allocations。

只要 a/scale 是已经独立证明的实际增益上界，且全网各行绑定同一个 M、v、q 和模型/特征版本，全部单行条件才能支持 Mv<=qv 的 Circuit 证书。当前程序只检查每行最多四条输入的已声明整数关系；它不生成真实增益上界、不保证没有遗漏边，也不负责通信公平性、epoch 交付、浮点算子误差或任务有用性。

## HIA 实现身份及证明边界

catalog=61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8；
backend=929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe；
worker=7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642。

Core admission 和 encoding_check 均有实际收据。encoding_check 通过相同实现重导完整 object/ELF 字节，因此仍可能保留共同实现错误。当前独立 Safe Core 机器码验证 profile 不包含本程序的乘法、u16 和 12 参数 ABI；本资格没有声称取得全输入 Core-to-machine refinement。24 个边界输入不是全语言或全输入机器码证明。

该实例说明 HIA 可承载可追溯的整数合同检查。它不说明当前 HIA 已具备神经算子的浮点/tensor 执行能力，亦未把编译成功当成任务训练提速。

## 完整失败与预算记录

attempt01 的 Core import 已接收；其后原先自设的 300000 ms orchestration wall 窗口在合同源码发现过程中过期。原 verify 明确返回 E_HIA_BUDGET，未执行 row4。失败原 context、candidate、请求和收据保留。随后先持久化显式预算修正文档，再创建 attempt02；唯一变化是总体编排时间额度 1200000 ms，程序、24 输入、预期、目标、正确性要求和 native/memory cap 全部不变。两个 context 的消耗不被重置或隐藏。

attempt02 报告的原生 24 调用累计时间分别 111511 ns 和 108838 ns，均包括 ctypes FFI；对应两个完整子进程 wall 分别 111764649 ns、94042610 ns。这不是排除了框架/发现成本的整体性能结论，也没有同其他实现的加速对照。VM 参考子进程的累计记录为 733622679 ns；工具上下文在 evaluation 前报告 827648502 ns，evaluation through-report 为 1100918114 ns。这些字段各有自身计量边界，不能未经核对相加为无重叠总成本。

模型生成、人工/Agent发现时间等外部成本仍为 null，full_search_cost_complete=false。原服务完整 cost artifact 含无法唯一归属本任务的历史 unscoped 记录；发布的 COST_SCOPED.json 明确保留原 artifact 身份和范围说明，只列本任务两个 context 的记录。没有把全局历史计入本任务，也没有把未知消耗写成零。

## 下一步接口边界

研究层的实数 HCSN 增益证明、实际参数区间计算和这个整数执行器可通过明确的量化上界衔接。量化必须向上界定真实 M 并保留共同正权重及严格裕度；对过小 epsilon 或 u16 精度无法表达的系数，应返回无法认证。当前结果没有完成该全链路接入。
