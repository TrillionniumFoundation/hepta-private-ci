# 同一 P15 受限 SSE：共享 f64 QR 候选与精确验真协议

状态：仅源码、原输入字节闭包与执行前合同。尚未编译、求解、运行精确 checker 或调用模型。以下成功门槛不是已通过结果。

## 1. 固定问题与信息预算

原四个 Cell 4–7，每 Cell 2560 行、23 列保存设计，前8列为X、后15列为Z，目标逐字使用原y。两个有效gain为物理列6、7，均受原binary64常量1e-8的精确有理值约束。仍优化无ridge的SSE；mask0/1/2/3表示不固定、固定gain0、固定gain1、两者固定。自由gain不得裁剪到边界。

这些行来自原32个已曝光样本的80步内部collocation。y由标签驱动的解析输出梯度、固定读出逆问题和内部状态构造，不是外部agent teacher新轨迹，也不是全链无梯度目标。官方旧test已曝光，不能把同文件其余行或改名文件称为新盲测。

INPUT_CLOSURE.json SHA256固定为d8d20a28f0515c316c854cc48542a38a4eaab37a8fb0f386f66d52b33e331a63，原PACKAGE_MANIFEST为8a44f2651088dad16db47c81368fb810fc4c12898d7c5e0941eb5e6ba106d581。输入准备只解析NPY头、检查有限数编码并拼接原8字节词；原X/y与COLLOCATION_ROWS的20480个片段比较通过，0浮点特征乘积、0目标/求解/模型。四个491520B行文件和67份参考原字的身份见该闭包。

## 2. 正交消元与固定数值规则

记物理设计A、目标y、系数theta。采用二的整数次幂缩放：
Abar_j=A_j·2^(-e_j)，bbar=y·2^(-e_y)，u_j=theta_j·2^(e_j-e_y)。

指数由原列最大绝对值唯一确定，使非零最大值进入[1/2,1)，且|e|≤500。零特征列、subnormal最大值、非有限或超范围均拒绝；全零目标可用e_y=0。每个缩放标量必须反向缩放后与原值逐位相同，包括有符号零，不静默丢失subnormal信息。

固定F=(0,1,2,3,4,5,8,...,22)，G=(6,7)。只在21个F列内部做确定性列主元Householder QR，并列范数按原列编号。两个gain与目标作为三个附加RHS同步投影，不混入F置换。实数中

Q^T [Abar_F Pi, Abar_G, bbar] = [[R,C,d],[0,H,z]]。

同一个R解Rv=d、RT=C（三个21维RHS）。给定缩放gain g，非gain最优坐标beta=v−Tg，剩余目标为||Hg−z||²。直接保留投影尾部H/z，避免显式K_GG−J^T K_FF^(-1)J的消减，不形成逆矩阵。

mask0在两列H上再做QR；mask1/2固定相应gain后做一列投影解；mask3两gain均固定。随后按原列置换回填、二次幂反缩放恢复23系数。缩放边界ell_scaled=ell·2^(e_g−e_y)，须反缩放逐位等于原ell。首次执行前core-v2只补此检查；原core-v1及307字节插入差分保留。

范数采用缩放平方和，点积采用Neumaier补偿。数值秩门槛固定为64·(2560+23)·f64::EPSILON乘相应原块最大列2范数；gain块以投影前的gain最大列范数为参照，不在失败后缩小阈值。该规则是工程拒绝条件，不是精确秩、条件数、区间误差或任意输入稳定性证明。没有jitter、伪逆、容差重试或精确oracle回退。

## 3. 实际候选与独立验真

Rust只读四份行输入，不打开oracle。每面先写真实184字节系数，再写f64 residual/SSE/rho诊断、共享QR、尾部及实际计数。16面全保留，包括不可行面；数值失败保留对应状态。NUMERICAL_OUTPUT_COMPLETE只表示预定数值工作完整，不是精确资格。

独立Python checker从原K/q/c及真实输出theta用Fraction求值，不导入核心或原求解helper，不分解/拟合/生成目标。原整数表示A_ij=V_ij/2^d_j、y_i=Y_i/2^d_y，K=V^TV、q=V^TY、c=Y^TY，令w_j=theta_j·2^(d_y-d_j)，则

SSE=(c−2q^Tw+w^TKw)·2^(-2d_y)，rho=q−Kw。

原oracle的面内自由坐标rho须全0，active gain须恰为原ell。实际active gain位相等时，delta=w_f64−w_oracle，独立核

SSE_f64−SSE_oracle=delta^TKdelta·2^(-2d_y)。

普通浮点theta不要求rho严格0；实际精确KKT、参数误差、与原舍入系数的ULP距离如实报告。

## 4. 首次执行前固定的资格门槛

每面必须满足：

1. 实际23系数有限、尺寸及覆盖完整；active gain位等于原ell，不修补自由gain。
2. 实际gain合法性与原同面f64分类相同。
3. oracle全部系数、scaled weights、rho、SSE与原矩精确相符，自由驻点成立。
4. 同面二次型恒等式精确相等，face excess非负。
5. face excess≤2^(-40)·max(1,原物理target energy)。这里的1使用本问题原单位，不是对任意单位缩放的不变门槛。
6. 缩放自由正规残差比≤2^(-32)。分子为自由坐标||Abar^T(bbar−Abar u)||∞，分母为||Abar^TAbar||∞||u||∞+||Abar^Tbbar||∞。均由原矩和实际theta精确计算；分母0只接受分子0。这不单独证明参数前向误差。
7. 四面只按实际合法候选的精确SSE选最小值，mask作平局顺序；须仍为原选面，实际U严格低于原8列无约束下界L。旧下界和原证明记录继续保留，不称本次重求旧下界。

以上是本固定任务的工程资格，不是精确最优性或通用数值定理。首次实际结果无论成功或失败都保留，不按结果调阈值。

不预设普通f64与原oracle舍入系数逐字相同。若不同而全部门槛通过，结论仅为原固定SSE上经精确评价的f64候选，CE仍Unavailable。即使四份选中系数相同，还须连同原226 profile、其余134参数、输入和原转换语义的完整身份保持一致，才可引用旧native CE；checker的四份相同标志不是新模型执行收据。

## 5. 覆盖、失败、部分结果与成本

核心成功须实际记录245760输入标量、8个QR、92次反射、12个长RHS、4个两gain短RHS、16面完成、368个系数、40960行直接f64 residual。8次单gain标量解来自固定mask路径，其乘除/点积另计。checker成功须实际完成4个Cell、16面、32次全矩求值、16次二次型和368系数解码。失败不填计划数，计数门到达与后检完成分别记录，Python -O明确拒绝。

新输出目录create-only，已有目录不能在异常处理里写入错误收据。非有限、秩拒绝、来源变动、资源超限或精确检查失败均终止资格，不调参、不自动重试。保留原始文件、错误和真实计数前缀。

若checker发生结构异常，execute尚未返回时终态RESULT.cells可能为空；已写cell/face文件、book计数和stages仍是实际部分输出。归档必须按输出目录完整枚举，不能只按cells字段收集，否则会丢失失败前证据。

Rust阶段Instant记录wall；runner另记录实际user/system CPU、wall和峰值计量范围，checker另有CPU/wall。输入/缩放、QR与回代、f64诊断、精确验真、哈希及写盘分开保留。Fraction与f64的操作attempts均不是CPU指令，不能直接当等价bit成本。最终小控制文件的序列化位于内层时间戳之后，外层总计必须包含它。

## 6. 同质量BP比较的边界

旧唯一同226/92坐标BP运行固定24步、lr=.01，原32已曝光样本。endpoint24 mean CE为0.9275535873021395，原direct为0.9382032984669352，两者均21/32正确。固定24步是原计划，不据新比较倒推最早过线步、推算早停CPU或再选checkpoint。

本次优化固定设计SSE，BP优化整网free-forward CE，目标不同。以后若比较同CE质量，预先固定该已曝光诊断门槛为mean CE≤0.9382032984669352且正确数≥21/32，并报告32个配对差；这不是泛化保证。新f64向量若变字节且未有授权forward，则该CE门槛Unavailable。

可定位普通f64生成与Fraction验真的成本比例；不能把纯kernel时间与旧BP含800次forward/768次VJP的总CPU直接称端到端加速。目标生成、原数据构造、拟合、owner当前性复核、转换/forward与验证范围必须明确，历史未隔离计量不得填零。

## 7. 冻结入口与尚未执行部分

- source-v1/f64_shared_qr_v1.rs：core-v2原字23051B，SHA add54da65925553c0b191f2d3d848f45d6c0028b47b717ca8a2bab96dc3f53d9。
- source-v1/check_f64_shared_qr_v1.py：25883B，SHA068e9acba7f0752c63e0fd8d9076fe1dc0dd5ec8c8a196c186ce0126648600e0。
- INPUT_CLOSURE.json、reference/original-sse/：原矩、全16面、原输入及协议。
- COST_SCOPE_20261221_ZH.md：解释原保存阶段，0新数值执行。
- EXECUTION_PLAN_V1.json：仅拟议有界事件；实际资源/工具链/ELF确认及root授权前不执行。

当前完成的是源码与字节准备；不宣称已编译、数值稳定性已实测、同质量速度优势或生产owner接线。原精确结果与旧BP结果保持各自身份。
