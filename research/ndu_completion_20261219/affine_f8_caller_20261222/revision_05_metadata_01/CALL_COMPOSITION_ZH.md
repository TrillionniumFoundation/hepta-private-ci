# f8 同 image 三调用组合：固定局部合同
状态：SOURCE ONLY；F7 R5 metadata01 的完整实际证据须由 Root 另行绑定；本文只给条件合同。
不预填未来H、publication、RESULT/PROOF/MANIFEST SHA或passed值。
## 1. 固定范围
原完整image为35798 B / 01f1c51157ff814e95eca3cc13c80cd35fe8a9fdba7bb1e162924cb36b701742。
f8范围[16276,19473)，3197 B / 2fdf8f0508f10bee3d303ddd723fe716478d359774e57252a779c647977672f0。
原Core12块40操作，首次出现SSA92个，frame2064 B。
静态字节边界映射含495条指令；这里只是读取字节结构，没有执行机器模型。
局部完整CFG为DAG，所有分支、RET和UD2都必须检查；不含新loop展开。
输入两个u64字，原私有实参表32 B，只读两个16字节槽各前8 B；返回8 B。
## 2. 精确窗口
b11：f6(v118,v119)→v120，局部2654/绝对18930，继续18935。
窗口[18888,18949)，61 B、9条；原first-encounter槽−1248/−1264→−1280。
b12：f7(v126,v128,v142)→v143，局部3033/绝对19309，继续19314。
窗口[19253,19328)，75 B、11条；槽−1312/−1328/−1376→−1392。
b13：f7(v136,v138,v144)→v145，局部3155/绝对19431，继续19436。
窗口[19375,19450)，75 B、11条；槽−1408/−1424/−1472→−1488。
均使用原未修改75 B/11条decoder，不能扩大旧profile。
三窗口全部MOV/LEA/E8及回读按独立参数顺序核对，不把source call行号冒充ABI证据。
结构上最多走f6及一个f7；b4精确抵消路径直接返回0，不调用任何helper。
## 3. frame与可观察字节
设进入f8的SP=S，RBP=S−8；固定分配后SP=S−2072。
每次E8前要求参数scratch=RBP−2064，返回scratch=RBP−1552。
E8写continuation后child入口SP=S−2080，必须按原SysV前提对齐。
f6已证私有上包4096 B；f7拟使用其完整caller上包8192 B。
相对S的最深子区分别为−6176与−10272，统一组合span12288 B覆盖它们。
这不是观测到真实写了这么多字节，而是条件合同的安全上界。
每次normal return只给出8字节scratch、精确SP/return word和callee-saved保持。
volatile寄存器及CF/ZF仍可任意改变，caller必须从实际槽中重新装入后继值。
child私有栈不假称保持；只投影掉返回后实际caller不可读的低于SP区。
如callee abort，外部返回表不得被写、caller续点不得到达。
整个text在执行期不可变且与result/组合可写stack分离；这是未实测loader前提。
## 4. 两个独立解释图
原Core以相同callee名称/全部u64实参取纯word abort/return摘要。
机器独立读真实实参槽，压入真实continuation，按逐字内存模型写scratch和恢复。
同一函数的摘要跨调用共享；不让source和machine分别选择不同返回函数。
最终需要比较所有输入下coverage、abort、返回word及外部可观察memory。
f8的不变整数/位操作沿原d3语义，CL count-mask、count=0 flags、UD2条件保留。
源码一般u64字等价不自动是对NaN/Infinity等所有IEEE输入的数值语义证明。
已有finite binary64源级加法定理有自己的有限输入前提；本片不重复或放宽它。
## 5. 不可省略的来源
f6消费原33件实际叶子完整原件及15查询对，不重放旧solver。
f7必须等待其真实完整原件：最终SOURCE_FREEZE、实际RESULT/PROOF、完整query/result及manifest。
R5 metadata01显式固定f7 SOURCE_FREEZE de72ddbe13c930f014b93f069d17e96e8044cf291250be3181cea25d97507a15；
这个SHA仅为F7 R5 metadata01源码身份，不能代替实际成功证据；F7 V1–R4实际未完成均保留，不能混用其结果。
实际f7须证明两cutoff不可达、所用f6总jam引理及完整frame/return/observable范围。
在收到并核验这些字节前，没有f8实际派发、没有qualified=true、没有实际H字段。
## 6. 仍未闭合
f8完整模型和18项资格源码保持R5字节；本metadata01仅纠正描述，实际资格仍须成功的F7 R5 metadata01原件。
public wrapper、f0循环、f1/f3 buffer访问、三缓冲区alias/memory均不在本片。
whole_affine、hardware ISA、原public lowering_refinement及生产采用保持false。
不改原image、不重编、不造owner、不更改installed或Final Native V3。
