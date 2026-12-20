# 切线 LP 证书的独立纯有理核验合同

本包只验证已经真实完成的 K16 LP 原件，不重新求解，也不计算新的 R、inverse、variance 案例或模型。作者没有运行、AST、compile 或 import 候选。ROOT 是唯一 launcher。

输入固定26件，共1992714 B：原catalog ZIP、原coupled matrix及其原独立审计、正常gap_link完整证据，以及新producer的源码/INPUT/ROOT_NORMAL/8实际产物。新producer实际链为 d59df6 → session6857 → 7031c2 exit0，8产物598164 B。正常状态、manifest、全部字节针、实际源码/输入绑定先独立核对；不以PREPARED推断成功。

## 独立性

没有导入项目源、producer、旧checker或scientific库。仅通用有界读取/JSON/分数工具从旧已审源静态复制，新的catalog解析、矩阵重建和dual核验在本源中实现。

原16个ZIP成员完整读回并核各成员SHA。从原controller public-history observations、原physical branches和payloads重新得到8 context、584叶及56个public continuation groups。F32 feature只以字节和指数位核验，构造public/actor key也用固定word，不执行模型或浮点forward。叶phi用Q32精确分数；32质量行直接按原叶chance和质量重建。

原232E和2112F保持；逐叶直接计算chance*(phi+2bt³)生成inner cut，root RHS直接为-2bt³，重建全部1088行，再加424个-x_j>=-1。原72flow之和与完整叶概率逐系数相等；所有quality预条件独立重建。完整exact矩阵摘要及producer保存的每一条新增稀疏行都必须相等。

## 不用float重新制造数值证据

源码用整数完成Fraction到binary64的nearest ties-to-even舍入：先确定floor(log2(n/d))，正常值按53位有效数舍入，subnormal按2^-1074量化，分别处理进位、符号和舍入为负零。然后生成标准hex字串，独立核对producer保存的数值E和预条件F矩阵摘要。

actual marginal hex由字符与整数移位直接解析成精确dyadic，不用float.fromhex或F.from_float。该解析用于232+3624=3856个marginal；没有在浮点域计算对偶残差。时间/资源元数据中的系统float不是证明算式。

舍入检查验证已记录矩阵的数值表示；有效全局上界最终仍只依靠原有理系统的weak duality，不依赖HiGHS的成功标志或fun精度。

## 对偶证明

对max c^T x、Ex=e、Fx>=f、x>=0，令y'=-eq marginal、z'=max(0,-ineq marginal)。对每个quality行，z=z'/scale；给对应9个flow equality的y加kappa*z。独立逐列验证424个等式 E^T y-F^T z=E^T y'-(F')^T z'，以及两尺度对偶目标相等。

独立计算d=E^Ty-F^Tz-c。每列epsilon=max(0,-d)，只加到其第3200+j个unit-upper行的乘子。重新计算全部424列，检查d_new=d+epsilon>=0和完整目标增量sum(epsilon)，同时核全部z非负。然后比较producer保存的y、z、before、epsilon、after和bound整份数组，不能只检查flag或某个小残差。

只验证全局上界有效，不声称LP exact optimal，更不声称原共享头NDU global optimal。

## 三profile和旧下界

下界仍来自已经独立正常完成的gap_link。本checker不重跑它的R，而是接收其完整正常字节证据，并核新producer复制的完整表。mean、MV、implicit分别核全部3个实数候选，共9个gap案例；Hamilton reference不作为该类下界。

每项重新计算selected_upper=min(old_bound,new_dual_bound)（只有implicit有新dual），以及[0,selected_upper-feasible_interval.lower]，核对整张实际RESULT表。不把upper-candidate.upper当作最优性gap的正下界。

## 固定资源与验收

512行源以-I -S -B -u运行，只含标准库。26输入和源码受总6MiB限制；单输入2MiB；stdin32KiB。工作25CPU/40wall秒，封装28/43秒，CPU30/31、AS512MiB、FSIZE1MiB、NOFILE64、CORE0、alarm45秒、单核、nice>=15。分数分子分母最多8192bit。没有重跑或预算增加。

固定工作：2344原矩阵行、1088cut、424unit-upper、32质量行、424尺度列、848修复前后列、3856dyadic marginal、9gap案例。binary64系数舍入请求上限50000；相同有理系数缓存，实际请求/不同值数分别记录。以上计数不冒充统计全部底层Fraction/native操作。

输出8件：ADMISSION、MATRIX_CHECK、NUMERIC_CHECK、DUAL_CHECK、GAPS_CHECK、RESULT、RECEIPT、MANIFEST。只有正常exit0、完整8件原字节回读、状态COMPLETE_INDEPENDENT_RATIONAL_TANGENT_CERTIFICATE才可接收为独立通过。失败必须保留失败前缀，不得据静态准备或部分flag推断通过。

## variance研究独立保存

另件RATIO21_VARIANCE_FLOOR_ZH.md给出原latent P21的30顶点、物理child variance的min30下界和public mixture线性惩罚。它已经过同伴命题审阅，但1920个新variance案例尚未计算；本checker完全不执行该新增科学菜单。
