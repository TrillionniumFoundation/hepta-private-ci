# Affine y,z 条件步：有限整数域实现合同
## 1. 本次增量
固定基线 6a6e9c0d5569af86f5b7842150af0e639d0d0be0，仅新增 affine_yz_step_shadow.rs、独立 tests 文件及 lib 的显式导出。旧 conditional 三 profile、recursive API、owner/WAL、九科学源码和默认权限不改。
已读根 AGENTS faa57cc0db48123e1011f1eb47692cd3bbbcfc3a；codex-rs、hepta-ndu、src 下的 AGENTS 正常 404。依赖不改，现有 pretty_assertions 已在 Cargo d92d388b0c5bd29552ed0b2719551af973b5cfc4。
本次只构造源码/静态证明；未 AST、编译、fmt、fix、测试或调用 H。ROOT 的明确禁止执行约束优先于 AGENTS 的本地运行建议。
背景仅引用一般 NDU 稿 36379dc312b6d3b3e73d632354f23522c8493995 和单调倾斜核稿 3e72041e5071daa29d0b6c345c4cdb805d09255d；本实现是线性倾斜的隐式有限步，不冒充后一稿的指数倾斜或连续 BSDE 精确解。
## 2. 精确数值域与费用时点
记 s=2^16，Q=s²=2^32，M=10^6。最多128行、1..4创新维、完整可见 history≤4096字节；行 ID 唯一且非零。所有公开 digest 只作等值承诺，不证明来源或控制权限。
原生整数 P_i、K_j、E_ij、B 分别表示 Q16 的 p_i=P_i/s、κ_j=K_j/s、W_ij=E_ij/s、β=B/s。
0≤P_i≤s、ΣP_i=s；|K_j|≤s/4、|E_ij|≤s、0≤B≤16s。不会对概率再归一化或对创新做隐式白化。
秒是时间单位：W 为 sqrt(second)，κ 为 1/sqrt(second)，β 为 1/second。n 是在左状态已知的整数微秒，1≤n≤M，Δ=n/M；RandomMacro 明确拒绝。
精确 moments 要求 ΣP_iE_ij=0，MΣP_iE_ijE_ik=n s³δ_jk。它们是整数等式；非零均值、非对角 covariance 或错 variance 均拒绝。
这个精确域不接纳任意微秒步：Q16 moments 的 dyadic 性还隐含 n 必是15625的倍数；实现由 covariance 等式检出，不近似调整时间。
continuation 区间端点、running rate r 的原 Q32 值均在[-64,64]；左右 fee 在[0,64]。r 是左可知的 utility/second，fee 和 continuation 是共同 maximize-utility 单位。
每行 ξ_i=v_i-c_right,i，故 X_i=Qξ_i∈[-128Q,64Q]。Pending/Unknown fee 连同物理概率0或倾斜概率0的行全部拒绝。
U 是新增左费结算后的步内效用，满足 U=Eξ+Δ(-βU+r+κ·Z)。报告值 Y=U-c_new,left 是一次显式可加的左端 utility jump；driver 的 y 是 U，不是扣费前 Y。
已付费用不作为本次扣项再次注入。它若影响未来财富、可行动作或预算，必须进入真实状态/目标；本模块不从 history 字符串解析出这些数值，也不假定一般财富效用具有现金平移不变性。
输入的 KnownAtLeft 标记仅是调用者声明；真实随机持时/owner clock 未认证。分支随机时长不能取平均后代入；应另建在可观察停止处组合的有限步，或明确的新宏步模型。
## 3. 有限步与比较
ℓ_i=1+κ·W_i=(s²+ΣK_jE_ij)/s²；每行显式检验 ℓ_i≥0。选定的 |κ_j|≤1/4、d≤4、|W_j|≤1 本已保证此性质，边界 ℓ=0 被保留而非删行。
由均值0得到 Eℓ=1，Z=E[ξW]/Δ，U=(E[ℓξ]+Δr)/(1+βΔ)。
固定同一已核 law、driver、费用与时长时，continuation 比较成立，supnorm Lipschitz 常数为 1/(1+βΔ)≤1；右端现金平移被此因子折现，新左端 utility jump 则在该步外相加。
输入区间只需包含同一 law 下实际的各行 continuation，不要求端点彼此独立；非负系数保证两端值包络。跨模型/创新坐标/费用或策略域改变不在此比较条件内。
有限原子通常没有 Brownian PRP。精确 ξ−Eξ=Z·W+R，E R=0 且 E[R W]=0；R 不强迫为0。返回每行 R 的区间，使用未舍入的矩，不能拿各区间端点本身声称零矩。
## 4. 分子、分母与整数上界（重新逐项推导）
写 running rate=R0/s²，new left fee=C/s²，ℓ 的整数分子为 L_i=s²+ΣK_jE_ij。
A=ΣP_iL_iX_i，T=ΣP_iX_i，B_j=ΣP_iE_ijX_i。区间端点按各系数正负选择，保留所有行。
ΣP_iL_i=s³ 且 L_i≥0，因此 |A|≤128s^5；|T|≤128s³；|B_j|≤128s^4。X 的128上界包含右费，未使用错误的64界。
直接通分后约掉一个共同 s，Y=N/D，其中
N=M A+n R0 s³−C s²(Ms+Bn)，D=s^4(Ms+Bn)>0。
三项分别不超过128 M s^5、64 M s^5、1088 M s^5，故 |N|≤1280 M s^5<2^111；D≤17 M s^5<2^105。β=16、Δ=1、v=-64、右费64、r=-64、左费64的解析例恰达到负 N 最坏值。
Z_j 的分子/分母为 M B_j/(n s^4)，mean_net 为 T/s³；R_i 的分子/分母为 (n s³X_i−n s²T−MΣ_jE_ijB_j)/(n s^5)。
R 分子的绝对值≤(128+128+512) M s^5=768 M s^5<2^110。带区间的独立投影包络仍满足此逐项界；它可能较宽，但没有舍去相关性所需的误差项。
moment 检查在总质量验收前的粗界也足够：每项 P≤s、|E|≤s、最多128行，MΣ|PEE|≤128 M s³<2^75。所有直接 i128 积/累加均在这些已检输入域内，最终分子组合另用 checked_add/sub。
## 5. 严格外向 Q32 与输出范围
不计算可能溢出的 2^32N。先作 n.div_euclid(d)、n.rem_euclid(d)，随后32轮余数加倍/进位，得到 floor(2^32n/d)及最终余数；上端仅在余数非零时加1。
正负数采用相同 Euclidean 规则，检查两端有序、分母正、checked 倍增/加法和最终 i64转换，不 clamp。余数始终<d，倍增<2d<2^106。
实际 |Y|≤256；|Z_j|≤128M/n≤128M；保守 |R_i|≤768M，所以 Q32 原整数均小于2^62。返回 interval 包含有限输入矩形域的精确有理结果，单个点端只引入向外1 ulp；区间相依性可额外加宽 R。
二层递归只在子输出区间仍处于下一步 continuation 的[-64,64]准入域时可直接组合，不裁剪越域结果。fixtures 中±1/10先外向，再接第二步，结果包住精确1/100。
连续 model、discretization、critic、owner evidence 四种 error_upper 始终 None；DENY_ALL。profile/input/evidence 摘要绑定原参数、全部 history、所有原行与结果，但不构成原始 law/metering 的认证。
## 6. 必要验收（当前均为未执行源码）
11个解析/边界叶涵盖：同两点边际反配对±1/10与Z±2；新左费/右费/旧已付history；非零均值/错covariance/质量不归一；零概率未知费用。
其余涵盖 RandomMacro/时长与数值域；二维有向正交基变换同步 κ、W、Z，Y=5/36；三原子非零正交 R；二层严格区间；达到-1280/17分子极值与-256无clamp；零倾斜行仍拒未知fee；history/identity/权限。
这些测试不把第一个微分方程近似步等同旧 exp(-βΔ) profile，也不训练权重、不拼接受共享θ限制的策略、不授权提交/重派。正式编译、测试与源后处理由 ROOT 的后续正常工程事件决定。
