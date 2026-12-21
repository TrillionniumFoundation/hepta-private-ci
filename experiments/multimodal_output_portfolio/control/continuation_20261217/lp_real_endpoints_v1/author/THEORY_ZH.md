# 已保存 LP 系数到真实三端点：同一基点和全部原门

## 1. 研究对象与边界

本包接续 full_theta_phase1_saved_model_lp_v1，只接收其中一次正常完整的数据 LP 输出。它不重新求导、重建 Gram、计算基范数、选择基尺度或求 LP。新驱动 run_lp_endpoints.py 与组合模块 lp_direction_composition.py 将导出的同一系数向量放回原共享参数模型，完成固定三个 λ 的实际生成、解码和评估。

原模型、codec、树、质量及递归 NDU 评估均由完整 SHA 固定的原源码承担。原失败、部分恢复和独立接收保持原身份。本包作者未执行源码。实际 LP 八件输出及原始正常终态尚未填入模板；只有 ROOT 完整接收后才冻结具体 INPUT/请求。无系数或不完整 LP 不授权生成，不以旧系数伪装新候选。

## 2. 不移动的参照

θ₀ 有 827123 个 F32 词，完整 SHA 为 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8。三个实际参数半径都相对该向量计算。旧 λ1 只是已接收的 79/96 部分恢复参考，不是新半径中心，也不是共同可行 θF。

八个训练 context、预编码 embedding、mask、目标媒体、κ 和公开信息约束不变。三律固定为 continuous_q、fine64_q、legacy_hamilton16；每律 8×4，共 96 个 κ。硬性 Q≥Q₀ 新门为零，基线差只作诊断。eval 不载入；历史 heldout 也不用于本轮方法、常数或候选选择。

## 3. 原基与保护子空间

原 48 个完整原生 F32 VJP 记为 gₖ。投影 P 将 adapter_w、adapter_b、head0_w、head0_b 四块置零；词区间为 [0,12288)、[12288,12304)、[14387,277555)、[277555,294003)。共有 291920 保护词、535203 自由词。

令 hᵢ=1（|θ₀ᵢ|≤3），否则 hᵢ=4−|θ₀ᵢ|。旧保存数学基为 Bₖᵢ=hᵢ(Pgₖ)ᵢ/σₖ，其中 σₖ 是原投影之后确定的正二次幂。本包复用这 48 个原尺度，不重新归一化。

每行原 native SHA、布局、CPU/F32 有限值和结构性零块重新检查。headroom、mask 和 compose_direction 从原核心逐字复制。保存尺度与 native 行身份、二次幂、旧见证字段重新核；旧精确范数只作为保存数据引用，不声称重算或独立证明。

LP 的 48 个 F64 系数按其代表的精确有理数满足 Σ|cₖ|≤1，不接受容差。数学方向 D=ΣcₖBₖ；执行方向按原 k 顺序分别 F64 乘法和加法，禁止未声明的融合归约。

条件命题：若旧基实际满足 ||Bₖ||₂≤127/1024、|Bₖᵢ|≤hᵢ，则由三角不等式可得 ||D||₂≤127/1024、|Dᵢ|≤hᵢ、PD=D。这是对旧基证据的条件使用，不是本包的新范数、VJP 或 Gram 证明。模块另核实际每列有限值/分量界和 F64 方向分量界。最终 F32 总范数独立验收，不由旧名义证明代替。

## 4. 三个实际参数端点

λ 固定 1、1/2、1/4。自由词按原顺序做 F64 λD、F64 与 θ₀ 相加、box4 clamp、F32 round-to-nearest-ties-even。保护块直接复制 θ₀ 原字节，含 −0，不能经 add-zero 重写。三个完整 checkpoint/布局先全部写出和回读，之后才开始第一棵实际树。

实际参数差用完整整数格点平方和核 ||θλ−θ₀||₂≤1/8。名义方向族、F64 顺序计算和 F32 词像分别报告，不声称集合相同。原来的 text-memory 路由用初始 c 做 text head 输入，冻结 adapter/head0 保留其纸面条件；仍实际生成每 context 全部 19 次文本 payload、逐字比对目标，并检查全部叶文本质量 1，不能省门。

## 5. 保存 A 的原单位 primal 复核

只读取原保存 A 的 2304 个 F64 词，按精确有理值解释；不从梯度重算 GᵀB。96 行映射、κ、θ₀ 的真实 Q₀ 与原 proposal 相等。dᵢ=κᵢ−Q₀ᵢ；d̄ᵢ 是原向上 F64 表示。文本行 aᵢ=0、dᵢ=0。fine64 共用 continuous 代理导数只是原代理约定，不是离散分配律精确导数。

固定重算 96×48=4608 个乘积：

ΔQ_model,i=aᵢc；
t_req=max(0,maxᵢ(dᵢ−aᵢc))；
t̄_req=max(0,maxᵢ(d̄ᵢ−aᵢc))。

全部变化、两种 t_req 和两套原 t₀ 必须有理相等于 LP 输出。两代理旗标分别为 t_req≤t₀、t̄_req≤t̄₀；false 不短路实际三端点或 veto 实际 filter，true 不证明真实 κ。LP 的 weak dual、数值轨迹和最优性在本包不重证。

## 6. 完整实际生成和分区

每端点独立从完整 F32 checkpoint 构造模型；共享 actor 表只在该 θ 的八 context 内共享，不能跨 θ 复用。每树 1 initial、8 advance、9 policy、76 head；24 树合计 24、192、216、1824 次。每件媒体实际 emit/decode/feedback/quality，保存原字节和调用记录。

每候选重建全 cohort 的 root 等价类和跨 context child 类。proxy 固定分组不授权沿用真实旧分区。CELL_EXIT/PARTITION_CHANGED 单独记录，实际原门通过的跨 cell 候选可接纳。递归 NDU 使用原三 profile 和真实三 law；不可用的域保留 unavailable，不 clip、平移失败终值、填零或用 mean 替代 implicit。树动作支持、分区和文本检查不因 profile 不可用而丢弃。

本轮没有额外冷加载重复实验。候选从 frozen bytes 构造一次并核加载前后参数相等，不冒称双进程冷加载证明。

## 7. 原实际 filter

H(θ)=maxᵢ(κᵢ−Qᵢ(θ))₊，S(θ)=Σᵢ(κᵢ−Qᵢ(θ))₊。
不变 filter 为 H≤H₀，且 H≤15H₀/16 或 S≤S₀−H₀/16。它与完整域、树、动作支持、实际文本、四块字节和实际总半径联合。所有三个端点完成后按 (H,S,精确编辑范数平方,固定 λ 顺序) 排序。

只有全部原 96 κ 和实际基础门通过才有 θF。仅 H/S 下降是 PARTIAL_RESTORATION；无候选过 filter 则无接纳方向。进程正常、发布完整、模型 t_req=0 都不能改定义。无自动追加 round、目标臂或部署。NDU 作为全部 profile 的独立记录，不用来挑恢复候选。

## 8. 旧 λ1 的独立参考

读取此前正常独立 receiver 的完整 RESULT、RATIONAL_AND_QUALITY、STRUCTURE_AND_DECISION。旧 λ1 checkpoint SHA 为 0f54dab2f46a6f386d1c4677597f4b9d30647c7b054f55596fb65222cdac08f2。

完整重新联接旧 96 质量坐标、原 κ/θ₀ 和 H/S，确认 79/96 部分结果，不运行旧模型/codec。每个新端点保存与旧点 H/S 的精确差、可用性和真实门。新 round filter/rank 不变；独立历史保留记录仅在被选新点的 (H,S) 严格字典序小于旧值时选择新点，精确相等保留旧点。它不改旧 decision，不引入新半径中心，不用 NDU/heldout，也不自动采用 checkpoint。

## 9. 有限菜单与资源

一个 LP 系数向量、48 原列、三个实际 λ、八训练 context。新 solver/VJP/norm/Gram 均零。native 完整验证 48 次，共 158807616 B；每行16 block SHA，共768次。末尾 input postimage 再完整读48文件，故两遍 native SHA 共317615232 B。

观察固定60 scopes、120边界、122 snapshots（origin/report各1）。CPU/wall/pagefault/I/O/contextswitch只读，不选择候选；嵌套值inclusive，ru_maxrss是进程累计峰值。失败trace原样保留，不强填正常计数。

原模型任务上限保持工作180 CPU/240 wall，发布189 CPU/250 wall，CPU0单核nice15，真实1GiB cgroup/swap0，单文件8MiB、总输出256MiB。它是独立生成任务预算，不能把与先前LP相加的总成本称为同一预算；LP自己12/20工作限额另计。无完成时长保证，超限保留真实失败前缀。标准库元数据构造和静态评审不作为模型执行证据。

## 10. 后继接收范围

独立接收须核完整终态/所有产物；系数和LP数据身份；原基/native身份；完整DIRECTION；三个端点的保护字节、自由词RNE和总范数；changed/unchanged媒体全部重新解码；三law的96原κ；公开分区、域、filter、历史参考和全部NDU比较。

若接收器未重算48基范数、2304收缩或神经VJP，必须明确不覆盖，不能因质量通过而宣称导数已证。全局最优、foundation encoder训练、部署、HIA执行仍须独立证据。本包只是将数据LP提出的系数送回原实际模型的有限、可审查实验。
