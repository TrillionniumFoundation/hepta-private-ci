# 全θ原实际实验：独立数据接收阶段 1

## 当前状态

本包只有静态源码、固定输入合同与一次明确调用。没有 import、AST、compile、执行接收器或调用 H；没有新前向、VJP、训练、求根或模型下载。ROOT 是唯一接收器执行者。INPUT / PROCESS 中 execute_now=false 表示本次准备没有执行，不撤销 ROOT 按正常工具发起实际接收的权限，也不把静态准备伪装成执行结果。

ROOT 已报告原唯一全θ作业正常结束，并把 111 个原始文件的完整 119505796 B 收回 actual_one。阶段 1 重新独立读完整文件集合，固定 ARTIFACT_MANIFEST SHA 和全部子件 pin；不能以已收到 summary 取代此次检查。原 job 的正常终态与真实 carrier 数据由 ROOT 的原始记录证明，本程序不声称独立观察了远程进程。

## 验收范围

1. 精确原 110 件 manifest 内件及 manifest 本身，共 111 件；核名称集合、原写入顺序、每件完整 bytes/SHA、固定 source/input/原 bank receipt pins，以及末尾所有原件再次读回。绝不写入原 actual_one。预期读量上限 768 MiB，不是新模型预算。
2. 三套完整 checkpoint 的 16 块、827123 个 F32 词、box4 与有限性。两份完整 F64 平均梯度各 827123 词，逐词有限与必要 2^-152 网格；完整布局不缩成 policy115。
3. 两臂从同一 677d 全参数初值；固定一步、相同 1/8、norm cap1、box4、无修复与选择。逐词以整数实现 eager F64 加法舍入、投影和 F32 ties-even，比较整个候选。重新算每块与总 F32 bit 修改数及精确平方距离，保留零修改、负零、两臂相同等实际可能性。
4. 80 个 ZIP，每件固定 78 个成员：TREE、CALLS、76 个媒体原件。核所有媒体 bytes/SHA、保存的 head 承诺与原调用记录一致；核初始化、策略、advance 输入反馈 F64→F32 转换、c/h 解码路由、完整 73 叶和 STOP/完成状态/合法菜单的原记录关系。
5. 公开分组以原 h0、mask、action 与实际媒体 bytes 的 literal tuple 重建，不以 context id 或摘要代替。相同实际公开历史必须有完全相同的保存 actor。soft trace 的每个固定 baseline 分组与这个重建分组相等。
6. 32 对 hot/cold ZIP 比较完整 bytes，保留两次完整 checkpoint reload 与原 trace 的记录关联；接收器自己不再次运行冷前向。
7. 原 train/eval 的 16 个 participant 与固定顺序、原冻结 pair/decision pins、原全部 call counts 分开保留。接收器 checks 是新独立计数，绝不能覆写原 producer 70212 checks 或声称接收器又做了 16 VJP。
8. 原 selected=null、未部署/未宣称最优/encoder未训练等边界原样保留。本阶段对“冻结顺序”的动态依据仅为原 manifest 写入顺序与已审 driver；静态原件不能证明机器上没有任何未记录的外部行动。

## 梯度更新独立性与 norm 的精确边界

每个原 F32 VJP 值位于 2^-149 网格；固定 8 次累加到 F64、再除8，保存的均值必须位于 2^-152 网格。这个必要条件不反向证明它确由那 8 次 VJP 产生。逐 context VJP 原件只保留各块 SHA，没有完整块字节，因此不能独立重构逐 context VJP 或验证它是 soft objective 的真实导数。

设保存梯度 g_i=G_i 2^-152，整数直接给出 S=ΣG_i² / 2^304。原 norm 的路径是每一块 value*value 的 F64 sum，16 个 squared_parts 的 math.fsum，再 math.sqrt；不是 torch.linalg.norm。接收器验证 exact S<1 与保存 norm<1，因此这次实际未进入 norm clipping 分支，固定 scale=1/8 可独立确认。保存 norm² 另接受相对 γ_k=k/(2^53−k)，k=4N+1024 的保守一致性范围。此项明确是下列浮点模型下的 consistency check：有限 binary64 round-to-nearest、块内至多常规有限加法归约、fsum 与 sqrt 的末尾误差在少量 ulp 内。该宽界覆盖逐项乘方/归约、16 项累加与平方根末尾舍入；它不声称复制 Torch 原 reduction 顺序或证明平台 fsum/sqrt 实现。真正更新验收不依赖“norm 精确位重复”，只依赖 exact S<1 和保存 scale=1/8。

基线 F32 值 b_i=B_i 2^-149，scale*g_i 是精确 G_i 2^-155；乘以 2^-3 不发生下溢（非零 g_i 至少 2^-152）。加法的精确输入是 U_i=(64B_i+G_i)2^-155。程序先将整数舍为 53 位有效数，再 clamp 到 [−4,4]，最后舍为 24 位且含 F32 subnormal 的表示。显式保留负零：仅两个负零相加保留 −0；有限相消在 nearest 下为 +0；负微小结果舍为 −0。因 Torch eager 的乘法和加法分别物化，没有把两者合成 FMA。这是已审实际源码的固定规则，不是新增学习步或候选。

## 尚未覆盖的证明

- 没有重新计算模型初始状态、head tensors、VJP、Torch adjoint 或 encoder。原 head 只保存承诺，无法从未保存的 tensor bytes 重算其 SHA。
- 未解码和相对 target 重新评分媒体；本阶段核实际 bytes 与保存质量/feedback 的关联及 trace 的一致性。BASE/neural_media_training_data_reception_v1 当前可见的是 BANK_MANIFEST、BANK_FILES 和 ROOT_BANK_BYTES 等身份记录，不是 144 件 raw packet 原件的目录。若要独立 target decode/quality，须先恢复对应固定 raw targets，另列有限工作菜单。
- 原三 law、Q32 payoff、NDU 全部 local 有理证书、Q80 两端不等式、global 包围、原32κ及 train/heldout 门将由独立阶段 2 直接读保存树验证；本阶段不提前填“strict 通过”。
- 原 strict CE exp/log 运算本包不重算；其保存证书与真实 atoms 的绑定另由阶段 2 复核，也不等于重证 exp/log。

## 运行与失败保全

PROCESS.json 提供完整单次 tools.exec_command 请求。源码内固定 CPU 工作90秒、wall150秒，CPU soft95/hard96、alarm155秒；不修改原科学作业的任何预算。输入文件单件≤8MiB；输出单件≤1MiB；无子进程/网络/动态 import。唯一输出目录固定为 full_theta_identity_receiver_v1/actual_one，存在即拒绝覆盖。失败记录正常写 FAILURE.json 后抛出，正常只写 RESULT.json。ROOT 必须核原同一会话终态、完整输出字节及实际检查计数，才能称这个阶段执行通过。
