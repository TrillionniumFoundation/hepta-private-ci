# HIA 原生四事件 NDU 风险节点：D=1024，SOURCE_ONLY

本版实现原 signed F 的一个有限条件风险节点。它不是完整递归 NDU、H 求根、训练反传或 portfolio 最优化器。四行必须是同一条件下的联合输出与随机成本事件；没有把原 image/speech 任务混合宣称为同步多模态 law。

前驱 D=16 联合矩实际已完成28项，完整63原件包为 8a234991575476621a342959392247ff579d2e78（979108 B / 63c479b58b49d98dfcb0da65f02f5f1fcee6a247c66253e7b3858797da2489c3）。本版没有继承该 PASS；新源码尚未 AST、import、assemble、emit、compile、ctypes 或参考算术执行。主数学稿 70078ad791dfeff9bb45a73132556601641deb5e 已全文保留。

## 原目标与整数安全

固定 D=1024，输入28个LE u64，分别是 p[4]、alpha[4]、L[4][4]、C[4]。前24字≤D，成本≤D/4，两份质量和各D。真实量全部除以D，特别是成本C_j/D与质量使用同一事件j。

T_j=Σ_m alpha_m L_jm+D C_j，
M1=Σ p_jT_j，M2=Σ p_jT_j²，V=D M2−M1²。
均值为−M1/D³，方差为V/D⁶。全部模态与随机成本交叉项保留。

入口先长度、再逐字段范围、再质量和；所有矩算术在合法域后进行。T≤5D²/4，M1≤5D³/4，M2≤25D⁵/16；D M2和M1²≤25·2⁵⁶<2⁶¹。V的精确非负恒等式是Σ_{i<j}p_i p_j(T_i−T_j)²。因此 checked subtraction 不下溢，N=D⁶+V≤41·2⁵⁶<2⁶²。另有紧界N≤89·2⁵⁴，本版没有为此更换目标或放宽域。

原生HIA用31组显式 const/add/square/compare.le/select，从bit30到0计算 k=floor(sqrt(N))。每次试探<2³¹，平方<2⁶²，始终在u64内；N≥D⁶保证k≥D³。随后按非负顺序 A=4M1+(k−D³)，输出A+1和A。A=0合法。

原F=μ−(sqrt(1+v)−1)/4的闭区间为 [−(A+1)/2³²,−A/2³²]，宽2⁻³²。这等价于(D³−4M1−k−1)/(4D³)到(D³−4M1−k)/(4D³)，并未在u64中直接计算负数，也没有wrap negate。

## 真正原生路径与API

单函数v9 Core，7个blocks、382个显式ops。输入224 B、输出96 B，12个输出word依次为T0,T1,T2,T3,M1,M2,V,N,k,A+1,A,2³²。计算和验证全部完成后才作12次store。

公开API保持 assemble_program → emit_program_machine → compile_program_machine；foreign_buffer_exports=((ndu_joint_risk_d1024,224),)，Core readbuf/mutbuf→u32，C ABI pointer,u64,pointer,u64→u64。编译仍为kind=shared、linker=ld、parent_death_guard=True、timeout_seconds=20。原核不调用host sqrt/f64，也不接收主机预算的T、矩、k或F。H保持未调用、未修改。

独立参考只用于比较：以Fraction直接构造联合Y和中心化variance，再每个合法case执行一次stdlib math.isqrt。worker和owner保存行重接各20次，预定host isqrt合计40；这不是native计算的替身。参考从不进入native输入。所有大整数输入和保存输出word使用十进制字符串，避免经binary64 JSON解析失真。

## 冻结32项菜单

前16项合法law是已审D=16表的精确分母放大，涵盖零、最大常量、同边缘不同协方差、独立事件、两种正law、随机成本、成本抵消、单点支持、四个分配顶点、内部组合和offset1/3布局。

另4项合法输入：正variance但整数根仍为D³；第一整数根增量D³+1；不在旧1/16网格的内部表；达到payoff范围最大variance的两个等质量事件。这些是预先固定输入，没有运行或据结果筛选。

10项Core拒绝保留：4种字段越界、2个u64最大值、2种质量和错误、输入223 B、输出95 B。2项ABI拒绝保留：源长度225超extent224；真实存活source+8与输出96 B重叠。没有伪造指针或越过实际分配来制造拒绝。

新caller保留调用前真实source/destination mod8到PROGRESS与ROWS；offset1/3布局是否形成实际非对齐地址须看这些原始余数，不只看case名字。完整源/目标分配及canary前后字节全部保留。

## 前缀与工作计数

预定完整路径是32次native调用，20个合法风险/isqrt成功返回，10个Core拒绝和2个ABI拒绝；每个成功风险的源路径有31次bit试探，合计620。该bit计数是冻结源码路径计数，不是硬件指令跟踪。未返回的native调用具有未知的部分bit工作，不能报零。

attempt在C调用前立即记，completed在返回后立即记。status0才增加成功风险/isqrt计数；参考isqrt attempt/completed在真正stdlib调用前后分别记。行先进入report，再追加ROWS。任何保存、编译或检查失败都保留已有原始前缀，后续不把计数重置成0，不重试或补造成功。所有32项继续保持固定菜单，数值不符会保留原行并使最终失败。

## 资源与实际准入

沿用已审单owner/worker，不新增执行层。每进程CPU60/65秒、AS1GiB、文件4MiB、FD64、单核、nice15、core0；worker wait70秒、回收3秒，资源并非aggregate cgroup测量。Core/text各64KiB、object256KiB，完整工件读回接受上限64MiB；这些不是磁盘空间预留。新目录只允许一次exclusive创建；LOCAL_REQUEST是尚未派发请求。

工作区在最后四个辅助文件写入时断线，apply_patch明确返回首个REPOSITORY_SOURCE_PINS.json写入失败。新源码的完整原文与freeze已在函数存储封存并转Git；未声称断线后的本地全部8件已成功落盘。实际之前应从本完整包按pin恢复，重新确认当前空间、固定checkout、Python/ld和全287源。不能把旧checkout PASS借给新的字节或环境。

## 误差与未解决边界

主稿给出同一固定四原子响应表的量化界441/131072，并可按实际逐行/精确矩误差收紧；原生区间再带来宽2⁻³²。量化若改变真实decoder的law、loss/cost或next-state，模型响应误差仍须另计。当前代码没有实现量化器或声称这些界已测量任何真实模型。

R376费用资格可能产生最多16个共分位段。当前4atom入口不能直接吞下它们，也不能截断/平均掉相关结构。未来16atom/zero-mass padding是独立版本；本版始终保留当前4atom和32项菜单，不提前更改。未提供全模态训练、H、q/ell、策略选择、泛化或性能资格。
