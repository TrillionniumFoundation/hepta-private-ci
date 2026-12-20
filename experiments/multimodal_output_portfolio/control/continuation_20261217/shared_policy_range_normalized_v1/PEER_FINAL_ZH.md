# Range-normalized shared-policy source：独立静态数学窄审

## 结论与固定对象

已审 SOURCE `2267e181a0b785b4f0744753f925716e16a546b9`（1,122 行，59,862 B，SHA256 `1651e6f0f989c1c2706eae03915ffd8e13bd60632cdebcf98a3b6613f2f74520`）及其相对已审观察域修复版 `d4d4e146ae36ed46f63f2a5f906c1d1e66a6c19a` 的 17 组精确差分 `8fedd0abe942b4abdb22838a43766b88f9d9d650`。17 组顺序偏移、唯一前像、完整正向与反向恢复一致；8999 B adjoint 前缀完全相同。新增字段的生产与消费、实际 cohort 梯度和 dual 更新、选择及输出路径均已静读。本声明范围内未发现剩余静态阻断。未执行、导入、AST、优化或发起任何科学/云任务。

## 数学与实际接线

1. 每个固定 context×modality 的 \(s=\max_{73}Q-\min_{73}Q\) 以 Fraction 精确求得。正尺度下 \(C_n=(\mathbb E Q-\kappa)/s\)，故 \(C_n\ge0\) 与原约束等价。每叶先精确形成 \((Q_i-\kappa)/s\)，随后仅作一次 float 转换；代码未先相减两个已转换的近单位浮点品质来形成此系数。
2. \(s=0\) 意味着整支持品质常数。准入以精确 Fraction 验证常数不低于原 \(\kappa\)，随后把该已满足行设为 inactive、normalized residual=0、品质梯度=0。该行可能有正 slack，但删去的是不影响参数最优性的常量项；不能将“inactive”的零误称为原 raw slack 等于零。
3. 新 \(L=\tfrac18\sum_c[U_c+\sum_m\lambda_{cm}C_{n,cm}]\) 与实际叶质量 sensitivity 使用同一 centered normalized coefficient。对未归一化叶 mass 的导数是该系数；后续 mass/q、\(11/16\) softmax、\(1.5\tanh\) 与共享 115 参数链沿旧式。全局 \(1/8\) 仅在参数梯度中除一次。
4. 新 dual 更新为 \(\lambda_n\leftarrow\operatorname{clip}_{[0,128]}(\lambda_n-4C_n)\)。它对应全局平均 L 的 dual step 32。按 \(\lambda_r=\lambda_n/s\) 表回 raw 单位，cap 为 \(128/s\)、每请求 raw residual step 为 \(4/s^2\)。这是明确的新预条件与乘子限制；不等于原 cap128/step4 的参数化重写，不承诺相同 Adam 轨迹。
5. 原 raw quality/support 可行规则（非支持保证行需 margin≥1e−10）、常数行精确判定、训练候选选择与 reference F32/Hamilton 后的 32 个原有理品质门保持原式。normalized residual 没有替换这些 gate；它仅供新 L 和 dual 更新。源仍对全97迭代无可行时保留最终诊断候选，不冒称可行或部署。
6. 新 source 保留 public history 完整帧哈希与 actor 22 F32 词的独立准入；此前真实 v1 的跨域相等错误不回归。baseline677d、原95899阈值、固定8训练树/73叶、三公开递归 profile、两96步配方及完整正支持未变。

## 计量、证据与边界

精确差分及 definition 原字比较是纯字符串检查；12项数学结论为独立手工证明，不是运行梯度检查。原 finite-difference menu、192 Adam/6144 dual row updates/144 integer allocations 均未被本审阅执行。源中的 numerical margin、float mass residual 与 central difference 不提供精确实数梯度或真实 Torch 语义的证明；新阶段仍须正常终态、全部五原件与真实 after-child attestation。

代码将 normalized residual 保留在 cohort 返回顶层；TRACE 的逐迭代 roots 仍按原 raw quality/margin 保存，不能将其直接冒称原始 normalized residual 逐词记录。本审阅不声称实际训练会可行、改进、泛化或闭合原 CE 全局最优，也不据新的尺度推断旧失败唯一原因。原失败记录保留，本文未改作者源码或门。

## 输出与环境补充

按固定旧实际 TRACE 的字段形状（仅作保存 JSON 结构参照）及固定八树的八个恒等 text=1 行作纯字节上界：所有可变有限 float 均按最长24字符、所有可变 bool 均按5字符，原text品质与原κ的零差按常数原样；双profile各97记录不变。旧形状上界为1,028,579 B；为新增METHOD及schema/两布尔字段额外预留4096 B后为1,032,675 B，仍小于单件1,048,576 B。METHOD源文本加512 B字符串/字段余量仅1332 B，不超过该预留。此检查未调用源码、模型、cohort、optimizer或exp/log。

其他四输出没有扩充迭代数或大媒体：ADMISSION/RESULT增加32个固定尺度行，GRADIENT_CHECK增加固定METHOD文字，CANDIDATES增加所选profile的normalized residual小矩阵及METHOD。原create-only单件1 MiB/五件联合3 MiB、CPU32s/work-wall45s、原实际外层process限制均保持；读写或资源失败仍必须按原prefix保留，本文不承诺未来运行时间。normalized residual未逐迭代单列TRACE的范围如上。

新producer固定实际ColabCPython3.13.18，先前失败的local reference为CPython3.12.16。即使后续可行，也只能先证明该新方法与该新环境下的实际结果；不得把两个环境结果差异全部归因于归一化。对严格方法因果消融的环境一致性，本轮未另作新执行。
