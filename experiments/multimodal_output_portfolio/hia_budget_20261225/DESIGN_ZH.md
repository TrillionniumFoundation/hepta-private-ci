# HIA 的具体用途：真实 QVI 控制的整数预算转移

本核把已实现双输出协议中的计费与完成预留写成独立 HIA primitive v8。
浮点 encoder、QVI、critic 和图像头继续使用各自的数值后端。代码只处理纯整数转移，
不修改部署、生产权限、模型权重或任何运行中的 slot。

## 合同与功能论证

当前冻结实验的退出深度为 d=(0,16,32,64)，初始化1单位、每tick1单位、
每次controller调用1单位（含最终Emit）、两输出头合计2单位。第s个决策前已消费
`1+d[s]+s`。owner传入不可变总预算B、stage s、当前余额r和拟执行动作a。

函数先要求 B∈[4,71]、s∈{0,1,2,3}、a∈{Emit=0,Continue=1}，再要求
`r=B-(1+d[s]+s)` 且 r≥3。最后一个条件给本次controller和完整双输出保留费用。
Emit消费3并返回终止状态；Continue仅在s<3且余额足够支付本次controller、
下一段ticks与下一次controller+双输出的3单位预留时通过。下一余额为
`r-1-(d[s+1]-d[s])`，owner将stage加1。

每个有效Continue后都有r_next≥3，而且
`B-r_next=1+d[s+1]+(s+1)`，因此账本不变量可归纳保持。stage严格递增且至多3，
继续次数最多3；随后必须Emit。B=71时，四种退出费用恰好是4、21、38、71。
低预算分支只是在这个整数规格中的可行域检查；当前神经critic仅按B=71冻结，
此函数不声称它在较低预算下仍校准或最优。

返回值小于128表示Continue后的余额；128到195表示Emit后的余额加128；
UINT32_MAX表示拒绝。返回码不与成功余额重叠。所有减法都在大小检查之后执行，
所有加法的有效操作数有显式小范围，所以使用wrap原语不会改变有效分支上的实数
整数语义。非法输入返回拒绝码，不触发任何外部动作或更新owner账本。

这个纯函数不认证调用者提供的预算：owner仍须绑定自己的B、模型身份、当前stage
和已执行工作，在实际动作完成后才提交下一状态。HIA返回码既不是执行授权，
也不证明critic估值正确。已经计入critic条件矩的费用不能再作为第二次效用扣减。

## 资格与后端范围

`freeze_workload.py` 生成独立Python整数规格及冻结有限workload，覆盖所有可行
当前账本、各动作和账本/预算/索引错误。HIA程序不读取这些答案。
直接后端使用实际发现的x86-64 profile；不调用LLVM或外部assembler。
计划分别取得Core admission、同实现encoding check、独立供给ELF的有限profile
refinement，并执行完整冻结workload。只有实际回执才能说明这些步骤是否完成。

一个单unsigned函数、无循环、无内存、仅常量/比较/布尔/select/add/sub的程序，
在当前独立native checker声明的操作范围内。checker对Core与机器模型的一致性证明
和上述预算功能论证是两件事；它仍保留模型/solver、真实loader、stack和硬件假设。
有限workload执行不被改称全输入证明。初始同artifact baseline允许不变，目标用于
资格核验，未提出性能提升或净收益声明，也不进行生产adopt。

首次原始执行已完成，结果和仍保留的模型假设见 [RESULTS_ZH.md](RESULTS_ZH.md)。
