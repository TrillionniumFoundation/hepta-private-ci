# D5 短历史精确 selector：受限实现与冻结资格合同 R0

本切片实现一个数值候选选择器：固定两条分量律、完整 episode 证据、先验混合权重 λ∈[1/4,3/4]、Q=2^bits、2≤bits≤24。它不创建 owner，不修改原 hazard-fit R0，不读取后来的反馈，不执行参数采用或状态迁移。当前状态是 **已写源码，官方 HIA parse/verify/emit、参考选择器资格、VM/native 均为 0 次**。

## 1. 最小数值入口与拒绝域

Python `exact_row(A, B, n, declared_t)` 要求 A/B 是正且≤1的 `Fraction`，分子/分母至多256位；其约分分母必须整除 D5=7,372,800。转换为 u=D5·A、v=D5·B 完全精确，不能四舍五入。n 是1..256的真正整数，declared_t 是0..5的真正整数；bool不作为整数通过。`select(tuple[Row], bits, incumbent)` 要求1..32行、总重数≤256、incumbent位于允许格点区间。

HIA 只消费已转换的整数帧，固定 u,v∈[1,D5]、n∈[1,256]、declared_t∈[0,5]，核对全部活动行、总重数、头字段及未用行全零。它不接受 Fraction、不做 GCD 或近似回退。**分母整除和 declared_t 仅限定数值表示与声明范围，不能证明证据确实来自某条原历史。** 合法代数夹具也在这一数值域内；真实 episode 的来源、独立性及重叠关系仍由原宿主证明。不能把 caller 声称的 t 当作原 owner 的观测计数。

原短历史模型的充分包含关系：固定 p 在[1/2,1]均匀，两 h 基密度为4(1−2h)、8h，相对于[0,1/2]上的 Lebesgue 测度；初始符号对称，第一步不作 hazard 转移。t≤5时每条隐路径的展开积分分母整除

\[
D_T=2^{2T+1}\operatorname{lcm}(1,\ldots,T+1)^2,
\qquad D_5=2^{11}60^2=7,372,800.
\]

路径求和、整数计数和线性基系数不引入新分母。t=0两分量证据均为1；第一步初始符号因子1/2包含在原 path oracle 中。本包含证明不把所有 D5 数值行都说成可达历史。

## 2. 精确选择与有符号 Horner

对格点 j，令

\[
N_i(j)=(Q-j)u_i+jv_i>0,
\quad Z_i(j/Q)=N_i(j)/(Q D_5).
\]

最终目标比较只用 \(T(j)=\prod_iN_i(j)^{n_i}\)。分母 \((QD_5)^{\sum n_i}\) 在本次输入的候选之间完全相同，故可以消去。实现没有 log、Fraction 或 F64 目标比较。

设 Δ_i=v_i−u_i。P初值1、S初值0；逐行先保留旧P，计算

\[
S'=S N_i+n_i\Delta_i P,\qquad P'=P N_i.
\]

归纳得到 \(S=P\sum_i n_i\Delta_i/N_i\)，负对数似然导数符号是 **−sign(S)**。S用规范的符号+幅值表示，精确0保持为0，不使用epsilon。两端导数决定边界，否则二分到相邻两个格点，最多 bits+1≤25次符号查询。因非平坦时 NLL 严格凸，相邻精确乘积比较给出整个离散网格的最优。完整平坦时保留incumbent；精确同分时先最接近incumbent，再选择较小格点。

## 3. 位宽、局部运算和存储

u,v≤D5<2^23，Q≤2^24，故N<2^47，n|Δ|<2^31。对最多32行、总重数≤256，

\[
P<2^{1504},\quad |S|<2^{1488},\quad T<2^{12032}.
\]

P使用94个16位limb；S数学上最多93个，实际分配94个并逐行要求第94个为0；目标乘积使用752个。每个limb用一个非负u64槽存放，所有写回limb≤65535。没有把752-limb值装进一个u64运算。

`d5_multiply_small` 使用三对角卷积，而非假设单列只有一个乘积。令B=65536；一个输出列最多3项 \(a_k f_j\) 加carry。归纳carry≤3(B−1)，故本列和≤3B(B−1)<2^34，全部checked u64加乘安全。结果的低16位写回，carry右移16位；额外两个高列和最终carry均必须为0，否则明确拒绝。源/目标区间固定且不重叠。加法列<2^17；减法用a+B−b−borrow，整个中间值非负且<2^17。

HIA的 `int.shl.checked` 只检查shift count，不自动检查被移出值。本实现唯一动态Q移位在bits已核2..24之后；没有用该指令承担大整数溢出检测。无符号 `sub.wrap` 仅用于安全地构造受后续范围检查保护的下标或select两臂；不会把它当精确减法的溢出许可。

| 工作区（u64槽） | 起点 | 槽数 | 数学内容 |
|---|---:|---:|---|
| P | 0 | 94 | 旧正分母乘积 |
| S | 94 | 94 | 有符号S的幅值，末槽必须0 |
| P_new | 188 | 94 | 新P |
| S·N | 282 | 94 | 有符号组合前幅值 |
| n|Δ|·P | 376 | 94 | 另一幅值 |
| 左目标 | 470 | 752 | 完整左候选乘积 |
| 右目标 | 1222 | 752 | 完整右候选乘积；只有一候选时全0 |
| 目标临时区 | 1974 | 752 | 乘法前独立源 |
| 查询记录 | 2726 | 50 | 25组word/sign code |
| 保留区 | 2776 | 16 | 全0，无权限或状态含义 |

工作区22336B；输入1088B；输出512B；调用者有效payload合计23936B。Core本体没有buffer.new、分配器或递归。源级最长调用链为f0→query→slope→multiply→get。按固定dc7参考lowering无machine plan的槽位公式，最大单函数frame2880B、链上frame和6160B；这是源级计算，不冒充实际编译后的frame资格。

## 4. 真实 HIA 语法与 ABI

固定官方仓库 `TrillionniumFoundation/Hepta@dc7c2d68440cc030426054e19665b6f20a85290a`。实际读取了 `hepta/hia_agent_assembly.py`、`hia_opcodes.py`、`hia_program.py`、`hia_native_byte_abi.py`、`hia_program_native.py`，完整Git blob/bytes/SHA在reference/SOURCE_INDEX.json。借鉴已使用的高斯Core v9显式block/call/buffer语法，没有新造opcode。

唯一外部函数是 `f0(readbuf,mutbuf,mutbuf)->u32`，使用官方同步borrowed-bytes profile，三个loan各展开为pointer/length。native机器返回u64：高32位是原ABI status，低32位是Core返回。foreign extent为22336；原ABI先检查范围、null、地址溢出及exclusive alias，再进入Core。数字检查不证明指针存活；宿主必须提供真实、互不重叠且调用期有效的分配。

Core返回512表示完整结果已写；0xffffffff表示输入/extent域拒绝；0xfffffffe表示内部算术上界拒绝。所有输入域校验先于任何scratch/output写入，因此域拒绝应保持两块mutable bytes不变。内部算术拒绝可能已经改变scratch，但不写output。有效路径先完成全部比较，再清零并写输出，最后写commit=1。**commit marker不是完成回执；实际native返回、outer终态、源身份及完整原件共同决定验收。**

## 5. 帧合同

输入共136个little-endian u64：头8个依次为magic `HD5INR00`、schema1、D5、bits、incumbent、row_count、total_n、reserved0。随后32行，每行(u,v,n,declared_t)；未用行必须全0。

输出64个u64：0..9为magic `HD5OUTR0`、schema1、bits、selected、reason、query_count、candidate_count、comparison_code、candidate0、candidate1。单候选时candidate1=0/comparison_code=0；双候选的comparison_code为1/2/3，分别表示左目标小/等/大。reason0/1/2/3为平坦、下端、上端、二分。10..59为25组查询word和符号码(sign+1)；未用位置全0。60为commit1，61..63全0。

原API严格保留完整实际查询序列；测试不得只核最终selected而忽略导数符号或乘积。资格还要读回752-limb左/右目标的每个槽，并与独立Python整数乘积相等。

## 6. 有限资源上界

最多25导数查询×32行×3次94-limb乘法；最多两个目标×256次752-limb乘法。包含两个溢出检测列，共616448个卷积列、至多1849344次16位乘法。符号合并、全幅比较、拷贝、清零及校验另计。

`STATIC_BUDGET.json` 按全部14函数实际文本的677条operation/terminator、92个block及无递归调用图，逐项采用每个block最大访问次数的保守和，得到 **62,300,172条源operation/terminator上界**。该值包括被调函数，不是VM实测fuel、机器指令、CPU时长或控制任务收益。实际native没有VM配额保护，必须由独立有界进程执行；编译/loader/libc/硬件仍是明确依赖。

冻结数值资格拟用单个isolated Python子进程，CPU180/190秒、AS1GiB、main240秒、外层300秒，原始payload≤16MiB/1024files、实际ZIP≤32MiB。完整Hepta checkout与Python/ld环境必须先另行冻结并验真；不能仅凭五个接口文件哈希声称整个工具链已固定。现protocol是源码/数学合同，不含虚构环境或预记执行结果。

## 7. 固定资格面板

先用独立的原expanded-path Fraction oracle枚举t0..5全部63历史、126分量证据、1366隐路径访问，精确转换到D5。正向selector共110项：63单历史Q4、12固定代数数据集×Q4/Q6/Q8、2个Q4精确同分、5个Q24闭式/边界、4个32行/总n256极限输入。小网格共2637个完整目标值。

u16算术另有120乘法、20加法、20减法检查，与独立Python整数作完整相等/溢出对照。适配器有12拒绝，包括Q4/Q24各±2^-200四个**一般域**反例；这些不属于D5合法域，也不作为native有效输入。

官方native拟执行110个正向+27个格式/域/extent拒绝+1个真实alias拒绝，共138调用。所有正向完整512B响应、导数查询序列、752-limb目标、输入不变与redzone均须检查；所有输入拒绝须有正确原ABI/Core分层状态并保持mutable原字节。预计assemble1、显式emit1加原compile内部重emit1、compile1；实际method entry/return计数必须保留。

没有新随机轨迹、模型训练、外部反馈、HIA owner或采用。短历史积分是固定代数夹具；数据集中的重叠前缀只是显式数值目标，不被标为独立episode。

## 8. 一般F64反例与后续接线

Q4两行(1/3,2/3)、(31/48,5/16±2^-200)在格点7/8间的精确目标差为±31·2^-200/768，两个输入却变成同一binary64。Q24令Q=2^24、j=Q/2，第二行为((2Q+1)/(3Q),(Q+1)/(3Q)±2^-200)，相邻差为±2^-200(2Q+1)/(3Q²)。它们说明一般256位域不能从已舍入F64恢复精确选择；本D5适配器必须拒绝这些输入，不能偷偷扩大能力。

即使后续全部资格通过，也只证明此有限数值选择器及所测官方编译路径。真实原episode身份、跨episode依赖、模型律一致性、同历史联合态迁移、已付费用/剩余额度/绝对deadline、当前authority、签名/冷加载和独立收益验收均未由本切片补齐。把带舍入的native条件因子乘积转Fraction，只会精确优化该近似输入，不能冒充原连续模型的精确证据。
