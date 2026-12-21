# 当前 NDU cubic64 的真实 HIA 原生对照

## 已完成结果

18 个固定算例全部通过独立参考、HIA VM 与真实 x86-64 native 返回值对照。ROOT 对两个角色的四套观察逐项比较，共 72 个返回值全部一致：36 次 VM、36 次 native、0 warmup、每例 1 次调用。两个角色使用同一 ELF，结果为 unchanged；未执行 adopt，未声称性能改进。

数学对象是 F(u)=9u/8+u^3/64，CE=mean−variance/4。unsigned 三参数 ABI 接收 p,a,b∈[0,65536]，返回 floor(65536·F^-1(CE))。原程序的 3 blocks、284 operations 通过实际全程序准入。规范化前后 JSON 值完全相等。HIA direct 产生 9611 字节机器文本、21912 字节共享 ELF；函数帧 2400 字节。使用 GNU ld 2.42 链接，没有 LLVM、外部 assembler、C/Rust codegen 或解释器执行替代 native。

实际 evaluation 作业 1a298e856b5-d253-3d3b 正常 exit0，完整输出持久化且 termination_confirmed=true。原 Core admission 与 encoding_check 均在其声明范围内通过。后者重新用同一后端完整生成并比较字节；它不构成独立 ISA 语义证明。

## 独立参考与失败修复

原准备作业 1a298cb0d66-d253-3af0 因把 manifest 的 124 个载荷误记为 125 项而 exit1，保留于父轮。修订仅将检查改为 len(files)+1 等于原接收记录的 125 个物理文件，保留所有完成标记和身份检查；原目录未覆盖。

新准备作业 1a298dd92b0-d253-3c67 正常 exit0，完成 18 次独立 Fraction 二分、288 次比较以及 3 组真实既有局部值核验。输入两遍共 2727806 字节，1304 项准入/算术检查，0 新 Q80 搜索、0 Core/native/model 调用。工作 CPU 0.073985 秒，wall 0.085437763 秒。

三个真实局部记录分别来自历史 d082 点的 continuous_q、fine64_q、legacy_hamilton16，同一 context 0、同一 18 叶组。host 使用全部原有理值与权重恢复 CE，只将该标量 RNE 到 Q16；native 此处计算 inverse，不再次扣费或重复风险聚合。两个连续/精细离散记录均给参数 45625 和返回 40343；legacy 记录给参数 45651 和返回 40365。历史点仍为 79/96，并未取代当前接受点 5f668 的 80/96。

RHS RNE 加 native floor 的解析误差满足 −13/(9Q)<output−original_root≤4/(9Q)，Q=65536。真实连续记录的最终输出略高于原根，因此不能称为原根的统一下界。这一行为与双侧误差推导一致。

## 验收范围与成本

完整成本账目为 439424 字节，经 7 页完整接收且 SHA 一致。它保留 1981 条服务历史项，只有 4 项工具记录明确归属本 context：candidate、Core verify、emit、encoding verify，耗时合计 1113810616 ns；不能把 1981 项当成本次执行次数。两次 native 子进程 wall 合计 177545727 ns；evaluation 到报告 wall 为 2452364133 ns。

外部 discovery/model 成本未独立测量，full_search_cost_complete=false；基线与候选同为 21912 字节，improvement_ratio=0。小样本的 ctypes 调用耗时不用于宣称端到端加速。

本次闭合的是当前正域局部 inverse 的固定菜单功能接线。全树带符号 NDU、原始四模态 encoder、tensor/GPU、训练梯度、全局最优性与端到端收益仍按各自合同推进。当前 unsigned Core 超过独立单函数 64-op refinement 子集；284-op 程序成功直接生成并执行，并不改变那个独立证明子集的适用范围。
