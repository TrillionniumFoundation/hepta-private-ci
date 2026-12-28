# 四模态质量向量约束：独立源码与数学审阅

## 1. 结论和精确身份

**结论：ADMIT_SOURCE_ONLY_CONDITIONAL_ALGEBRA。** 对本包四个模块、完整证明、实施协议、探索注册文稿及固定八组资格设计，未发现所声明条件范围内的阻断性数学或实现错误。可以据此冻结一个独立的纯代数运行器；本收据不批准真实训练、模型梯度、H 服务或权重采用，也不将未实现的完整 Jacobian / 严格值生产者补写为已通过。

审阅对象是作者恢复后的独立交付包：

- 根：`/workspace/scratch/29c21622cfa1/ndu_joint_quality_vector_constraints_delivery_v1`。
- SOURCE_MANIFEST.json：2,790 B，SHA256 `1456a5b447433f70bcab417f7d27c680d6b4551d8dae752fd98a10f92265198e`。
- SOURCE_ORIGINALS.zip：187,394 B，SHA256 `12a0cdeb11b112caf7193a9da3ad2801934329f904d0a244887d8461cccc2cb0`，17 个成员。
- 本次完整读取 13 个原创源/文稿/模板文件；另读恢复身份、原缓存 handoff 和静态记录。完整路径、字节和 SHA 在 READ_LIST.json。
- 独立元数据运行实际 exit 0：16 个 manifest payload、17 个 ZIP 成员、13 份原缓存 UTF8 / Git blob 身份、4 个 Python AST / compile-only 全部匹配。输入在结束时重读同字。详情见 METADATA_REVIEW.json 与 METADATA_EXECUTION.tool.json。
- 候选模块导入、候选函数、QP/数值样例、gradient、FD、模型、H 和 Git ref/tree/index 写入均为 0。

原 CACHE_HANDOFF 和 SOURCE_ONLY_SCOPE 的 offline/pending 内容按历史保存。新 STATIC_VALIDATION_AFTER_RECOVERY 和本次元数据收据说明其后已发生的源码核验；不把早期 pending 文稿静默改成成功。作者 READ_LIST 中旧依赖的 SHA 仍为 null，本审不声称已恢复或重新全文读取那些旧文件。

## 2. 四个模块的完整审阅范围

| 文件 | 字节 | SHA256 | 全文关注点 |
|---|---:|---|---|
| source/bounded_rational.py | 5,036 | dbe28ad837722199b465b7b61c9602326639469526674e507d4ef7a88c9b3e2d | 严格 int/Fraction 输入、位数/工作计数、PSD 消元、奇异线性系统及 retain 回调 |
| source/feasible_direction.py | 7,133 | 478237e6295fd6dbc59fd67319ae76911576ad7eb4dbb4cb83c1ab6763391026 | 每个活动集、KKT 各项、退化、Farkas、返回前保全 |
| source/step_acceptance.py | 12,629 | 6ddb2fca2918d245e407f8a620c52e244215f844ae24b09da12030fd1558feed | 误差下界、固定步长、真实位移、四初始质量地板、条件性 reference 接受 |
| source/exploratory_registration.py | 6,544 | b1553c703ffab02f18403573081f974225a2c87be68331b37545e17891c149ff | 新 profile / 授权 / exact-key 观察、unknown 历史、旧 V1 门不变 |

完整理论 THEOREMS_ZH.md 的 SHA 为 `c80381403717c7f22a851fa2ee087ece6ab2f047f9eefeed6dfafdbd238b2767`；完整实施协议为 `2419c55d48d170e17d3f9c7de519e4053f2967c17f0677d4117e5603057adbbc`；资格计划为 `7c3a385cabcce29962c74fae6d517454c81ecd15e459a6b6386a3e0da48b4886`。以下结论均基于这些实际原字，不只是作者 handoff。

## 3. Gram QP、退化和全局性的准确范围

给定真正的同 owner 梯度、固定正定度量 M 和 A，以
\[
\min_d\frac12d^TMd-g^Td,\qquad Ad\ge b
\]
为当前方向问题。拉格朗日函数是
\[
L(d,\lambda)=\tfrac12d^TMd-g^Td-\lambda^T(Ad-b).
\]
因此驻点为 \(Md=g+A^T\lambda\)，源码的正号 lift 正确。令
\(q=AM^{-1}g,\ G=AM^{-1}A^T\)，活动行满足
\(G_{II}\lambda_I=b_I-q_I\)。源码同时检查全体约束、乘子非负及互补，不能只凭解出活动行宣布接受。

每个被接受 face 的 \(g^Td\)、\(d^TMd\)、primal objective 与上述 lift 一致。M 正定保证唯一的是 primal 方向，不是乘子或 face。首次 KKT 即停并不会放弃更好的 primal，因为任何满足这些条件的方向已经是同一严格凸 QP 的唯一解。

退化处理没有人为 jitter：

1. require_psd 对正 Schur pivot 做对称消元；遇零 pivot 时要求剩余该行全部为零。这是 PSD 的必要且充分的逐步条件，零对角但非零剩余交叉项被拒绝。
2. solve_nonsingular 的 None 只表示该子系统奇异，_face 记录 SINGULAR_FACE，而不是宣称原问题不可行。
3. 对非空闭 polyhedron，严格凸 coercive 目标有唯一最优点，polyhedral normal cone 给出非负活动法向表示。对该表示用线性依赖消去，可选线性独立的活动子集；在 M 正定时对应 Gram 主子块正定。因此枚举非奇异子集有覆盖依据，不需原所有活动法向满足 LICQ。
4. 全部 face 未接受仍只报 HOLD_NO_KKT_FACE；算术/位数/回调异常不会变成数学不可行。

单凭一个对称 PSD 数字矩阵不能证明其来自真实全图梯度或指定 M。函数明确返回 actual_joint_gradient_binding_verified_here=false；实施协议要求另存同 owner 的五列与构造原件。这个外部来源门仍是实际训练前提。

## 4. Farkas、零方向与保护锥

若 \(z\ge0,\ z^TGz=0,\ z^Tb>0\)，则由 M 正定，
\[
z^TGz=\|A^Tz\|_{M^{-1}}^2=0\quad\Longrightarrow\quad A^Tz=0.
\]
左乘 \(Ad\ge b\) 即得矛盾。verify_farkas 的方向和严格不等号正确；它只证明所给线性系统不可行。

b=0 时，用驻点左乘 d 并利用互补得到
\[
g^Td=d^TMd.
\]
源码的精确一致性断言成立。非零方向有严格一阶 J 增益；d=0 的结论只限当前保护锥。保护全部四个质量梯度，即使当前某些质量有正 slack，也比真实活动约束切锥更保守。原稿已经明确这个区别；本审不把其停点扩成全模型、其它 mask 或所有可行曲线无改善。

THEOREMS 的 Gordan strict alternative 与稳定 face 导数亦正确：固定独立活动集和严格互补/非活动严格 slack 下，对 \(G\lambda=b-q\) 微分得到式 (8)，再微分 \(Md=g+A^T\lambda\) 得式 (9)。退化、零乘子或切换处没有普通导数保证。本包不实现 meta-gradient。

## 5. 误差界、有限步及实际 owner 位移

robust_slopes 的条件性下界直接来自配对范数：
\[
(\nabla f-\widehat\nabla f)^Td\ge
-\|\nabla f-\widehat\nabla f\|_{M^{-1}}\|d\|_M.
\]
检查 \(R\ge0,\ R^2\ge d^TMd\) 后，
\(a_i=\widehat\nabla f_i^Td-\epsilon_iR\) 是合法下界。这里的 \(\epsilon_i\) 必须是真实全导数误差上界，不能由普通 F64 梯度值或 FD 吻合替代。

bounded_steps 确实逐个保全所有预声明步长，再选首个满足条件者。检查的是
\[
t a_J-\tfrac12 B_Jt^2>0,\qquad
\sigma_i+t a_i-\tfrac12B_it^2\ge0,
\]
并要求整段准入。代码中的 B 是方向余项常数；若从 Hessian 范数 L 得来，应乘 \(\|d\|_M^2\)。没有偷用旧 policy-only H50/J90。

当 \(\sigma_i=a_i=0,\ B_i>0\)，所有正 t 的通用质量下界为负，应 HOLD；当 \(\sigma_i<0\)，缩步可能失去充分性，代码没有错误地假定越小越好。固定八步上限与严格降序输入也未变为自适应搜索。

displacement_check 与理想 t d 是不同入口。它消费真实存储 owner 差 \(\Delta\) 的线性下界、非负余项损失和完整 segment/derivative 报告：
\[
\text{gain}\ge D J[\Delta]_{\rm lo}-R_J,\quad
\text{slack}_i\ge\sigma_i+D f_i[\Delta]_{\rm lo}-R_i.
\]
因此逐坐标 clip / round 后不能沿用原 t d 的证明。source hash 不同也不单独证明数学位移非零；仍须外部核验真实 \(\Delta\) 与这些报告的对应。helper 的 conditional scope 已明确，不应将 metadata 字段当成完成该核验。

曲线二阶修正的文字论证只给存在性：活动切向行需要 \(a_i^Te+d^T\nabla^2f_i d>0\) 及适当局部余项。原稿未把这个存在性当成已实现的有限步准入，范围正确。

## 6. 四质量 reference 接受与共同定义

四个 \(H_m\) 是新定义的 fixed-eta normalized gross modal CE，范围 [0,1]；它们并非原联合 external CE 的四份重命名，不重复扣四次现金。费用继续按固定 J 规则处理，硬路径资源另验。

accept_reference 要求三者分别有完整 forward、outputs、路径资源、共同 reference 域和独立严格 enclosure，固定输入/目标/效用/价格/质量定义。其返回的充分门
\[
J_{\rm trial}^{lo}>J_{\rm current}^{hi},\qquad
H_{{\rm trial},m}^{lo}\ge H_{{\rm initial},m}^{hi}
\]
足以保证所声明 reference 上的严格 J 改善和四项初始地板。地板不随下降的 current 重置。它不是逐轮要求四 H 同时严格增加，也不是验证未曝光分布。

不同候选可以有不同策略、状态和生成输出，但相同的是外部定义。每候选 lower/hard 的同 law 比较另需固定其内部策略/系数/共同域。完整 actor–value 耦合 Jacobian 不能从 fixed-policy 非扩张推出；实施协议已经要求两条路径累加。

该 helper 不读取或验证 enclosure producer，本审也未执行任何真实 reference 求值。因此它的 PASS 只能读成“已独立准入的证据满足充分区间关系”，不能读成“给它几个 SHA 和 true 即获得实际科学资格”。仅 F64 点、lower-only 或旧 fixed-terminal strict bridge 都不自动准入 generator-changing hard 图。

## 7. 固定八组资格计划的手算核对

以下为纸面解析检查，**未执行这些矩阵或调用四模块**。

| 组 | 独立关系与计划是否一致 |
|---|---|
| V01 | 全一 Gram 可取 \(g=a_i=1\)；无约束方向 d=1 满足四行，\(\lambda=0,\ g^Td=\|d\|^2=1\)。重复行不妨碍接受。 |
| V02 | \(g=e_1,\ A=(-e_1,e_2,-e_2,0)\)；可行域 \(d_1\le0,d_2=0\)，投影为 d=0，第一行乘子 1 可给驻点。 |
| V03 | \(g=(2,1), A=(e_1,-e_2,e_1,0)\)；可行域 \(d_1\ge0,d_2\le0\)，最优 d=(2,0)，第二行乘子 1，内积和范数平方均 4。 |
| V04 | \(d_1\ge1,-d_1\ge1\) 矛盾；z=(1,1,0,0) 的法向和为零、rhs 和 2，Farkas 严格证据正确。 |
| V05 | 首质量下界 \(-t^2<0\)，三个正步均不得充分通过。 |
| V06 | 首质量下界 \(t-1/16\)：1/8、1/16 通过，1/32 不通过，验证的是充分门非单调而非函数必不可行。 |
| V07 | 实际 \(\Delta=(0,1/16)\)，J=e2 给 1/16；质量 (1,-1) 给 −1/16，理想方向可行不能挪给 clip 后位移。 |
| V08 | 新探索 history unknown 可以被明确披露；same-key UNKNOWN、缺 pin、saved-word / lower-only 实数入口应拒绝。它是 synthetic metadata 检查，不是实际训练准入。 |

按实施协议的调用组成：4 QP、1 Farkas、1 robust_slopes、2 bounded_steps、1 displacement、2 reference-format case、3 registration case，共 14 次公开函数调用。对固定 k=4，每个 QP 至多 16 faces，含 request/domain/return 至多 19 项，四个最多 76。其余所列请求/项/返回合计至多 26，普通完整路径共至多 102 项；128 项保全预算有余量。这是静态计数，不是已运行计数；额外 outer 控制/失败也要进最终字节账。

计划尚未提供可执行 outer，且 robust_slopes、reference-format/registration 的完整 synthetic 参数和 V05/V06 segment 值还须在运行前物化到冻结 REQUEST。这些不能在看到运行失败后选择或调整。该未实现状态已在原 plan 明示；不阻断本次代数源审，但不能把文稿当成已经可启动的正式 normal。

## 8. 位数、存储、失败保全和运行边界

- int/Fraction 是显式 exact algebra 输入；bool/float 被拒绝。公开 256-bit 与内部 4096-bit 门不是导数误差认证。
- exact PSD 与 Gauss–Jordan 的乘加除后即时检查；奇异、位数耗尽、算术/回调错误分别保留，不能充当数学 infeasible。
- 单次请求最多 8 约束/256 faces/300,000 个被计数算术/270 个回调项。固定资格使用 k=4，未扩大到最大矩阵扫描。
- Trace.emit 要求 durable=true 与完整 64hex SHA 才返回。但它只是回调 ABI，不是磁盘 fsync/readback 实现；后续 outer 必须提供真实 store、原请求字节门和独立绝对截止。
- 每个完整 tested face / public return 在被消费前先交回调。保全本身失败不能承诺继续写成功失败报告；外层须保存其原异常和已完成前缀，拒绝成功。
- 每项 170 KiB、128 项为 21.25 MiB，文稿提供 24 MiB 原件和 25 MiB ZIP 的固定预算并不依赖压缩。固定 k=4 的返回结构比此门小，但全部 setup/controls/index/source 必须由最终 outer 一并核账。
- 60 s / 256 MiB 是待实现运行器的封顶设计，本审没有实测其完成时间/峰值，也不批准未知 runtime 权限。

## 9. 新探索协议与实际联合训练剩余前提

exploratory_registration 精确要求独立的新 source/profile/key，保留全局覆盖 incomplete_unknown、同 profile 历史 unknown_not_proved_absent、627 缺件仅作为既有观察、不改旧 V1 gate。它拒绝旧 hard-floor MF、新 holdout / first-ever / population-generalization 宣称、same-key issued/UNKNOWN，以及没有独立 root/runtime/resource 准入。

三模板仍为 null / false / unobserved，不能构成真实启动 binding。passing metadata 也不发出任何服务调用。历史未知不被抹除；只把当前科学问题限定为披露后的开发性方法研究，不依赖无法证明的全球首次断言。

当前仍没有五目标实际完整 Jacobian producer、generator-changing hard enclosure、encoder backward 或最终 finite-trial normal/store runner。作者旧依赖的 SHA 缺失继续明确保留。它们是实际联合训练的输入门，不是本代数包已经执行失败，也不是要新建若干“文档 blocker”。

**后续顺序建议：** root 先冻结上述纯代数 outer 的全部 synthetic 请求与保全器，唯一执行固定八组；随后把真实同 owner 的五列导数与 M 显式接入。实际 candidate 必须有新的硬输出、四初始地板、同 J 和 all-path cost 原件。当前源审不替代这些步骤，也不支持性能、自然四模态泛化或全模型联合训练的成功结论。
