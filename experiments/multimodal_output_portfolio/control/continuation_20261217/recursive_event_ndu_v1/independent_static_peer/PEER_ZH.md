# 保存公开事件的递归评价：独立静态窄审

## 结论与原件

已全文读 `recursive_event_ndu.py` 的 277 行，以及 INPUT、PROCESS、合同/证明。准备源为 15,300 B，SHA256 `f87083eece5133520afb3303d1007e59ccd2bd54ae4973ca0412ef67393fe14a`，计算 Git 内容身份 `b46b2c5f8a9c17018ce0b915d0dccca0d517f8cf`。INPUT 为 6,289 B，SHA256 `ab177fe7c243289bad91750eaa81debd3571f53a8ee1aa6497c7a83f7d54ccb7`。这里的准备文件内容身份来自本地原字，不据此声称已独立从该 Git 对象获取。

所声明的固定 677d / 原 95899 floor / 三个预声明 profile / 两种评价信息 / 两层有限树域内，没有发现剩余静态数学或字段接口阻断。另做 36 项只读身份、字面与有限 Fraction 常数核；11 件实际输入全字与固定 pin 相同。本审没有执行/导入该源、控制器或模型，没有 AST、LP/DP 求解、exp/log、随机测试或远程运行，也没有计算新的 288 项递归评价结果。

## 算子的闭合域、单调性和误差

对非负条件权重且总和为 1，令 m=Σp x、v=Σp x²−m²，x∈[0,1]。由 x²≤x 得 0≤v≤m(1−m)。0≤α≤1/2 时，m−αv≥m[1−α(1−m)]≥0，且不超过 m≤1，故右端保持闭合域。

偏导为 p_i[1−2α(x_i−m)]≥0；这些偏导之和等于 1。因此该右端对全部子值逐坐标单调，在立方体内沿线段积分得到 sup 范数 Lipschitz 常数不超过 1。此证明覆盖本源各条件分布，包括概率按实际 reach 归一化后的分布。

h(y)=(1+dtβ)y+dtγy³ 严格递增，h(0)=0、h(1)≥1，故每个 rhs∈[0,1] 在 [0,1] 有唯一原像。h′≥1+dtβ，所以逆函数 Lipschitz 常数不超过 1/(1+dtβ)。第三 profile 的 dt=1/8、β=1、γ=1/8 给 h(y)=9y/8+y³/64、h(1)=73/64，常数不超过 8/9。mean 与 mean−Var/4 两项只得到不扩张常数 1，不能同称严格 8/9 收缩。

由于上述单调性，把所有子值分别取区间下端/上端，确实得到总体下端/上端包络。第三项子层以精确终端词为输入，两次相同 rhs 的 80 步二分给同一宽 2^-80 区间；根层双端二分的包络宽度至多 (2+8/9)2^-80<2^-77。源逐次核 h(lo)≤rhs≤h(hi)、区间宽度和 [0,1]，未用浮点根求解。前两 profile 不含逆函数近似，全部 Fraction 精确。

这里是有限已声明跳跃树上的算子，不是对连续 BSDE 离散化阶数、一般 g、全局优化器或共享神经权重的证明。

## 公开信息和完整物理 law

leaf_law 直接按固定 counts、原 chance 与 45 维 occupancy 形成 73 个正叶质量，总和为 1。该 source 的固定目录 all-complete，若 payoff 越出 [0,1] 或目录出现不匹配即拒绝；它没有替未知结算造值，也不意味着任意 FAIL/UNKNOWN kernel 已纳入这个目录。

graph_for 首先以列概率乘完整叶概率得到 joint mass，之后再按完整 first-public-key 分组、除以真实 reach。hidden_J 因而使用真实后验，而不是在每个后继继续沿用初抽签先验。同一公开键的物理 chance 别名也在分组内合并。

另一变体只在第一 continuation 揭示 J；根前没有额外 R_draw。它是显式的评价信息模型，不等于从根起已经知道 J 的实际控制者信息。当前只是对已固定列策略值作评价；如果以后用同一个 critic 做决策/DP，必须重新匹配控制者的信息，不能默认这两种 evaluator filtration 与部署策略的信息相同。

旧公开键和新 T 的完整 typed event framing 是否在真实运行中等价，仍需 T 的实际核验。合同已限定根初始输出不依 J、新 ROOT 的补充字段不据此产生新随机事件；本审不以 hash 当作新的隐藏特征。

## 费用、层数和比较范围

根只在根 STOP 的原净 payoff 与首次观察后的 continuation 值之间聚合；第一 continuation 聚合其剩余终端结果。同步 ACTION/OBSERVE/TERMINAL 记录行不会各自多加一次效用或物理时间。dt 是本次效用参数，不是测得的 wall-time。

原 reward_q32_raw / 2^32 已包含冻结费用；源只在终端使用它，不重复扣费。目标因此是原量化净 payoff 的新递归评价，不是原 entropic CE，也没有把本值提升解释成原 CE 接受。一般非平移不变递归算子下，把费用挪到中间时点会改变任务；本版已经明确固定终端扣费方式。

32 原 conditional quality floors 始终用物理完整 law，不用风险倾斜概率，也不加强成逐 J 的 floor。成功 p64 和全部错误选 A 的 occupancy/quality 与实际保存 AUDIT 逐项核同。八个输入条件递归值最后只做 1/8 算术平均，不在数据集混合处额外套一个 R。

只算成功与全 A 两个错误端点，并不能推出一般非线性递归目标在任意错误率下的上下界。源和合同已经显式保留这个限制；原线性质量 floor 的端点论证不因此失效，也不能被挪用为新 NDU 的端点论证。

mean profile 的塔式等式应逐根返回完整终端均值，是有用的执行后交叉核。早/晚透露 fixture 使用 R0=E、R1=E−Var/4，早 1/2、晚 7/16；确定子值的方差为 0，所以早透露可保持相同两期解释。这个特例不代表所有 profile 的信息偏好或生产实现。

## 接线与执行边界

11 件输入为实际 CONTROLLER/AUDIT、固定 public MAPPING 和八棵旧 677d 树；本次独立读回全身份。树成员的计算 Git 身份与已发表归档来源分开标注，没有把未上传成员冒称可 fetch 的独立对象。source 的树字段、profile 与 argv 绑定完整。

PROCESS 指定绝对 Python 3.12.16 以及 -I -S -B -u；源单进程自限 AS 256 MiB、CPU 60/61 s、work 100 s、alarm 110 s、单 CPU affinity/nice≥15。该 AS 限额不是 cgroup 或机器总内存保证。出版完成之前的 receipt CPU/wall 不是全程终态计时。

总输出 4 MiB 在写前核，并逐件 create-only/readback 与 namespace 核；硬终止或写入失败可留下不完整前缀，消费者须同时核正常退出和完整 manifest，不能单凭 complete 字段授予实际成功。当前全部结果仍待 ROOT 唯一正常执行；本 peer 不启动或重跑。

