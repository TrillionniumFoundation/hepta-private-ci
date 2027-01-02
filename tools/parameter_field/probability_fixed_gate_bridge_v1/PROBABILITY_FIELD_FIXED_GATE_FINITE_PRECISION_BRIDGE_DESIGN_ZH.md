# 固定 Gaussian gates 的有限精度训练桥接：接口与证明设计

状态：设计及独立 source/static 源码已准备；尚未导入目标模块、调用数值函数、训练或测试。
本稿不修改已有 solver、Gaussian reference、gap、Chain profile 或任何 Git ref。
dyadic 保存器三源已按最终 immutable blobs 静读；common 为 f14be706e5b3bbadfd3490c220383c8095057bee，writer 为 7efec4bf04f0acb08ea6aace18fc6580b7171c89，verifier 为 d0e91e115fa0649200f0bba39ca4ebd3a85765ee（TrillionniumFoundation/Trillionnium-Chain）。
本稿的“可停止”指固定 gates、固定数据、受限 simplex 上的经验 NLL 次优性界，不代表模型质量或原生 PoN 资格。

## 1. 目标和证明对象

冻结 encoder 输出、训练行、标签、raw 非负权重、Gaussian centers/masses/width。
每轮只改变严格正的类别系数矩阵 B；每行精确和为 1，且 B_jv≥δ。
设 0<c<1、0<δ<1/V、α=1−Vδ、u=1−(V−1)δ，W=Σ_i w_i。
W>0 时使用 mean 目标 L(B)=−Σ_i(w_i/W) log R_yi(x_i;B)。
这里 R=pB，p 为固定 Gaussian gates；等价地可用同一组未归一非负 basis terms，posterior 中公共分母消去。
所有当前 posterior、计数和 gap 都必须绑定当前实际保存的 B。
不训练 encoder，不调整 Gaussian gates，不调用条件门控 MM，不把 binary64/libm 输出当作理想 Gaussian 输出。

若 W=0，返回 zero_weight_noop，mean loss/gap 为 null；不能把它记为成功学习或 ε 停止。
V=1 可在精确域检查后直接返回唯一 simplex 的零 gap；不得跳过输入来源、行覆盖和形状检查。

## 2. 已全文静读的固定来源

以下源码只读取字节并核验身份，未导入或执行。

| 角色 | 仓库、固定提交与路径 | Git blob |
|---|---|---|
| inexact 定理 | hepta-papers bb0f3f1e240eb20d8924cf9a2159a22651e3c063；research/pft_fbsde_hepta/shared_gaussian_field_20270102/PROBABILITY_FIELD_INEXACT_FINITE_ITERATION_BOUND_ZH.md | 856cc030612e87e39d6549f44c78170329016943 |
| Gaussian reference | hepta-private-ci 518e1e99783b8d4770d27a8b5b3647bbdd71316d；tools/parameter_field/gaussian_dyadic_reference_v1/gaussian_dyadic_reference.py | 3e1ca225c56eac6a67f73b9ef2c0d5eb7a8ac865 |
| exact waterfill | hepta-private-ci 8bc0f55e5fba72d5e163df72002e8244b1ce729d；tools/parameter_field/probability_waterfill_v1/waterfill_exact.py | 8fb9ef5ecd54957fae50406b46b74f9756ea383d |
| independent waterfill check | 同提交同目录 verify_waterfill_exact.py | c07f9f752e5990d13a8473d95215d330c61b7c4e |
| 旧 exact gap | hepta-private-ci ae0f9589a09936364599a79233cb7b26780880c2；tools/parameter_field/probability_gap_exact_v1/probability_gap_exact.py | 42b8f0b8bb37e545326d4b772540c08acf0d1bc3 |
| 旧 exact loop | hepta-private-ci d349a2fd16d6e4fdca20b86e8e765f605b6ceb98；tools/parameter_field/probability_exact_iteration_v1/run_exact_probability_iterations.py | 45b133daee04b27d5c191c7f02eaec425489b27e |
| 旧 loop 规格 | 同提交同目录 EXACT_ITERATION_SPEC_V1.md | 3c82f28de8b132e24237ea496d3e82ff4446891c |
| 旧 loop manifest | 同提交同目录 SOURCE_MANIFEST.json | 8517623d3018777911f528f763f1bfd50c0dd562 |

[定理固定全文](https://github.com/TrillionniumFoundation/hepta-papers/blob/bb0f3f1e240eb20d8924cf9a2159a22651e3c063/research/pft_fbsde_hepta/shared_gaussian_field_20270102/PROBABILITY_FIELD_INEXACT_FINITE_ITERATION_BOUND_ZH.md)
给出 η+τ 的误差预算、当前 gap 误差 ζ，以及有限迭代结论。
[Gaussian 固定源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/518e1e99783b8d4770d27a8b5b3647bbdd71316d/tools/parameter_field/gaussian_dyadic_reference_v1/gaussian_dyadic_reference.py)
的字节 SHA256 为 8d5ea677bb5702757ca280c67c0668d3a067557803f972ab89ff263f57c1433c，包含末尾两个换行。
[waterfill 固定源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8bc0f55e5fba72d5e163df72002e8244b1ce729d/tools/parameter_field/probability_waterfill_v1/waterfill_exact.py)
与[独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8bc0f55e5fba72d5e163df72002e8244b1ce729d/tools/parameter_field/probability_waterfill_v1/verify_waterfill_exact.py)
是本桥接原样复用的更新依赖。

## 3. 实际 API 和明确差异

GaussianField(centers,masses,coefficients,width) 使用 exact Fraction 与 tuple。
reference_counts(spec,xs,labels,weights,budget=None) 返回 raw、mean、total_weight、status、budget。
raw 为 K×V 个 Bounds(lo,hi)；mean 在 W>0 时已按该次调用的 W 除过一次。
reference_counts 不要求 coefficients 精确 simplex；桥接必须在调用前另外检查。
其 public counts API 没有缓存 gates 的入口；初版每轮重新调用，不通过私有 helper 假造复用。

waterfill.probability_step(B,C,c,delta) 接受非负 raw 或 mean counts，不要求 counts 总和为 1。
随后 waterfill.to_record(result) 生成独立 verifier 所需记录。
verify_step(B,C,c,delta,record) 验证未量化精确解的可行性和最优性；它不验证实际保存后的候选。
仅通过这个检查，不能提交下一轮 B。

旧 conditional_candidate_count_gap 的 public 输入限制为 128 bits，中间结果限制为 2048 bits。
192-bit 区间中点通常不能直接送入该 API。
不得修改旧常量、绕过其 parser，或把 rounded gates 当作真实 Gaussian 来套用其 recompute_candidate_gap。
新 bridge 需在独立 profile 中实现定理的短有理界计算，并声明自己的位数和工作预算。

保存器最终 API：
dyadic_simplex_writer.quantize_row(anchor,candidate,lower,p,*,coefficients=None,delta=None,retention=None)。
返回 Allocation，含 values、units、binary64_values、binary64_hex、inner_gap；to_record 生成 JSON-safe 记录。
独立 dyadic_simplex_verifier.verify_row(anchor,candidate,lower,p,record,*,coefficients=None)
返回 verified/refused/budget_exhausted；不调用 writer。
最终 reader 同样接受 delta/retention=c，精确核 lower=max(delta,c*anchor) 及保存后的 floor/retention。
common 的最终 SHA256 为390320be74b29e368b1857d5185d8bafbc8c27fba38c9ffa34885f6a92af0194；相对先前草稿仅补JSON大小预检查并删除未使用import，已逐字读取差分。
本桥接当前仅完成源码和AST静态解析，不能声称其已执行或通过。

## 4. 初版共同输入域

K≤64、d≤32、V≤32、K×V≤256、全局样本数 1≤N≤256。
K×V≤256 来自 waterfill，不能沿用 Gaussian 单独允许的更大矩阵域。
所有 labels 必须为严格整数且在 [0,V)；bool 不作标签或整数预算。
Gaussian x、centers、masses、width、weights 必须为原 reference 接受的 exact dyadic Fraction。
masses/width 严格正、weights 非负；所有输入形状、位数、超限参数沿用原拒绝规则。

保存位数 p 是冻结 manifest 的严格整数，1≤p≤53。
父 B 必须已经位于共同 2^-p 网格、精确 simplex、B≥δ；不默默重解释已有 ridge logits。
δ、c、ε 是明确的正有理输入，满足各自域和外部位数限制。
Gaussian reference 的外部数值输入≤256 bits；waterfill 外部输入≤256 bits。
Gaussian 内部有理数允许至8192 bits，不意味着它的 counts 可以无条件接入 waterfill。
需要更新时，raw 中点 M 若超 waterfill 的256-bit输入域，返回明确的 inconclusive；不截断 M。当前停止判据不依赖未被调用的waterfill输入域。

Gaussian 的 exp argument 范围为减去行最小距离后的差值≤2^16，精度192、Taylor degree48、最多17次平方。
这些原有限范围保持不变；超范围、工作量或有理位数拒绝必须保留实际原因。
即便父 B 有53位网格，也不保证任意 ε 或任意数据都能通过该 reference 和后续 η 门。

## 5. raw shards、当前区间与统一尺度

初版将已冻结、明确有序、无重复且覆盖完整 row-id 的 shards 合并为最多256行。
只作一次 reference_counts 调用，避免每个 shard 的 mean 被再次混合。
shards、行顺序、零权重行、标签和权重均纳入 input binding；零权重行仍做原形状和标签检查。
W 是这些 raw weights 的同一个精确总和，并与 reference 返回的 total_weight 核对。
不得接受上传 counts 自述的来源、误差或当前 parent 身份来替代该次重算。

对每个坐标保留 raw 区间 [L_jv,H_jv]，真实当前 raw C^r_jv 位于其中。
取 M_jv=(L_jv+H_jv)/2，E_r=Σ_jv(H_jv−L_jv)/2，D_r=E_r。
因此 ||M−C^r||_1≤E_r，Σ_j|Σ_v M_jv−Σ_v C^r_jv|≤D_r。
取数学记号 Ctilde=M/W、E=E_r/W、D=D_r/W；M 不要求总质量恰为 W。
另检查 |ΣM−W|≤E_r；这是区间一致性诊断，不能代替来源重算。

后续更新可直接使用 raw M，避免无意义的分母膨胀：
a^r_jv=M_jv+[c/(1−c)](Σ_v M_jv)B_jv；
数学上 a=a^r/W，正的共同缩放 W 不改变 waterfill 的精确最小解。
全部 gap、η、τ 都先以 raw 单位计算；与 mean ε 比较时统一乘同一个 W。
这不是平均 shard loss，也没有把局部 mean 当成可相加 raw counts。

若以后允许分片 reference 调用，只能相加其 raw 区间和 raw W 后统一归一。
其 API 顺带生成的局部 mean 必须明确弃用，且实际计算成本仍计入。
此扩展须另行冻结全局行数/工作/内存预算；不由本初版自动启用。

## 6. 当前停止判据

令 gtilde^r_jv=−M_jv/B_jv。
Γtilde_r=Σ_jv(B_jv−δ)(gtilde^r_jv−min_v gtilde^r_jv)。
q(B)=max_jv max(B_jv−δ,u−B_jv)/B_jv，ζ_r=E_r q(B)。
当前真实 mean gap Γ 满足 |Γtilde_r/W−Γ|≤ζ_r/W。
U_r=Γtilde_r+ζ_r，因此 Γ≤U_r/W≤Γ+2ζ_r/W。

只有当前 B 的该次 fresh counts 产生 U_r≤Wε 时，才返回 gap_passed。
它给出固定 gates 与 K_δ 上 L(B)−min L≤ε。
停止本身不需要先满足 ζ_r≤Wε/4；这个更强条件只用于后续有限进度保证。

若 U_r>Wε 而要继续，要求 ζ_r≤Wε/4。
于是 Γ>ε/2；少这个条件，就不能从“上界尚未通过”推出真实 gap 仍大。
区间太宽时返回 inconclusive/count_precision，不以“不通过”宣称模型差或真实 gap>ε。

## 7. 精确候选到实际保存值

用原 probability_step(B,M,c,δ) 求精确候选 U，并原样 to_record、verify_step。
对每行定义 ell=max(δ,cB)，传入保存器的 lower 必须是这个精确值。
传入 coefficients 必须是同一 M 精确构造的 a^r，不得另行舍入 a^r 而不计入误差。
保存器使用父 B 作 anchor、精确 U 作 candidate、冻结 p 作网格位数。

调用 writer 后必须独立调用 verifier，并核对返回记录、实际 Fraction 值与 binary64 读回身份。
只对实际保存的 Bhat 检查每行精确和1、Bhat≥δ、Bhat≥cB、2^-p网格。
父 B 已在该网格且 ell≤B，因此至少父 B 是网格可行点；可行并不保证内层 η 足够小。
M 的全局零质量行由原 producer 保留；桥接直接保留已验证父网格行，令该行 η_r=0，不调用量化器或要求其幂等。
该分支检查精确候选等于父行且 a^r 全零；实际父行已由 simplex/floor/grid 检查，最终整个 Bhat 仍统一落盘与语义读回。
这种近似零行不自动等于真实 posterior 零行；E_r 仍支付其统计误差。

任何 producer、verifier、量化、序列化或读回失败均不推进 current_candidate。
旧精确候选 U 的 KKT 不能覆盖新的 Bhat；保存器的 inner_gap 也只对给定 a^r 有效，不认证 C 的来源。
由实际 Bhat≥cB，对任何共同非负 gates 都有 Rhat≥cR；该保留界属于理想代数模型，不自动证明部署 libm 的每次输出。

## 8. 实际保存值的内层误差

令 s_j=1−Σ_v ell_jv，h_jv=−a^r_jv/Bhat_jv。
η_r=Σ_jv(Bhat_jv−ell_jv)(h_jv−min_v h_jv)。
这是凸 surrogate 在移动可行域 U≥ell、每行和1上的线性最小化 gap。
由凸性，Qtilde_r(Bhat)−min Qtilde_r≤η_r；η_r≥0，且完全有理，不需要 log。
使用保存器给出的 η 时，独立 verifier 必须确实复核该式，且返回值与 bridge 使用值完全绑定。

λ=c/(1−c)，L_δ=log(u/δ)≤α/δ。
原定理的扰动项 τ=L_δ(E+λD)。
初版采用有理保守值 τ_r^+=(α/δ)(E_r+λD_r)，保证 Wτ≤τ_r^+。
不能只支付 E_r 而漏掉 n 与 κ 的变化，也不能把 total-count-mass 的近似正确当作逐行 n 正确。

Γ 的进度函数 d(t)=min(t²/(2M_Q),(1−c)t/2)，M_Q=2α²/[(1−c)δ²]。
设 d_*=d(ε/2)=min(ε²/(8M_Q),(1−c)ε/4)。
继续更新须要求 η_r+τ_r^+≤W d_*/2。
由已核对的 inexact 定理，L(B)−L(Bhat)≥d(Γ)−(η_r+τ_r^+)/W≥d_*/2。
最后一步用 Γ>ε/2；这是 ideal fixed-Gaussian 目标的验收界，不是部署 libm 的逐指令保证。

## 9. 有限循环和预算终态

每一轮按以下唯一顺序运行：
1. 读取、精确校验并绑定当前实际保存 B。
2. 重算该 B 的 Gaussian posterior raw 区间，得到 M、E_r、D_r、U_r。
3. 若 W=0，返回 mean 未定义的 no-op；若 U_r≤Wε，返回 gap_passed。
4. 若已达实际更新上限，返回 inconclusive/update_cap，保留当前 fresh gap。
5. 若 ζ 精度门不满足，返回 inconclusive/count_precision。
6. 求精确 waterfill、独立验证、dyadic 保存和独立验证；计算实际 η_r 与 τ_r^+。
7. 若下降门失败，保留父 B，返回 inconclusive/inner_gap_or_precision。
8. 只有全部通过并完成落盘读回后，提交 Bhat、增加 updates_completed，下一轮重新算 posterior。

令 A=L(B0)+log u；有 0≤A≤α/δ。
在每次继续均满足上述门的精确有理验收前提下，更新数≤floor(2A/d_*)。
无需 log 的统一上限 K_rat=floor(2α/(δd_*))，当前状态检查数≤K_rat+1。
manifest 的实际 cap 可以小得多；到 cap 不是数学收敛，也不得自动申请更多计算。

192-bit reference 和53-bit保存器都是固定预算，没有“任意 ε 必成功”的承诺。
本版不自动切换精度、重试数据、调整 ε/c/δ、扩大 solver budget 或改变 gates。
未来有界精度序列须先冻结完整列表和成本，不能在结果之后选择“成功版本”。

## 10. 建议的新模块边界

仅建立独立 bridge namespace；旧模块保持原字节。
当前源码位于同目录的 fixed_gate_bridge_v1/：
- bridge_training.bind_case：精确域、row-id及shard完整覆盖、输入与basis身份。
- bridge_training.train_case：每轮用当前 B 调 reference_counts，保留 current_candidate 与 last_fresh_gap 的不同身份。
- bridge_exact_bounds.current_statistics/current_decision：M/E_r/D_r/Γtilde_r/q/ζ_r/U_r与停止/继续门。
- bridge_training.proposed_saved_step：原waterfill及独立复核，再接实际dyadic保存/独立读取。
- bridge_exact_bounds.saved_progress：聚合实际η_r、τ_r^+和接受更新的预算。
- run_fixed_gate_bridge_once.py：来源pin、fresh worker、有限预算、实际候选文件语义读回与完整观察回执。

新有理界计算直接复用最终 common.Budget；输入和每个正规结果≤8192 bits，据此界定每个乘加临时整数≤16386 bits，并逐值检查，超限明确返回。
不得私自放宽旧128-bit gap来伪装为原 profile。
common.Budget 每对象最多10万helper类别；它们不是全部CPU指令。已有 Gaussian/waterfill 的256/4096/8192限制不变。
新Python文件均<500行；保存算法和独立reader保持原字节，桥接不复制其算法。

## 11. 来源、成本与状态记录

复用旧 exact loop 已静读的模式：从已核验字节载入依赖、调用前持久日志、当前 B 与 last_fresh_gap 分开。
可复用其控制器和 checkpoint 的设计，不直接导入其 fixtures、cap、run_case 或旧预算公式。
新 manifest 必须列每个依赖 commit/blob/SHA256、bridge源码、spec、数据身份与全部资源上限。
既有 loop 的记录公式是精确零误差版本；本桥接使用第9节 inexact 的 d_* 和因子2。

每个 stage 记录 attempt/invocation/return/refusal，wall/CPU、输入输出位数峰值与模块预算。
区间 exp work、exact waterfill、独立复核、dyadic保存、gap算术、日志和IO分别记账。
嵌套 wall/CPU 时间重叠，禁止直接相加当作纯计算时间；declared work units 不是CPU指令或付款单位。
BP、SVD、QR 均不需要；这是本设计的调用结构，执行前不能写成已测得的零调用结果。

记录 current_candidate_id、last_fresh_gap_candidate_id、已完成更新数、检查数、未完成调用和失败原因。
下一轮参考拒绝时，不得用上一轮 gap 解释当前 B；读回或日志失败时也不得给出完成状态。
dataset bytes绑定仅说明使用了哪些数据，不认证原始来源真实或已获任务方认可。
外部提交的 counts、区间和有理残差不能自证来源；接收方仍需重算，或另有已验证的来源机制。
本桥接只给本地研究计算状态，不授予 native payment、use、credit 或共识权利。

## 12. 实施前剩余事项

1. 本轮已固定最终dyadic依赖，并写完整bridge四模块、五个手写合成fixture与一次执行预算；仅做AST和字节身份核验。
2. 根代理与数学独审读取当前源码后，根代理统一发布冻结并一次启动；用户已授权必要验证，不再另询问实验许可。
3. 五例分别检查一basis/两basis的fresh-gap停止、零权重no-op、精度不足与reference预算拒绝；全部输入、epsilon、p和cap预先固定。
4. wall180秒、CPU软120/硬125秒、地址空间512MiB、单文件32MiB；实际结果未知，不自动重试、调参或扩大预算。
5. 本稿没有运行任何fixture，也没有真实模型质量或native PoN结论。

