# 固定677d：两域共享预算的有限有理对偶DP

这是新科学求解程序的静态方案和源码合同。当前没有执行本程序、exp/log、DP、LP、模型、actor、codec、H或CI，没有新权重或采用。原public LP及其65a2矩阵不变；新增feature域须有独立源码/保存输入证明并在运行时重新检查。ROOT唯一批准和执行一次正常任务。

## 1. 不变的问题

当前生成器固定为checkpoint SHA 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8，functional c836a1be573d0fca8623ee02feaba025ad17cb27e0d7ecae7c19ef24e26cfca1。原32条件quality floor仍来自95899 / 6d982，不能重设为当前audio均值。训练8根权重各1/8、H2、费用、机会核、完整payload、原reward_q32_raw、共同center和原CE全部不变。

固定fe669数据提交中的failed59 XZ为1191f64743433f3c27a01f26b62807007ca1ab3a。程序读取其train_candidate八树/八bundle、当前checkpoint、原strict input/report及四份原source字节；只有冻结e51 interval被载入并调用，M/T/codec只读身份。三份原RUN/recovery quality/functional原字沿INPUT保持完整。没有读取dev树或targets、重评分target、重跑encoder/actor/decoder。

重新从608个payload切片重建完整公共历史和原矩阵，并要求MAPPING.json全部261,403字节等于已审65a2。原strict input全部48,597字节也须一致。原κ、原law均值和baseline全矩阵可行性先逐项核验。此门通过不是新运行环境中的NN复现。

并行F32实验即便采用另一生成器，也不更换本任务677d问题或下界。上界不能跨decoder减新CE。

## 2. 两个明确的矩形松弛

public_history使用64个完整公共history组。原45变量/根、14等式和49不等式保持：root mass1、首机会1/2、每legal动作≥1/16、text首±别名5等式和4quality floor。

actor_feature另外按完整原22维F32输入合并。当前72次输入若确为40组，则每根四个首动作的±siblings各自相同；其reach也同为u_root,a/2。除原text别名外可加每根15条、总120条等式u_+b−u_-b=0。原45变量保留；每根29等式+49不等式。可消元成25变量/5feature节点，但本源码不静默更换原变量或删叶。

程序从h的64原字节、两预算F32词、四个原mask F32词重建88字节输入。它要求恰40组、别名只为已冻结的四组same-action siblings、没有跨根相同输入，并核保存p/counts同字。video_id、sigma、target、history摘要都不加为actor特征。

由固定NeuralMedia.policy仅用这22维输入，任何共享115词actor必给相同输入相同输出；这使feature松弛仍包含该固定生成器的NN类。不同输入间的共享权重限制仍被放松。因此NN⊆feature⊆public；没有证明两个松弛等于共享NN类。

## 3. 同一CE和严格系数

沿183行协议3f26c003：Q=2^32，a=2662452046/Q，e_l=exp(−(r_l/Q−a))，J_Q=a−log[(Σ_c Z_c)/8]。不能平均八个CE。

保存数据有408个不同r，最大指数参数为833634973/2^32<1/2。只调用原e51 exp_negative一次/不同r，共≤408次；degree40、GRID2^192原字不改。总exp_terms≤16,320，exp_squares=0，所有系数为严格正的有理端点e^-≤e≤e^+。没有libm点估计或浮点optimizer。

同一缓存先按旧584个count重建partition与CE数值端点，要求四端精确等于当前原报告ea858。缓存改变work计数，不能称原报告所有metadata相同。全任务共≤7次严格log函数调用：log2一次、baseline两端两次、两域zero各一次、两域final各一次；合计log_terms≤672。非零搜索完全不增加exp。

## 4. 固定quality乘子的弱界

每根取λ∈Q^4_+。将每个终端lower cost改成e^-−λ·q。对五个动作值v定义

    t(v) = (Σ_b v_b + 11 min_b v_b)/16.

因为π_b=1/16+(11/16)w_b，w为概率向量，min_π Σπ_b v_b=t(v)。最小值由最低index的argmin取得12/16，其余各1/16。这是抽象D16表，未必满足quality floor，更未必由115词NN实现。

public非别名siblings先分别算t，再平均其1/2机会值。共用同一个policy的siblings必须先逐动作平均vbar=(v_-+v_+)/2，再算t(vbar)，不能把两个独立最小值平均。root四refine动作值由上述子值组成，STOP取固定根叶modified cost；再算t(root)。

令这个递推值为V_c(λ)。对任何满足原4floor的策略，原conditional cost≥modified cost+λ·κ≥V_c(λ)+λ·κ。故

    D_c(λ)=V_c(λ)+λ·κ_c

是原有约束问题的cost下界；λ=0同样成立且严格正。它利用完整实际叶和minmass树结构，不是只返回1/8192。

## 5. 直接lift到原矩阵，逐列精确验证

原矩阵为Eu=b、Fu≥f、u≥0，目标c^-为conditional-root cost。E含flow和对应domain的alias，F含minmass及quality。

独立子节点取m=min v，flow自由乘子y=m；各动作的minmass乘子μ_b=v_b−m≥0。对别名对子取vbar、m=min vbar，两份flow乘子均m，两份minmass乘子均vbar_b−m；alias行u_+b−u_-b=0的自由乘子为(v_+b−v_-b)/2。因此每个子列的flow+minmass+alias之和恰好v_s,b。

子行在root列上的贡献是−(t(v_-)+t(v_+))/2，别名时为−t(vbar)。令root动作向量为这些continuation cost及root STOP modified cost；取y_root=min root、μ_root,a=root_a−min root。加原quality乘子λ后，每个原列恰满足

    E^T y + F^T μ = c^-，μ≥0。

所有alias RHS和子flow/minmass RHS均0，root flow RHS1、root minmass RHS1/16；因此b^Ty+f^Tμ恰为D_c(λ)。符号不依赖floating success，λ为0时不删除原quality约束。

SOURCE先提出这些数，再由独立函数对原稀疏矩阵逐行累积全部45列及目标，要求精确等式。还重建抽象D16表，核flow/minmass/alias、modified primal值=dual值；其四quality residual可负，单独如实保存，不能把该表标作已采用NN。

## 6. 冻结的有限菜单

两域顺序public_history、actor_feature；context0..7。先完成两域全部16个λ=0证据和各自global严格CE上界，再进入非零菜单。

text所有叶q=κ=1，其λ只加减相同常数，固定λ_text=0。其余坐标顺序image1、audio2、video3，每根每域只一轮。每坐标候选值固定为0及2^k，k=−8,…,16，共26值；其他坐标固定于该坐标开始时的当前best。精确D严格增加才替换，等号保留已有项；grid升序与完整循环顺序固定。

总调用上限为2×8×(1+3×26)=1,264；非零阶段1,248条完整记录。dp_calls计进入调用，失败前缀可含一个尚未完成验证的调用；只有函数完成原矩阵检查后才入best/zero证据和完整trial日志。没有看dev来改菜单或λ范围。有限菜单的最优不等于全λ最优，也不等于LP最优或NN最优。

feature每根可取本域best与public best的较大cost下界，因为feature域是public子集；出处逐根保留，不能冒称继承的public证据在feature搜索中取得。zero阶段直接核feature D≥public D。

## 7. 转换上界、失败与保留

每个domain汇总条件cost下界为L=ΣD_c/8。逐项要求1/8192≤L≤旧可行baseline的lower exp-cost≤1；矛盾应拒绝，不能clip通过。由严格log下端得到U=a−log^-(L)，报告U−当前677d CE原lower的actor-only gain上界；未量化gain再显式加2^-32。该间隙不是实际改进值。

一次全局预算中断只保留已完成且精确验证过的dual。若未完成八根，不能冒称该domain的全局界。非零中断可继续保存已有zero CE界和更强的已验cost下界；不在预算已耗尽后偷偷加log。最终log若未完成另标false，不因搜索循环完成就冒称完整publication。

正常有限完成状态为BOUNDED_DUAL_MENU_COMPLETE，仍不称全局最优。资源停止为UNKNOWN_RESOURCE_WITH_ONLY_COMPLETED_VERIFIED_BOUNDS，可exit0但须保留status；输入/内部不一致exit1。OS硬CPU/硬wall/内存终止可留下partial，无完整manifest不能宣称全原件回收。没有新checkpoint、bias实现、actor或decoder调用；没有adopt。

## 8. 容量评估与唯一累计预算

既有ac3f666的291行有理simplex限96原变量、160行、2048非零、32768tableau cells、2048bit、256pivots，并使用共享work/时间。public单根原45变量、14E+49F=63行，49slack+63artificial，157列，cells=63×(157+63+1)=13,923，312非零，静态容量可容；feature单根78行、172列，19,578格、342非零也可容。全360变量/504行public一次不准入；单根容纳不保证pivot/work内完成八根。

本版本不调用simplex，不重复八份其完整总预算。DP两个域的所有根、cache、baseline核、全部dual检查和出版共享同一clock与work。冻结总work8,000,000显式tick，DP1264次，accepted rational≤512bit；max源量仅为有界软件计量，不冒称CPU指令数或RSS。

纯保存有理数据的quality/floor分母LCM为3377596642099200000（62bit）。与2^192的LCM为233bit，完整两层D16 DP概率最多再加10bit；固定λ≤65536，三个非textλ总和≤196608。本有限证据的量级有充分512bit余量；这不把continuous LP任意policy或最优解限制到这个分母格。原interval自身4096bit保护保持原字。

本版本正常外层180秒；进程soft150 CPU/165 wall，RLIMIT_CPU160/161，170秒中断并保留175秒os._exit强制退出。退出前finally同样重置剩余175秒绝对期限，不把出版移出总时钟。AS软硬均256MiB；FSIZE软硬4MiB/文件、NOFILE32、CORE0、单个允许CPU的affinity、nice≥15。实际RSS/时间只由运行receipt给出；没有声称预先测得。环境只读os.uname，不调用可能派生uname子进程的platform.platform。

14个声明输出的cap合计4,083,712 B，距4MiB总门余110,592 B；包括完整SOURCE/INPUT/原interval/MAPPING/current interval、admission、全部exp区间、old baseline重核、16个zero证据、完整1,248 trial日志、最终证据、RESULT/RECEIPT/manifest。SOURCE逐写核个别和累计cap，全部create-only+readback。成功才要求14件；失败前缀按实际manifest/正常exit验收。

## 9. 资源路径与私有数据边界

用户优先的正常HeptaRuntime Colab/Kaggle路径仍应优先考虑，但不能把既有公共LP成功当作本私有任务准入。已核实际router/adoption与current profiles：adoption91f279cb、base7b440647、current runner c0f712d8、resource_profiles0f1244b4、adapter cecd2673。此前normal入口没有此任务的私有input准入依据，profile只给wall/artifact/output，不提供本任务所需远端memory/cpu组硬界。这里不更改visibility、不inline到云绕入口、不借SSH或另路由；也没有新云探测。

可审资源选择为ROOT明确授权的本地CPython3.12.16 stdlib单进程，或同已审私有repo普通Actions载体。两者使用同一科学源码、INPUT、MAPPING、固定fe669数据与上述唯一预算；报告实际runtime。程序无子进程、网络或Torch，不把RLIMIT_AS/affinity叫cgroup，不声称Colab/训练加速。

Actions中的queued F32任务与本程序无依赖，不能算已通过环境。若以后选择Actions，需单独绑定正常checkout/source/input SHA和完整artifact出版器；本地正常exec后也须完整14件/SHA/manifest保存Git。不能同时跑两个fallback来挑结果，ROOT先冻结一次选择。

目前所有上界值、exp区间、trial结果、实际CPU/RSS均null。此文件和源码只供审阅；ROOT审后才允许正常一次运行。
