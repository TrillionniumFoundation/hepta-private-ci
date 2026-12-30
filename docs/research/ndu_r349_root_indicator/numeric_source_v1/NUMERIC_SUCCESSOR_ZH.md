# R349 E+ 固定指标与 V4 配对界：首次数值继任合同

状态：SOURCE_ONLY；作者未导入候选、未构造指标直方图/概率带、未调用 NDU、求根、区间核、PRNG、模型或 H。旧角点的独立保存有理数审计是另一已完成任务，不是本菜单的执行。本稿继承同目录 THEORY_ZH.md 的 I1–I15；这里选定该稿 I15 的根层端点路线，同时保留 V4 的配对传播。

## 1. 同一目标与新事件

固定四批为 (39001,64)、(39001,4096)、(39002,64)、(39002,4096)。每批两 root 状态、三合法 action 的全部 24 个 joint-index==0 指标均纳入；index==1 是同一个 Bernoulli 事件的补集。原两 critic、原六状态策略、原 STOP、joint outcome 支持顺序、确定费用与 h=1、rho=1、lambda=beta=1/4 均不改变。没有根据旧八根的正负筛选动作或批次。

给定全部 training 数据及其冻结 critic，要求每个原固定 row/batch 是同一真实 state/action law 的条件 iid 样本。四批之间不要求独立。条件 iid 是概率定理的前件；固定 PRNG 的可重放与两 seed 的实际频数不证明这个前件。策略允许依赖原校准数据，因为新事件同时覆盖所有合法 root action，后续推论逐样本成立。

E0 有 288 个双侧标量条件：4 批 × 18 row × 2 critic × 2 矩。新增 EI 有 24 个双侧固定 root 指标条件。逐项原半径 r_n 均以精确有理数核 2 n r_n² >= 10，故

\[
 \Pr((E_0\cap E_I)^c\mid\mathcal T)\le624e^{-10}<624/20449<1/32.
\]

严格常数链为 e>65/24>27/10，27^5>143·10^5，e^10>143²=20449>624·32。E+ 是**新联合事件**，不是原 E0 单独蕴含的新结论。旧 δ、样本、矩带及结果不回写；不把新 EI 偷算为旧资格。原半径足够支持这次扩大后的并集预算，故无须重新分配半径或重算旧 144 个 calibrated_backup。

对每个 root/action，以原两个 frozen critic 的全部四批 16 个矩约束得到 P0，再交四个指标带 [max(0,k0/n-r_n),min(1,k0/n+r_n)]。六个 P+ 都使用全部四批，不能称为独立的 n64 证据；也不能将计数合并后擅用 n=8320 的集中半径。任何空交保留完整冲突记录并 fail-stop，不钳成点、不删批、不重采样。

## 2. 旧终端包围的精确复用

旧 corner RESULT、COMMON_E0_MODEL、24 个 EXTREMUM 原字节及其结果索引必须逐件接合。新入口由原 archive 重建同一 COMMON_E0_MODEL，要求序列化对象逐字结构相等。对每个 12 个 terminal state/action，只复用已审极小值包围下端和极大值包围上端；这给 E0 的全可行 law 外包围，因此在 E+ 也有效。没有新 terminal hull 构造、optimizer、终端 exact_backup 或 inverse。

终端各策略值还与旧 V4 值、两 frozen critic 的旧局部区间、原 C9 及 [-1,0] 相交。STOP 使用同一已知精确值；两政策同一个终端 action 或 STOP 的差严格为零。旧四个 strict-negative-witness 根对象全部作为历史输入保存，不作新阈值或端点选择依据。

## 3. 明确新增 32 次根层备份

两 atom 的真实风险为

\[
 F(p;y_0,y_1)=p y_0+(1-p)y_1-\beta(\sqrt{1+p(1-p)(y_0-y_1)^2/h}-1)h.
\]

令 d=y0-y1、s=sqrt(1+p(1-p)d²/h)，则

\[
 \partial_pF=d\{1-\beta(1-2p)d/(2s)\}.
\]

本菜单中**实际参与计算的 outward child 端点**也在 [-1,0]，故 beta|d|<=1/4，括号 >=7/8。对 child lower 向量，d>=0 取 pL、d<0 取 pU 求下端；对 upper 向量，d>=0 取 pU、d<0 取 pL 求上端。d=0 时固定取对应端点，没有结果导向调整。坐标单调性与递增 H^{-1} 将这两个点的严格外包围扩成整条 p 区间、整个 child box 的安全外包围。这里放松了 p 与 child 不确定性的依赖，因此不宣称端点实际可达。

对 4 批 × 2 政策 × 2 根 × 2 端点，固定 **32 新 exact_backup、32 inverse、32 point_root**。每个 point_root 固定 56 次中心更新，共 1792；中心使用原 binary64 log/cosh，证据仍来自原 P160 残差与斜率区间，不拿中心值代替外界。保存每次预声明 scope、输入 child 端点、p 端点、完整整数 counts、费用、entered/returned、结果及原异常。原 88 次调用不重放。

虽然两批的政策图可能相同，本次故意按预声明 32 项独立计费；不依结果删菜单。若原政策或域身份变了，拒绝该菜单，不静默改调用数。成本只在每个相应 stage 的 rhs 中一次，child 值已经包含自己的合法费用。

## 4. 保留 V4，同时明确新概率端口

paired_bounds.py 与 saved_inputs.py 保持原 V4 实际字节。新 eplus_bounds.py 明确传入六个 P+，不 monkeypatch 全局变量，也不把旧顶层 new_event=false 带入新结果。V4 原 signed inverse、矩形权重 P160 isqrt/平方核验、旧 weighted/extreme/normalized/rectangle 记录全部保留。

先用新 child 区间对两 frozen critic 的差作原 V4 修正，再与旧值和新根层备份相交。不同 root action 的修正各用自己的 p、cost、child。相同 root action 只取消该层共同费用，仍传播两个下层政策的差。固定原政策给 52 次 propagate；硬上限为 64，最多 128 个新的 V4 integer-sqrt 包围。退化端点可以使实际 isqrt 更少，但不删传播记录。

旧 C9 的 residual 由原 action bounds 与同一固定策略计算，保持原精确接合；不是用新选择策略冒充旧 C9。旧 C10、旧 V4、旧配对 upper/lower 均保留。四份 root.1 的完整可达图须内容身份相同，才可复用其旧 V4 最大下界/最小上界。每个新根返回兼容区间的交集，空集失败，不以最大下界掩盖互相矛盾的 upper。

## 5. 单 Work 与资源

所有新有理数操作检查、原 Saved 的 158976 raw-index checkpoints、P160 核、32 次新备份和 V4 传播共用一个 Work：2,000,000 次 logical hit、4096-bit、绝对 science 90 秒。V4 自带的零追加收费校验已经预付；薄 SharedMeter 为它们再追加一次同 Work 检查，不建立第二个 budget。计数含检查点与约定预费，不宣称机器指令数或 Fraction 内部 GCD 总数。所有预算触顶都保失败前缀，不自动提高。

原 owner 的进程帽保持 120 秒、1 GiB、science90/final110/alarm118、CPU110/115、单件2 MiB、normal output14 MiB/总16 MiB。总读取上限明确从父8 MiB扩至32 MiB，原因仅为真实13,363,368 B解释器镜像首末各一次的内容校验；原37输入、20源及CONFIG/Freeze也计入。同目录 RESOURCE_COUNTS.json 给完整字节预约上界。没有网络、pip、子进程、真实模型、训练、BP、FD、新采样或完整 optimizer。

预算是强制上限，不是保证本机一定完成的性能承诺；不足则失败。所有数值入口和 domain guards 当前仍未执行，AST/source/pin 检查不等于实际通过。

## 6. 保留顺序和实际失败

24 指标逐件保存，六交集逐件保存。输出旧父接合、terminal reuse、原负结果、128 条 inverse/point-root started/returned trace、四批全部状态与八根比较。ALL_NEW_BOUNDS_FROZEN 必须 create-only 完成，之后才能读真实 LAW counts 和原 truth comparisons 作诊断。真律计数不参与缩带、根层端点选择、策略选择或新半径；新诊断可以为 false/unresolved，不能重采样使其通过。

任何空交、异常、计数/IO/时间/bit cap 都停止后继，保存已完成文件与 current batch/attempt 前缀。source/input/解释器首末检查仍独立尝试；原 primary 异常对象保留，后续错误单列。文件系统、内存或进程被强制终止时不能保证最终 RESULT 落盘；此时只能报告已存在的前缀与未知范围。RESULT 的 output snapshot 明确排除它自己的写入及后续 stdout。Root 负责完整 stdout/stderr、退出状态与44输出回收；不换 key 或悄悄重试。

本次只给同一合成 finite-law 任务、固定旧政策的值差包围。不引入新 holdout，不证明自然多模态收益，也没有标定采样/采用成本到 utility；adopt 始终 false。负控制 39002/n64/root.0 与所有其他负值完整保留。
