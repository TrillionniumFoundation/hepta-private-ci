# L2恢复实现准备

本目录为全新任务；原 full_theta_phase1_restoration_v1 负结果不变。复用原1a295681260-d253-ed9的48 native F32 VJP，新VJP=0。ROOT独立正常接收105件及48原文件身份后才准执行；普通metadata dtype声明不等于VJP数学证明，新消费者仍逐词核finite/完整布局。

## 固定变化

ρ=127/1024，σ取满足σ≥||g||∞、127²σ²≥1024²Σ(hg)²的最小dyadic。全部2304个GᵀB重新计算。γ=ceilpow2(max(t0,max|A|))作t坐标及正目标归一化。仍16×16×291有限Hildreth、三个λ、24实际tree、三law、96κ/非退化、全部profiles、文本/域/实际F32编辑≤1/8。无eval/目标臂/新候选搜索。此版不加adapter/text mask，保留实际文本门。

## 精确范数

v=hg非零时v=M·2^(E−52)，E∈[-171,127]。M按18/18/17bits分a,b,c：
M²=a²+(2ab)2^18+(b²+2ac)2^36+(2bc)2^54+c²2^72。
五项各<2^37；单指数bin至多P<2^20项，int64和<2^57。CPU int64 scatter_add到5×299 bins，再转1495个Python整数并重构Q=Σv²·2^446。零v（含负零）先排除，不给它补normal隐藏位。没有浮点norm或平方根准入。

这是48P坐标和5倍整数scatter，避免每坐标Python大整数循环；不保证用时。σ完整扫描固定292个指数[-149,142]，有理核当前幂和前一幂；不是超参搜索。

拟8个小固定功能fixture检零/正负/ρ边界/最小hg/最大F32/混合指数，Fraction直接平方为独立对照。源码未执行，结果未知。所有费用计入同一新合同，不改变原三λ科学菜单。

## 资源与未闭合

以原180CPU/240wall工作、189CPU/250wall发布、1GiB cgroup/swap0/单CPU/nice15准备；ROOT审后冻结。48梯度不重新生成或复制158807616B输出，但所有完整SHA读取/消费计费；新整数工作不能视作免费。资源不足保存正常包装的未完成前缀；只有publication不完整才标发布UNKNOWN，不删除未完成端点或增预算。

原最小receiver现已正常完成：job1a295956bfb-d253-1076，ROOT接收4261B/SHA57df26d1438dd29c626c39b2b4f6a046eee2a4e17bc571a021e79351eee59313，原结果338492B/SHAe0ed05a7e0c8945df0cf9e0b40b2515f4c49d3aef9f666df5c9a723d40ea56ed。最终INPUT/binding据此固定旧48VJP身份，未把该接收说成VJP或Gram数学证明。新源码仍未import/AST/compile或科学运行。Colab已读private child 60wall/45CPU/4MiB/no真实cgroup不兼容；ROOT dispatch前复核资源。原UNKNOWN不重放。

官方接口仅用于静态核对，实际固定Torch2.14.1+cpu仍须运行前验证：
https://docs.pytorch.org/docs/2.14/generated/torch.Tensor.view.html
https://docs.pytorch.org/docs/2.14/generated/torch.Tensor.scatter_add_.html
采用eager CPU，无TorchScript/CUDA或新autograd。

投影dual诊断另建纯有理小包，先冻结来源/运算预算再由ROOT执行，不混入新模型实验。

