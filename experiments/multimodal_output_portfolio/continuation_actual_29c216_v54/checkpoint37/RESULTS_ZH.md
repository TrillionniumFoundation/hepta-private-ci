# CP37：四模态条件 allocation 的保存上界闭合与初态测度归因界

本检查点把既有八个四模态条件 allocation 案例的最优性 gap 从 **5 例达标、3 例 BUDGET_HOLD** 推进到 **8 例达标、0 例 REFINED_HOLD**。方法使用原来已经保存并完成独立检查的 333 个点，收紧全单纯形上界；没有新增优化点、梯度、模型调用或平方根搜索。原最佳份额、可行 lower、原费用、目标阈值和三个旧 HOLD 标签全部保留。

同批新增初态测度的确定性归因界及独立同行报告，并交付 HIA retained outer 和四模态 340-bit Colab 载体的完整冻结源码。后二者在**本出版快照**中均为 source only，不把源码检查、此前单核资格或未纳入本包的其他运行称为本次 retained/340 actual。

固定父提交是 `b5e96fff3b202f5e9459698c5cf450a70fe1840f`，父树为 `955c017354e988cb92b2479885122ca4e942a33e`。新增路径限于 `experiments/multimodal_output_portfolio/continuation_actual_29c216_v54/checkpoint37/`。本准备包不修改 CP36、旧源码、旧结果或 Git refs；根端审阅 upload plan 后负责提交。

## 1. 本批事实和证据范围

| 项目 | 本批状态 | 完整证据 |
|---|---|---|
| 原 3dd6 条件 allocation | 原 333 点 / 324 更新、5 达标 / 3 HOLD 保留 | 新 actual 归档内含原 producer 与原 saved 两个完整 ZIP；CP36 不变 |
| 保存上界收紧 23e9 | actual 成功；8 达标、0 新 HOLD | [根完整准入](allocation_tightening/ROOT_COMPLETE_ADMISSION.json)、[完整结果](allocation_tightening/SAVED_RESULT.json)、[最终 receipt](allocation_tightening/SAVED_RECEIPT.json) |
| 独立结果读取器 01999b | actual 成功；59,930 检查、353 行 | [独立 RESULT](allocation_tightening/verification/RESULT.json)、[独立 RECEIPT](allocation_tightening/verification/RECEIPT.json)、[完整算术流](allocation_tightening/verification/ARITHMETIC_CHECKS.jsonl) |
| 初态测度归因界 | 数学源码、独立 peer 与根端条件通过；实际诊断为空 | [理论](initial_measure/THEORY_ZH.md)、[同行报告](initial_measure/peer/REVIEW_ZH.md)、[根准入](initial_measure/ROOT_PEER_ADMISSION.json) |
| HIA retained outer 956b2a | 冻结源码、安装/运行/reader 模板；新 actual 为空 | [完整 source](hia_retained/SOURCE_ORIGINALS.zip)、[handoff](hia_retained/HANDOFF.json)、[作者范围](hia_retained/AUTHOR_REVIEW_ZH.md) |
| 340-bit Colab 载体 4b9587 | 冻结源码及独立 peer；本批不包含云 actual | [完整 source](law340_colab/SOURCE_ORIGINALS.zip)、[同行报告](law340_colab_peer/REVIEW_ZH.md) |

这里的“达标”只指八个**固定 state、固定 critic、固定系数和费用**的条件 allocation 子问题，阈值仍为原 `1/1000`。它不等于共享 W 全局最优，不等于真实 hard codec 质量提高，也不等于全模态基础模型训练完成。根完整准入明确保留这些否定字段。

## 2. 三个旧 HOLD 如何闭合

以下十进制仅作阅读显示；接受使用保存的精确有理数。全部八例的原 upper、新 upper、lower、份额、标签及来源同时见 [SAVED_VALUE_FACTS.json](allocation_tightening/SAVED_VALUE_FACTS.json) 和完整原始 RESULT。

| 原案例 | 原 gap 上界 | 新 gap 上界 | 未改的可行 lower | 新 upper 来源 |
|---|---:|---:|---:|---|
| `full_support_risk_interior` | 0.00162295524049868658 | 0.0000935827208745876653 | −0.0470976777016414161 | 原 record 128 的切空间强凹界 |
| `max_affine_nonsmooth` | 0.656250000000003192 | `3/1125899906842625`，约 2.66453525910037333×10⁻¹⁵ | `−3/1125899906842625` | 原费用平面 0，给 upper=0 |
| `beta_zero_strong_cost` | `98/16641`，约 0.00588906916651643531 | `5/133128`，约 0.0000375578390721711436 | `−8323/66564` | 原 record 0 的切空间强凹界，给 upper=−1/8 |

第一例新 upper 约为 −0.0470040949807668284。其最佳份额仍为 `(2165/8256, 2219/8256, 955/4128, 327/1376)`。第三例最佳份额仍为 `(32/129, 21/86, 65/258, 11/43)`。非光滑例也保留原接近等权的四个有理坐标，没有替换成新点。

其余五例的新 gap 分别为 `1/2251799813685248`、0、0、0、0，新 upper 保留原 upper。新的 `REFINED_GAP_AT_TARGET` 与历史 `CONDITIONAL_GAP_CERTIFIED` / `BUDGET_HOLD` 是不同字段。发布不会把旧执行重分类为原来已经达标。

这次闭合的实质是对**同一批已评价点的全域上界更紧**，不是实际目标 lower 上升。原算法的停止记录和预算事实仍然有效。

## 3. 收紧公式、成立条件和独立复核

收紧理论已在 CP36 发布，本次落实其 actual 与独立保存算术。若 H 在 Δ₄ 上具有已资格化的统一强凹常数 μ>0，原点 x 可行，保存值满足 H(x)≤u，合法同点超梯度满足 ‖g−ĝ‖∞≤e，令 `Pĝ=ĝ−(1ᵀĝ/4)1`，则

\[
H^*\le u+\frac{\|P\widehat g\|_2^2}{2\mu}+2e.
\]

这个界利用 `1ᵀ(y−x)=0` 和 `‖y−x‖₁≤2`，在切空间放宽可行域后完成平方。边界点也适用；没有假设边界最优点梯度为零。μ=0 时不使用该除法。统一 μ 继承原数学域与原独立检查，不能用单个局部 Hessian 代替。

若原目标有 max-affine 费用，且原 B≤0、C≥0、Q≥0、c>0、β≥0，对每个原费用平面 j 有

\[
H^*\le k-b_j+\max_i(r_i-d_i-a_{ji}).
\]

新 upper 取原 upper、全部原费用平面界、所有可用原点强凹界中的最小值。完整候选顺序和每项来源都保存；没有增添费用平面、选取有利子集或把负 gap 裁为零。新 gap 必须非负、不大于旧 gap，并逐例比较未改的 `1/1000` 阈值。

实际 saved-only consumer 的 job 是 `1a2c505cf01-49c7-1cabf`，退出0，完整耐久 stdout 766 B、stderr 0 B。最终 receipt 记录62,311检查、333原点、8完成案例、0新点、0新梯度、0 sqrt搜索、0原checker调用；内部 elapsed 为0.5967169189971173秒。完整 actual ZIP 为2,120,563 B /54成员，SHA-256 `722628471f925978ac2934f655dec8c7778cde99e665ae7d306859d9c0383f04`。

独立读取器不导入该 consumer 或 allocation solver。它重新实现规定的保存有理运算，读取完整新 ZIP 和其中两份历史 ZIP 的全部52+48成员，连接原 source、normal、receipt、FILE_INDEX、原点和全部费用平面。它检查三种切空间范数表达、所有候选顺序、μ=0分支、min来源、整行最佳点、完整case/全局结果及历史标签。

该独立实际执行退出0，receipt为59,930检查、353条耐久算术记录、274次规定的新有理上界重算，内部elapsed为9.364231425999606秒。**这里不是“零算术”**；零的是新优化点、模型、梯度、原checker、sqrt搜索和项目导入。353行完整记录为117,544 B，SHA-256 `009e156d09beecfc841f6fc4283ba6061b2e83055ef785d91cab2b33d908338f`。

根端最终准入连接实际normal、退出状态、完整日志、全部ZIP和独立算术流。`ROOT_COMPLETE_ADMISSION.json`为7,261 B，SHA-256 `03b8b1baceb7bd454609043ae902091c3bc159d9cf451afb2928928e36387d7c`。本出版准备只再次核保存字节、来源清单和少量已保存标量关系，没有运行科学入口或独立reader。

## 4. 新初态测度证明解决的归因问题

f4冻结联合实验使用两个固定参考输入，初始权重为

\[
p(e)=\tfrac12+\tfrac18\left(\frac{e_0}{1+e_0^2}-\frac{e_1}{1+e_1^2}\right),
\quad p\in[3/8,5/8].
\]

在真正的initial参数h=1/2、β=1/4下，设d=v₀−v₁，

\[
U(p,v)=pv_0+(1-p)v_1-\frac{\sqrt{1+2p(1-p)d^2}-1}{8}.
\]

新增理论与独立同行逐式核对：固定p时，对所有有限实数行值，两个value导数都严格在`(1/4,3/4)`，总和为1；U凹、现金可加，且关于行值无穷范数为1-Lipschitz。d≠0时，概率导数与d同号，绝对值严格小于`(21/20)|d|`，U关于p严格凸；d=0时该导数为0。

因此，只提高较高continuation行的初始权重就可能提高U，不能单独证明固定任务测度下的质量提高。固定任务权重后继473a保留每行内生joint law、初始状态、共享W和reset的梯度路径，只取消跨两个请求的任务重加权路径；不能把所有概率导数一起清零。

`s(e)=e/(1+e²)`的导数绝对值不超过1。真实消费的两个坐标各通过τ=1/1024门时，`|Δp|≤1/4096`。对新行值完整区间令

\[
D'=\max\{|\ell'_0-u'_1|,|u'_0-\ell'_1|\},\qquad E=\tfrac{21}{20}|\Delta p|D'.
\]

则初态重加权贡献的绝对值至多E。若只用原行值盒`[-1/16,1]`，统一上限为`357/1310720`。实际保存概率差和行值区间可给更紧界。

旧、新总U区间为`[L,U]`、`[L′,U′]`时，固定旧权重下的downstream改善包含在`[L′−U−E,U′−L+E]`。若已保存同源反事实`U(p_old,v_new)`，须与其直接差区间相交；空交集报来源或算术不一致。另一条逐行下界是

\[
\frac{a_0+a_1}{2}-\frac{|a_0-a_1|}{4},\qquad a_i=\ell'_i-u_i.
\]

这些是后继saved-only诊断可用的确定性界。**本批没有运行该诊断、没有填收益归因比例，也没有修改f4原gate。** 初态全实数性质不扩大四原子flow、hard codec或实际rational cap的合法域。同行与根端审阅覆盖12个公式及真实6144词门到两个初态坐标的源码链，结论是条件数学与源码映射准入。

## 5. HIA retained outer 与340 Colab的源码进展

retained outer保存原四核、原composition和原saved consumer字节。计划四role各一次acquire/release，6次decode加225分类10次、340分类61次，共77个目标scalar /85个公开服务操作。零decode sentinel一律拒绝；全局trace原字保留，局部consumer view有完整一一映射。独立reader核whole archive、全部来源、请求/返回、owner、释放与实际退出/完整stdout/STATE三方门。

新producer与reader各有240秒work、最多60秒close、300秒绝对截止、360秒normal；单CPU、nice15、AS512MiB，关闭deadline使用`os._exit(124)`。硬截止只保证已fsync前缀和平台日志，不承诺完整归档或所有lease必然释放，不自动扩时重试。77只数目标exports，未把正式服务内部native helper当作零调用。

此包仍需实际运行配置、四role完整资格/evaluation/adoption原件、340 actual fixture和根端normal审阅。它不读取未知管理员配置，不伪造slot观测或opaque ref，不执行自动adopt。所有新实际字段为空。

340 Colab载体保持39dc原七件数学源、原checker和七个保存矩函数。whole cases上限3,735,552 B，采用单整档输出，遵守当前CPU600单文件4 MiB、11私有输入/9输出与180+60/240时钟合同。独立peer已核源码、资源、完整case输出与来源约束；本快照没有plan/execute/collect实际成功或owned release声明。后续安装与私有输入准备记录属于下一快照，未混入本次source-only结论。

## 6. 完整原件、恢复和出版边界

`publication/COMPLETE_COVERAGE.json`对每个纳入目录的每个物理文件列出完整字节pin和恢复位置。直接文件、已存在immutable ZIP与补充完整归档共同覆盖全部所选namespace。`REUSED_BLOB_PROOFS.json`保存复用blob的本地文件、Git blob SHA和实际上传原回执对应关系。

大补充档按最多450 KiB连续原字节分片，INDEX给出每片offset/bytes/SHA、整档SHA和所有成员SHA。可用`publication/REASSEMBLE_COMPLETE.py`由INDEX恢复到新文件；先核每片和整档，再核全部ZIP成员/CRC。分片没有截断JSON、抽样日志或只发布摘要。actual ZIP中的两份历史归档完整保留。

metadata preparation不导入项目、不调用科学函数或服务、不改变refs。已有source状态文件中的`actual:null`及原peer的source-only结论原字保留；新实际准入在自己的execution证据中，不回写旧源。

## 7. 对原全模态目标仍未闭合的部分

本次消除的是八个既定条件allocation案例的gap未达标，而不是整个研究目标的全局blocker：

- 固定state/critic的条件最优，仍需通过一致critic/model误差、真实转移、有限预算与Stop/reset价值递推接到部署策略。本批不提供真实世界律的uniform误差资格。
- 共享W同时改变编码、初态、条件概率和hard输出。单个Hamiltonian的凹性不推出W全局凹性或全局最优；conditional hard-quality-held-fixed VJP仍须与完整真实端点接受门区分。
- 初始任务重加权可能贡献U提高。固定外部任务测度、同一实际输入与费用的完整联合实验需要自己的实际准入，本批归因定理本身没有产生该实验结果。
- HIA retained组合与340原律的完整实际资格仍需按各自合同完成。已定语义的小核和有限组合不能扩大为整个模型、编译链或总体生成质量证明。
- 连续NDU/HJB/QVI的局部一致性、固定费用与时钟缩放，不能代替比较、稳定性、域/边界闭合和全局收敛条件。本批没有新增连续极限定理的实证。

下一步可直接使用的是完整可复核的条件allocation上界工具、初态测度归因的明确误差界、已冻结的有限HIA/340执行接口。后继整体实验继续使用同目标独立值门判定改善或HOLD。
