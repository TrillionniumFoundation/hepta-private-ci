# L2 dyadic 基底与 τ 坐标：新实现证明及边界

## 1. 固定对象及正常接收

新目录不修改原 full_theta_phase1_restoration_v1。固定原 θ0 的 827123 个 F32 参数、16 块、box4、八个 train context、原 32κ、continuous_q / fine64_q / legacy_hamilton16 及原三个 profile。没有 eval、目标臂、新 VJP、自动追加轮次或候选搜索。

原作业 1a295681260-d253-ed9 的独立数据接收 1a295956bfb-d253-1076 已正常完成。RESULT 为 338492 B / SHA256 e0ed05a7e0c8945df0cf9e0b40b2515f4c49d3aef9f666df5c9a723d40ea56ed；ROOT 接收为 4261 B / 57df26d1438dd29c626c39b2b4f6a046eee2a4e17bc571a021e79351eee59313。其结论是原三端点实际媒体、质量、分区与 baseline 相同，selected=null。原 48 条 native F32 VJP 共 158807616 B 身份完整保全；该接收没有重证 VJP、原 Gram 或原 solver 正确性。

本源逐项绑定该正常接收与原 manifest / INPUT / NATIVE_GRADIENTS，再消费原文件。旧梯度仍是 frozen-feedback 软质量代理，不能称为 codec/Hamilton/公开分区切换的精确导数。

既有完整证明按原身份引用，不覆盖：

- BASIS_L2_ZH.md：Git 28165d173f9a0a95fcb665f6140d4bc87420f345。
- SCALE_EQUIVALENCE_ZH.md：Git 005b3a25d1aed6913a5576cd8c9c697bc5481c50。
- PROXY_TO_ACTUAL_ZH.md：Git abd0738c16201f130638269ec6124f22006090dc。
- 原研究 DELIVERY：Git c73ad0571cc1f36d4dfaf6673b88193726c0192e。

## 2. 基底扩展不同于坐标等价

令 h_i=1（|θ0_i|≤3），否则 h_i=4−|θ0_i|；ρ=127/1024。σ_k 是同时满足

σ_k≥||g_k||∞，127²σ_k²≥1024²Σ_i(h_i g_ki)²

的最小正二次幂。仅 g 全零时约定 σ=1；g非零、hg全零仍须满足最大值条件。B_ik=h_i g_ki/σ_k。

由两条件逐项得到 |B_ik|≤h_i、||B_k||₂≤ρ。对保存的 F64 系数 c 精确验证 Σ|c_k|≤1，即可由三角不等式得到名义 θ0+Bc∈box4、||Bc||₂≤ρ；符号正负均覆盖。

旧 σ_old=ceilpow2(max(1,||g||∞,8192||hg||∞))。P=827123<1016²，所以 (1024/127)√P<8192，旧 σ 满足新条件，故 σ_new≤σ_old。取 c_new,k=c_old,k σ_new,k/σ_old,k，L1不增且名义实数方向相同。零列显然成立。这是**实数方向族扩展**，不是 F64/F32 word image 包含，也不代表有限算法访问全部方向。本版不加 text/adapter mask。

另一方面，对新 A=GᵀB 的模型

A c+t≥d，A c≥0，||c||₁≤1，0≤t≤t0=max d，

取 γ=ceilpow2(max(t0,max|A|))（全零时γ=1），令 t=γτ、Abar=A/γ、dbar=d/γ。这是同一 c 可行集及最优 c 集的等价变换。源用 Fraction 逐项验证2304矩阵词、96 deficits及一个anchor，共2401个缩放等式，拒绝丢低位/underflow失真。

目标由 γτ 正归一化成 τ 后，固定步长1/8的数值算法也改变梯度尺度。故不声称旧、新有限迭代相同；单次组合实验即使改善，也不能把效果全部归因于其中一项。

## 3. 精确平方和的有限 int64 内核

θ0与g完整读取为有限F32，再精确转F64。非平凡headroom来自[3,4]内相邻F32词，非零h最小2^-22，且h≤1。h与g的有效位乘积不超过48位，所以v=hg在F64中精确；非零v满足2^-171≤|v|<2^128。

写v=M·2^(E−52)，E∈[-171,127]。源先排除+0和−0，再核normal exponent bits∈[852,1150]，不能给零词补隐藏位。CPU contiguous F64以int64 storage view读词，没有浮点数值转换。

分M=a+2^18 b+2^36 c，a,b<2^18，c<2^17。则

M²=a²+(2ab)2^18+(b²+2ac)2^36+(2bc)2^54+c²2^72。

五系数非负且均<2^37。每个指数桶至多P<2^20项，所以每个桶的全部中间int64和<2^57，无溢出且加法顺序无关。每次固定5×299桶，保存全1495整数。将第r行、bucket=E+171的桶左移2·bucket+18r求和为Q，严格得到

Σv²=Q/2^446，

因为2(E−52)+446=2(E+171)。又Σv²<P·2^256<2^276，所以Q<2^722。源逐桶及总界均核验。

非零g最小2^-149。固定扫描s=-149,…,142共292项，保存首个满足

2^s≥||g||∞；
127²·2^(2s+446)≥2^20Q

的s；最后再核当前两项通过、前一项至少一项失败。√P/ρ<2^14保证上限足够；所有位移非负。无float norm、sqrt或容忍阈值。g全零单列canonical分支，不虚记292次。

B=v/σ只移指数，最小可能非零量仍远高于F64 normal下界，故此除法精确。一般GᵀB归约为F64代理数值，必须与整数norm证据分层，不能混称精确神经导数。

## 4. 固定八个功能fixture

由ROOT在同一次正常请求及同一资源预算中执行；准备期间没有执行。独立reference直接对输入F64词作Fraction平方和，不使用生产者的分桶。

| 例 | v | gmax | 最小s |
|---|---|---|---:|
| zero_and_signed_zero | 0,−0 | 0 | 0（canonical） |
| unit | 1 | 1 | 4 |
| positive_negative | 1,−1 | 1 | 4 |
| rho_equality | 127/1024 | 同左 | 0 |
| half_rho_equality | 127/2048 | 同左 | −1 |
| smallest_hg | 2^-171 | 2^-149 | −149 |
| largest_f32 | (2−2^-23)·2^127 | 同左 | 132 |
| mixed_exponents | 3/2,−2^-30,2^80,−2^-171 | 2^80 | 84 |

固定8例13词、40次小scatter。实际48次norm有240次scatter，合计280次；非零fixture扫描7×292，实际至多48×292。fixture不替代任何实际梯度、端点或质量门。

## 5. 全矩阵、有限算法与原单位残差

norm与direction各完整读取48文件，逐项核16块的offset/bytes/SHA/声明的unused-zero字节。矩阵阶段48原流同步读取202块：201×4096+3827词，逐文件完整SHA及稳定stat核完。每块CPU F64 g@b.T后按固定块序累加。全部2304新GᵀB重新计算与保存，不用旧矩阵缩放冒充完整重算。

τ模型仍97变量291行。固定16外步，每步τ减1/8后做16个完整Hildreth sweep，共74496访问；没有提前停止、自动重试、追加迭代或备用solver。有限结果可能不可行，不称精确投影、局部最优或LP最优。

cleanup只处理参数系数，不clip reward/质量。96个非负部分向下表示并归一化，再精确核48个保存c的L1≤1。随后用新**未缩放**A与原**未缩放**d保存全96 quality/nonregression residual。τ单位或cleanup前的残差不能代替这些原单位值，更不能代替真实端点。

direction固定48次分开的F64乘法与加法。名义实数||d||₂≤ρ。标准有限舍入分析中的96u型误差及subnormal绝对余量可保守覆盖在逐坐标2^-40内。box4投影非扩张；[-4,4]内F32 RNE误差≤2^-23。由√P<1024可核

127/1024+√P(2^-40+2^-23)<1/8。

仍必须逐词计算三个保存F32 checkpoint相对原θ0的精确编辑平方和，核≤1/64。λ固定1、1/2、1/4，三完整checkpoint/layout都在首个新真实树前冻结。没有参数路径全程可行、q二次射线或F32 word image包含声明。

## 6. 实际科学验收

各三law完整保留32κ，另核相对原θ0的32质量不回退。文本κ=1是全支持等式边界；每context实际19个text payload字节及73叶text quality全部核，不以soft proxy替代。

三端点总24树、1824真实媒体生成/编解码、216 actor nodes、288质量位置。全cohort root alias与跨context child membership重建；profile不可用时仍保存全结构及96位置。CELL_EXIT/PARTITION_CHANGED说明固定cell分析不再适用；它既不是额外科学否决门，也不是成功保证。

选择仍按原单位最大deficit、总deficit、精确F32编辑平方和、固定λ顺序。实际质量非退、文本、domain、动作、norm须通过并且真实残差严格下降。NDU不参与Phase I选择；三个profile完整报告。partial不等于共同θF；无θF不启动后继双臂，本程序即使有θF也不自动执行后继任务。

## 7. 资源与未闭合

保留180 CPU/240 wall工作、189 CPU/250 wall发布、255 service；真实1GiB cgroup/swap0/100%CPU/CPU0/nice15；8MiB单输出、256MiB总输出、65536B单源码。stdin为空。没有依赖安装或provider限制绕过。

不把158807616B梯度复制为新输出，但四轮完整消费与postimage共635230464B均计费。新矩阵有1905691392个乘积项；实际整数scatter最多198509520个非零贡献，另有mask/位拆分/checks/fixture。避免P级Python大整数循环不等于实际速度或内存已验证。资源不足保存真实前缀，不能删去端点或增加预算后冒称本请求完成。

正常exit0只表示固定实验完成，允许无候选通过。正常包装exit1是未完成前缀；publication缺失才标发布UNKNOWN，勿混同控制平面终态。

已证明：名义基底性质、整数norm/最小σ、represented模型τ等价、条件舍入帽。未证明：原VJP独立正确、soft→codec误差界、Hamilton/partition切换可微、代理模型必可行、有限solver收敛、共同θF存在、全局最优。

官方接口静态依据，实际仍核Torch2.14.1+cpu：

- https://docs.pytorch.org/docs/2.14/generated/torch.Tensor.view.html
- https://docs.pytorch.org/docs/2.14/generated/torch.Tensor.scatter_add_.html

所有新源码仍是静态准备；不得把功能菜单或证明写成实际模型成功。
