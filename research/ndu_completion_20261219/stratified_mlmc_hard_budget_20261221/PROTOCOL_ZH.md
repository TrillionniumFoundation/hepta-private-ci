# 五层硬预算分层对照：预声明合同

当前状态为 SOURCE ONLY：本轮尚未聚合旧原子、运行 DP、采样或训练。正式运行须先完成独立静态审阅、身份冻结、Git 实际内容及 blob 回读与根代理单次授权。本文件和程序不修改原 MLMC、saved-cost 或 V3 理论。

## 1. 问题、固定输入与边界

原 saved-cost 的 15 个有限律全部保留：affine/quadratic/cubic/reciprocal/entropic × p∈{1/4,1/2,3/4}。共同目标是原 K=4 的有限目标 t4，不能把它写成无限层目标的无偏估计。预算固定为 B∈{64,128,256,512,1024}，共 75 个配置；不筛选不利的律或预算。

输入是已闭合原 run 的 154 cases、1,840 atoms、835 checks，以及已完成 saved-cost 的 15 行 comparisons。程序只折叠这些保存的有理数，不调用原 coupled/reference/qualification，不生成新二项原子或随机数，不运行模型。原五层有 2+4+9+25+81=121 个原子/律，合计使用 1,815；其余 25 个旧反例原子仍解析并受完整文件身份约束，不加入新比较。K4 的 1,215 个 fine 原子是同一输入的复用，不能重复计为新样本。

原科学 publication=d02f1e21b2d1de7d131e7af52d4ede945e0e7f13；原 saved-cost publication=a51701e51819738b46023d0abe97136d7b60f3c4。两层完整原件、前后身份、真实工具退出与原子字节均由 INPUT_BINDINGS 固定。旧 saved-cost 原工具 ea9259 的 exit=0 是独立事实，不能用 inner intended_exit 代替。

理论依据为本项目 finite_budget_stochastic_control_20261221/THEORY_ZH.md V3（61a61eda7c70bd6b4b88e70e5bd2a5ba7939cf3238bfc2209817ab11af8b2cc3）的独立分层方差与确定成本合同。本轮以精确整数优化替代该文的连续配置后 ceil；不检验高维真实模型的常数。

## 2. 同目标的四种估计器

令 c_l=2^l、m_l=EΔ_l、v_l=Var(Δ_l)，l=0,…,4。各层副本之间及不同层之间独立。分层估计器为 Σ_l n_l^(-1)Σ_j Δ_lj，每个 n_l 都是正整数。其均值 Σ_l m_l=t4，方差 V_S=Σ_l v_l/n_l，实际 inner-call 数恒为 C_S=Σ_l c_l n_l≤B。此式来自独立性与平均值方差，不需要渐近正态假设。

每层至少一次，最低成本为 1+2+4+8+16=31。即使某层方差或增量恒为零，也不删除该层、不将 n_l 设零；配置结果不能免费返回已知 t4。保存有限律使分析者能知道 t4，不使它成为这个估计器类的免费部署输出。

direct 对照独立重复 m=floor(B/16) 次原 fine_N16，均值仍是 t4，方差 V_D/m，实际成本恒为 16m。本计划的五个 B 均为 16 的倍数，因此 direct 恰好用满 B。

zero_tail_cap 与 conditioned_cap 均独立重复相同的 m=floor(B/16) 次，每次最坏成本 16，因此总最坏成本≤B。其方差分别为 V_Z/m 和 V_C/m，期望调用数分别为 mC 和 mC/a，其中原 r=3/8，a=1−r^5=32525/32768，C=Σ_l(1−r)r^l2^l=3905/2048。程序由保存的 cap/level 原件复核这些量。

两个随机层对照不把节省的随机调用再投入额外样本，不作随机停止或重填预算。每行同时报告 worst_case_calls、expected_calls、expected_unused_budget 和 worst_case_unused_budget；低期望调用不能伪装成与 direct 相同的实际成本。这里的硬预算是抽象 inner-call 数，不是墙钟、token、模型 MAC 或训练成本。

四种方法的有限目标偏差均为零；相对原 infinite_target_gradient 的共同偏差 b=t4−target 不变。附列 MSE=variance+b²，不能通过改变目标制造收益。新程序只计算这些已声明估计器的解析性能，不实际运行它们的新随机副本。

## 3. 精确 oracle 与最优性证明

固定一个律，用完整有理数 v_l 解有限优化：min Σ_l v_l/n_l，约束 n_l∈正整数、Σ_l c_l n_l≤B。这只是已声明独立五层样本均值类的 oracle；它使用精确的保存方差，不是可部署 critic 学习、无偏方差学习或所有估计器的全局最优。

令 D_j(b) 为使用层 0,…,j 且恰好花费 b 的最小方差。起始 D_{−1}(0)=0，其他费用不可达；递推为 D_j(b)=min_{n≥1,c_j n≤b}[D_{j−1}(b−c_j n)+v_j/n]。程序对每个律只建一次上限 1024 的全表，然后查询五个固定预算。

证明：任何合法 j 层配置有唯一末层数量 n，前缀恰好花 b−c_j n。以归纳假设替换前缀不增加方差，故右式不大于任意合法配置；每个递推候选又由一个真实合法前缀加 n 构成，故右式可实现。两向不等式给出有限类精确最优。最终在 b≤B 的全部状态中选最小值。

所有优化和相等判断均用 Fraction。相同 exact-cost 状态方差相同时选 lexicographic 较小的 (n0,…,nj)；最终方差相同时先选较低实际成本，再选 lexicographic 较小的完整配置。此规则不随结果修改。

因为 c0=1，层 j 的可达费用恰为 [2^(j+1)−1,1024] 内全部整数。每律状态数为 1 个起点加 1024+1022+1018+1010+994=5068 个非起点，共 5069；15 律共 76,035 个状态。每个状态保存精确值、配置和 predecessor_cost，流式 gzip 写完整状态表，不仅保存最终胜者。

转移数由固定预算、层数、正数量范围决定，与观察的方差和优劣无关；程序记录实际总数，并设 8,000,000 硬上限。一个粗上界是每律 1024 + Σ_{c∈{2,4,8,16}}1024²/(2c)，乘 15 小于该上限。没有 beam、剪枝后近似或后验调整预算。

预声明一致性检查还包括配置复算、全部可达费用覆盖、方差不高于显式合法配置 (B−30,1,1,1,1)。这些是实现核验，不将“优于 direct”设为通过条件。

## 4. 必须保留的 affine 负例

原 affine 律满足 v0>0、v1=…=v4=0。强制的高层采样耗费 2+4+8+16=30，因此 oracle 选择 (B−30,1,1,1,1)，方差 v0/(B−30)。同一原 affine fine_N16 方差为 v0/16；本计划 B 为 16 倍数，direct 重复后方差为 v0/B。前者严格更大。

程序必须保留全部 15 个 affine×预算负结果，不能因它们揭示固定类的劣势而跳过零层或输出已知目标。其他律即使 oracle 仍输，也完整报告。若分层赢，结论仅是这些有限保存律与固定估计器类的成本—方差改进；不能据此宣称新模型质量、梯度无偏、部署低延迟或一般递归 critic 已解决。

## 5. 输出、资源与失败合同

每个配置输出四种方法的精确均值、方差、MSE、调用责任、与 direct 的有号差、比值和 lower/equal/higher。direct 方差为零时比值为 null 并标 ratio_defined=false；有号差仍保留。SUMMARY 只聚合全部 75 行，不作 bootstrap、置信区间、样本筛选或显著性声明。

LEVEL_MOMENTS.json 保存五层折叠量及原 comparisons，DP_STATES.jsonl.gz 保存全部 76,035 个状态，COMPARISONS.json 保存 75 行，SUMMARY.json 保存计数与每律规划耗时，RESULT.json 保存首末完整身份、失败和实际完成数，MANIFEST.json 排除自身并绑定全部已写文件。压缩流直接写，不创建未压缩大副本；mtime=0、compresslevel=6。

规划 wall/process CPU 分别测量 DP 算术和完整状态日志窗口，明确包含序列化、压缩与写入；它们不并入估计器 inner-call 成本，也不是模型/训练/推理速度。整次墙钟另含来源核验和输出；报告实际值，不预先宣称快或廉价。

预声明子进程最长 600 秒，DP 每 4096 次转移和每律边界检查期限，结束再次检查；外层需要独立拥有该唯一子进程、至少覆盖子限及清理期，候选为 660 秒等待/1200 秒 supervisor，上层发布前可明确固定但不可运行后放宽。程序开始要求实际输出位置至少 256 MiB 可用，未压缩状态 JSON 字节硬限 128 MiB。限额失败与所有已闭合部分原件保留，不重试或删源。

运行必须使用固定原 CPython 3.12.16 的 -I -S -B。原 60 项 stdlib 身份继续绑定，额外绑定 gzip.py、_compression.py、struct.py、_struct 与 zlib 五项，共 65 项；这是声明的文件闭包，不声称 OS/所有共享库已冻结。新标准库字节仅静态读取并哈希，未导入新候选或生成数学案例。

正式源目录恰三源 compare_stratified.py、PROTOCOL_ZH.md、INPUT_BINDINGS.json 加 SOURCE_FREEZE.json，拒绝额外模块和链接。SOURCE_FREEZE schema 为 hepta.mlmc-stratified.freeze.v1，sources 精确映射三源 bytes/sha256。单独发布的 owned 外层必须在该科学文件首次 import 前核这四件、解释器/stdlib、真实 publication receipt 和输入闭包；不能只凭一个 40 位 commit 字符串启动。

receipt schema 为 hepta.mlmc-stratified.publication.v1，包含 publication、science、scientific_freeze、remote_content_and_git_blobs_verified=true、逐项 readback_checks、actual_ls_remote={exit_code:0,head:publication}。四个科学目录文件须逐项 content_equal/git_blob_equal/status=fulfilled；外层另固定 receipt 本身 SHA，并保存真正工具 terminal/read 与 WNOWAIT→实际 wait→ECHILD。inner RESULT 中 intended_exit_code 只表达计划退出，overall pass 还依赖独立真实退出和完整原件。

每次执行仅在新目录创建文件，输入/源/原 run 不写；开始与结束逐字节复核。任何身份、算术、资源、日志、原件或等待错误均失败，保存可得原件，不改旧数据、阈值或预算，不自动重跑。当前版本没有这些实际结果；完成源码审阅与冻结后才会请求根代理批准唯一运行。
