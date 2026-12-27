# 原始 head 半径、完整父模型与 body 修复边界

## 结论

原 Q147／Belief49 的 L2≤4 约束只覆盖 **196 个输出头参数，中心是原始父模型 P（fit_53_A）**。它既不是相对于 R3 的球，也不是覆盖 4,324 个网络参数的球。R3 为后来的可行头部；e6 是沿该链进一步修改的工件。

原 W1 第 3 列清零是固定的既存 body 改动，原 compiler 明确把它排除在 head norm 之外；原结果另行报告 head 与固定 W1 改动合成的 whole-network norm。显示该数值不等于新增一个全网络半径门。[S2–S4]

本次完整恢复 P、R3 及其原 manifest，核对共同 parent196 和 e6/R3 谱系。只进行源码阅读、字节／JSON 身份比较与588个已保存头字的F64序列化；新增范数、点积、模型、Actor、DP、权重候选及旧实验重跑均为0。

## 1. 哪些参数被原合同约束

原 Actor 网络为85→48→4；每个 head 行以48个W2字接1个b2字排列。[S1]

| 集合 | 维数 | 原合同的范围 |
|---|---:|---|
| W1及b1 | 48×85+48=4,128 | 原196球不覆盖 |
| W2及b2 | 4×48+4=196 | Q147与B49均包括bias |
| network合计 | 4,324 | 只是四个网络张量的总数 |

工件中的core、confusion、状态表等不由4,324这个数涵盖，不能据此允许修改这些字段。

joint_curvature_compiler.py 的 head() 恰好抽取196维；HEAD_RADIUS_SQUARED=16。exact_check() 逐精确有理数形成 head−parent，再核平方和不超过16。因此原门是
\[
\|H-H_P\|_2^2\le16.
\]
原文件头还明确说明固定W1 charge-column删除位于head norm之外。[S2]

run_reference_ray.py 在原R3科学过程内实际绑定完整P与reference：head(P)逐uint64字等于编译问题parent，head(reference)等于compiled reference。freeze_candidate()只写W2/b2，并核其余字段保持reference，W1相对于P只有第3列清零、b1相同。[S3–S4]

R3结果将全网络距离显示为
\[
\|\theta-\theta_P\|_2^2
=\|H-H_P\|_2^2+\|W_{1,\mathrm{deleted}}-W_{1,P}\|_F^2.
\]
这里后一项是固定既存代价；它没有被纳入原head半径接受条件。

## 2. parent、reference、q0 不可混用

后续共同Q147编译器以R3的Q为q0，固定R3的B49，并沿用原P的parent196。剩余Q球为
\[
\rho_Q^2=16-\|B_{R3}-B_P\|_2^2,\qquad
\|Q-Q_P\|_2^2\le\rho_Q^2.
\]
q0=Q_R3是初始点／目标参照，球心仍为Q_P。[S5]

旧reference-objective cap在共同问题中明确没有恢复，不能将这个未采用的cap重新混作原46,686门的接受条件。旧比较余量、固定H、Belief trust、世界／状态身份与半径是不同的约束。

## 3. 完整原件及实际保存字核验

| 角色 | 字节数 | SHA-256 |
|---|---:|---|
| P：fit_53_A |162370|f08c9cf21a819ab3b666447533caa3cfbc022a3da2da4ea11df07d8268513edd|
| 原reference |162021|b7a831c5cf7f0e76c0e4cbe87735ca7af134d35451d1aa9ebf9245cf94656870|
| R3 |162023|90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff|
| e6 |162017|e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4|

P、R3、reference均为原gzip完整字节，没有重压缩或重建。R3私包23,396,976B／36b37500c7bd5ac54b82895366613cc4b5afe485d5cd16dc7abad9941d5cd51f有467成员；本次对原R3输出manifest的385条全部核SHA。共同编译私包8,893,922B／98e93552d718f7e45f0c8204fd77946443a48286cd4b46ed8bdef49ed52b4429的56个manifest条目全部吻合，含manifest共57成员。[B1–B2]

SHARED_PARAMETERS.f64le的686个F64字依次为q0、lower、upper、B49、parent196；parent196在[3920,5488)字节切片。[S6] 本次独立原字检查全部通过：

1. P的head196等于该parent196。
2. R3 Q147等于共同q0，R3 B49等于共同固定B49。
3. e6 B49等于R3 B49。
4. e6全部非head规范化JSON字段等于R3。
5. P只按原规则将W1第3列设为0.0后，全部非head字段等于R3。

检查只解析3个保存Checkpoint、序列化588个头字，不计算范数。它不证明当前运行时重新算H会逐字相同。[B3] 较早13,452状态完整mapping原结果也绑定相同P与捕获规则；此次只恢复该8成员包，没有再运行其检查程序。[B4]

## 4. 新body路线必须显式定义的问题

修改W1/b1后，旧保存H不再固定；原46,686门不能直接替这一新网络验收。可以另立以下明确合同，但不能自动继承任何一个：

- 保留原head≤4，再冻结body预算ρ_body；
- 冻结覆盖全部4,324维的新联合预算ρ_network；
- 先仅报告body所需距离与收益保护条件，在预算确定之前不声称准入。

本报告不将ρ_body或ρ_network默认设为4，也不因此宣布body修复不可行。既有P完整参数已经找到，缺的是新研究定义，不是用R3冒充P。

设P和e6的第j个隐藏单元分别为86维p_j和e_j，T4实际分离方向为精确归一化u。只把一个单元改为κu、其余47个保持e6时，body相对P的距离为
\[
D_j(\kappa)
=\sum_{k\ne j}\|e_k-p_k\|_2^2+\|\kappa u-p_j\|_2^2
=A\kappa^2-2B_j\kappa+C_j,
\]
\[
A=\|u\|_2^2,\quad B_j=u^\top p_j,\quad
C_j=\sum_{k\ne j}\|e_k-p_k\|_2^2+\|p_j\|_2^2.
\]
下一诊断可一次输出全部48条多项式和闭射线κ≥0的放宽域下界，不选单元、κ或候选。若最小值只在κ=0取得，对真正严格分离gate所需κ>0仅是下确界／必要下界，不能称已实现的gate。没有新半径时，该下界只报告距离，不能形成预算通过／拒绝。

κu的理想几何不自动覆盖F32储存：若要对stored参数作排除，还需量化误差包络。head权重与bias的完整交叉项、被合并旧unit的输出误差、实际first-legal行为也需独立验收。完整4,324参数仍不包含core表修改。

## 5. 已有明确策略目标，但没有神经实现

已保存因果a在两law上恰有共同负集合{11,14,17,20}。随后独立8行二级比较b全为正；在相同有限共同DAG、精确保存值、固定law及原Bellman条件下，将四处恢复R3、其他处保留e6的策略逐状态不低于R3和e6。

后继必须绑定该278B策略原字：c6edf7055a137ac07414cd067bcc33c8739d44f76ac4a058d7368f4ea858d43b。本次只读a/b已存结果，没有重算残差、策略价值或DP。

T4/C593的实数严格仿射可分性提供了一个方向，不等于该状态策略已有网络实现；也不等于F32、预算、全部177世界或NDU最优已经通过。后继几何合同只研究这个已固定问题，不重新选择目标点或LP。

## 6. 来源及审阅范围

[S1] 原joint_deploy.py，4445B／c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26。

[S2] 原joint_curvature_compiler.py，13906B／c3aa2f9b40550a090ae0d1b1d05636e82473cab9d7a1367e80918f95cd542c66。

[S3] 原run_reference_ray.py，8800B／507f4aaa5632fe8aab24d8a38cb26f5c35b3d73bb4c5315269fee0b0ab3f395b；原R3 protocol，3570B／eeb3707179c7544964bafc99c30050a4e95c93b7ee0baa99c4e39e12a9483576。

[S4] 原run_reference_v2.py，18122B／f3a01581c8fdf14f99655722be809f86eda999f5e5364c6fb329065e1044ad36。

[S5] compile_same_q147_rows.py，22091B／d3a0c50efa396369593748a1efd3e5c8fcd9c3b9250c8fa2cc75c37b52b85ce4。

[S6] shared_q147_codec.py，8464B／5f70e6e08ac388a7e93ad5d25d0cc69eb0d70167bdac982f506d64828947c8bc；SHARED_PARAMETERS.f64le，5488B／03df48130e871f380525541268c41399b3fb9f3b1df64916063902b40e3dbe4a。

[B1] ORIGINAL_R3_ARCHIVE_SELECTED_BYTE_REVIEW.json，5733B／09103b3e7a651857f70153b6f321e063d28779f286d8594005cdfdfc9cf3c0ef。
[B2] COMMON_ARCHIVE_FULL_BYTE_REVIEW.json，12063B／4e2b87673f360887a371e0ddbdadc4653008972dbd057bde14a75e11779056fa。
[B3] ANCHOR_STORED_WORD_LINEAGE_REVIEW.json，2966B／d6448f819935fee6589b3c09a75698716d8987a7315b22e801976722863bc8aa。
[B4] 原mapping RESULT，47179B／67ee41550b9dbb55a6172f45f0ac49a92ba85a110927d965c0f3319c319e2b84；其完整8成员已原字恢复。

原公开交付：[R3 DELIVERY_STATUS](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8a06b4c20eb0a5706ef22604c5b14d4ee87c420f/qualification/wsp_joint196_r3_original_delivery_20261220/DELIVERY_STATUS.json)。原Q147报告将whole与head分开：[validation_support.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/93f967666d88a4a7193f41f3042d068bb501b3fc/qualification/wsp_q147_fixed_point_validation_20261220_4e1f_r1/validation_support.py)。

完整私有证据包保留原工件、源码及回执。公开文件只提供方法、身份及核验结论，不含参数数组或私人目录。
