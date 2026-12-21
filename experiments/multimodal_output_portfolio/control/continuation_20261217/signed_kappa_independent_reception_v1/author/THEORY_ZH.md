# signed-κ norm2d 完整结果的独立接收范围

唯一原科学作业是 1a29655ea98-d253-1a6f；其正常终态、原 INPUT、57 件完整清单和 50,010,377 字节均作为固定输入。本接收器不生成候选，也不把 producer 的 PARTIAL_RESTORATION 当作已独立证明的结果。数据接收正常与全部科学门通过是两个命题。

## 1. 原始身份与算术层次

原科学 INPUT SHA256 为 15c2cb9cd1ad25784e2b53ca6d16bb8e62e8bd77a21b3e9f022d08796985821c。12 个原科学源只读字节，不导入。identity_data.py、rational_data.py、media_data.py 沿用既有正常接收器的原字节；新的 signed core 相对已审原件仅增加 proposal schema 和 norm/phase 标记。完整前像与 diff 一并保存。

所有原件检查规范绝对路径、常规文件、完整长度、SHA256 和读取前后状态。结尾再次读取已消费依赖，防止使用过程中发生变化。这个证明是原件的内容身份，不扩张为外部原始数据采集认证。

每个 checkpoint 有 P=827123 个 F32 参数。四个保护块 adapter_w、adapter_b、head0_w、head0_b 共 291920 词，直接逐字节与 θ0 比较，包括负零；不能以“加零后仍近似相同”替代原字复制。其余 535203 词按原次序独立重建：F64 λD、F64 加 θ0、box4 投影、软件 ties-to-even F32 舍入。固定 λ 为 1、1/2、1/4，不能融合乘加。

有限 F32 可精确写成整数乘 2^-149，所以实际编辑平方和是整数乘 2^-298，可以直接与 1/64 比较。范数超界是候选的失败门，不是数据接收必然异常；只有原字段与重算不符才构成接收错误。三端点合计核 875760 个保护词、1605609 个自由词。保存的 6616984 字节方向是完整绑定输入，本接收器不重证它来自 48 条原生 VJP 的正确收缩。

## 2. 三 law、真实媒体与公共分区

θ0 与三个候选共 32 个训练档案全部重新解码，包含 2432 个实际 payload 和 32 个训练目标。媒体字节与旧结果相等时也不跳过解码。原文本字节编辑质量、采样均方误差质量、反馈顺序与失效状态保持；不读 heldout payload、不重新做 encoder 或神经前向。

把保存的五个 F32 policy 词解释为精确有理数，并对合法动作归一成 p。五动作完整时，continuous_q=(1+11p)/16；fine64 使用原 K=2^60 Hamilton 整数分配，q_j=(K+11n_j)/2^64；legacy_hamilton16 先给每个合法动作一个单位，再按原最大余数及 tie-breaking 分配剩余单位。全部 count、73 叶概率和机会核按原定义重建，不能用 softmax 实数代理代替已执行 F32 law。

每个无条件模态质量 Q=Σ_i μ_i φ_i，由独立解码的 φ 与精确叶概率 μ 重算。每候选保留 3×32=96 个原 κ 位置，包括失败和不可用项。公共分区不会额外贡献一个 ΔQ 数值项；它另影响递归 NDU、域和可实现性。

同一 θ 的八 context 使用同一个 public-key actor 表；不同 θ 之间必须重置。保存整个 cohort 的 root 等价类和跨 context 的 child 成员，不能按 root 拆开非法 alias 来凑出嵌套过滤。遇到跨 root alias 时先保留完整原成员信息，再报告边界；不可用 profile 不能抹去结构记录。

三个原 profile 全保留。保存的 80 位 implicit 根区间通过原多项式两侧不等式核对，不新增求根搜索。mean 和方差公式使用原有理定义。旧 entropic exp/log 的范围仅继承原证书和已检查部分，不冒称此包新增了严格超越函数证明。

## 3. 保存 A 之后的模型证明

A 是 proposal 保存的 48×48 F64 收缩矩阵，每个词用精确有理值解释。接收器重建其后全部 195 行、97 变量和尺度变换，不独立证明 A=GᵀB、native norm、VJP 或神经前向正确。

原科学缺口 d_i=κ_i−Q_i(θ0) 保留符号。对保存的最小 F64 上端 dbar_i，核 nextafter(dbar_i,−∞)<d_i≤dbar_i；文本行 d_i=0。fine 只在提案模型中复用 continuous 行，真实 fine 质量仍单独检查。若 ||c||_1≤1、t≥0 且 dbar_i≤−||A_i||_∞，则 A_i c+t≥dbar_i 对整个模型域成立，所以该 solver 位置可保留为零行；原科学行不删除。A_i=0,dbar_i>0 绝不能删掉。

正 dyadic γ 与 t=γτ 的 2401 次转换、195 条行的原尺度和正 dyadic 行除数逐项有理核对。195 行包括 96 弹性质量位置、96 个系数正负部分非负约束、L1 约束及 τ 上下界，不含硬 Ac≥0。正行缩放保持交集，不意味着有限 F64 Hildreth 轨迹相同或加速。

清理后 c 的精确 L1 必须≤1。令
t_req=max(0,max_i(d_i−A_i c))，
tbar_req=max(0,max_i(dbar_i−A_i c))。
分别核 t_req≤t0 与 tbar_req≤tbar0；两个 flag 不合并，也不短路实际端点。使用精确有理 witness，不凭空造一个 F64 τ 上端。

任意 w≥0、Σw≤1 给保存模型的弱下界
max(0,wᵀd−||Aᵀw||_∞) ≤ min_{||c||_1≤1} max(0,max_i(d_i−A_i c))。
这是对每个 c 加权原弹性行，再用 L1/L∞ 对偶不等式。最后保存的投影乘子经原行除数转换和正规化只构成一个可行 w，不宣称最优 LP 对偶。上界使用当前合法 witness；若它未通过原 t 界，仍可用 c=0 的 anchor。9312 个有理乘积覆盖该 primal/弱 dual 记录，所得区间不是真实 codec 质量或 NDU 的最优值界。

16 个保存迭代只核完整向量、非负 multiplier、外层 τ 步及标量一致性，不重演 49920 次行访问。Torch cleanup 点积字段保持原数据身份；实际模型判断采用独立精确 Ac，而不是相信保存的 rounded residual。

## 4. 真实 filter 与尚未满足的约束

H=max_i(κ_i−Q_i)_+、S=Σ_i(κ_i−Q_i)_+，原 θ0 的 H0>0。实际保护字节、L2≤1/8、文本、全动作、域及完整性通过后，候选还须满足：
H≤H0，且 H≤15H0/16 或 S≤S0−H0/16。

这个条件严格改善字典序 (H,S)：若 H<H0 已成立；若 H=H0，H0>0 排除了第一分支，第二分支给 S<S0。固定三候选按 (H,S,实际编辑平方范数,index) 排序。不存在因此证明连续参数路径可行或无限迭代收敛的结论。

本科学合同没有额外 θ0 nonregression 门，它仅诊断；CELL_EXIT、PARTITION_CHANGED 和两个 proxy flag 也单列，不暗中否决实际原门通过的端点。θF 必须由被选端点全部原门通过才可标记。数据接收正常不启动目标臂、heldout、自动采用或部署。

## 5. 分阶段观测只能证明什么

正常完整日程是 15 种 phase、214 个 scope、428 个 begin/end、430 个 snapshot，最大嵌套深度 3。核每个 id、parent、label、栈、正常闭合，以及 PROGRESS 和 RUNTIME 的完整共享摘要。recording_failed=false 单独不足以证明完整性。

56 份 norm record 包含 8 个 fixture 和 48 个 native 声明。固定 83720 个整数 bin 只核形状、界和保存分数表示，不从原输入重算 bins，也不加权重算总和；日程检查不能代替 norm/VJP/Gram 证明。

时段仅为两个保存 F64 观测值的精确有理差。嵌套 scope 的时段 inclusive，不可当互斥开销相加；ru_maxrss 是进程累计峰值，IO counter 不是字节数；多次调用顺序采样，并非原子时钟。新包不重新测量过去时间，不以时间调候选，不从一次完成结果推断旧超时原因或性能因果。

本包的完整正常分支要求实际 428 个边界全在。任何接收错误均保留原记录及失败前缀，不能强填正常计数。原 signed v1 的失败 prefix 仍由其独立接收器保留，本包不改判旧失败。

## 6. 有穷资源和失败出口

工作限90CPU/140wall，发布保留到99/100CPU软硬限与150wall，服务155秒；原1GiB真实cgroup、swap0、单核CPU0、nice15保持。单文件8MiB、总输入读取768MiB、4800万检查、总输出32MiB。完整 source cap 为131072字节，不套旧65536硬帽。六源256394字节，新task只stage六源、INPUT、MENU、BUDGET和完整原terminal，共10件280751字节。原科学和银行文件就地只读。

正常输出9件：ADMISSION、PARAMETERS、MEDIA、RATIONAL_AND_QUALITY、STRUCTURE_AND_DECISION、REPRESENTED_MODEL、PHASE_OBSERVATIONS、RESULT、MANIFEST。RATIONAL_AND_QUALITY 保存所有可复用的独立叶质量与三law概率，供以后固定数据分解；本包不执行该分解或追加候选。

普通不一致或预算失败尝试保存 FAILURE 与 MANIFEST；硬杀或早期准入失败可能只剩外部终态/部分前缀，不能虚构完整接收。正常接收保留科学负结果或部分恢复；它不意味着所有 κ 已闭合。本包没有新的模型、encoder、VJP、solver、norm kernel、超参数搜索或全局最优声明。
