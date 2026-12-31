# 后续实际支配核验的绑定设计（尚未执行实际读取）

## 已冻结的数学接口

`audit_domination(gram, w, columns, left=Fraction(0), right=Fraction(1), c=None, trace=None)` 的函数内部只处理精确有理数。结果为 exact hex ratio 格式的 JSON 安全对象。完整域结论同时要求：调用成功、全部输入身份通过、`scope.full_positive_domain_covered=true`，以及 `minimal_selector_is_joint_optimal_on_domain=true`。其中 gvv=0 的结论来自 PSD 和 κ 无关性，不伪装成执行了逐列支配比较。

本次作者资格没有 NPZ 读取，也没有创建或运行任何实际候选。以下是独立实际 wrapper 应满足的规则；本文不声称该 wrapper 已经实施或通过。

## 1. 绑定同一数学对象

实际请求应固定：原始 parent id；原 source manifest；global source freeze；原 analytic archive 及其 manifest；global coefficient archive 及 candidate manifest；global solver witness；对应 public result。若复用已有严格/存储/uniform 审计的身份链，须绑定该审计的结果、operator receipt 和执行 freeze，不能只引用目录名或“最近一次成功”。所有公开代码只包含公开 SHA 和接口；实际路径及逐列向量按原私有材料管理。

最小必要数值是 full Gram、c、w、C、D。可靠实现可只解码两个现有 NPZ 的所用成员：analytic 的 C/D/original_selected_head，以及 coefficients 的 a0/a1/v/w。归档整体 SHA、完整成员名 roster、所用成员 dtype/shape/bytes/SHA 都需匹配各自既有 manifest；未解码成员不声称完成新的数组身份核验。原 input 与 parent fields 的物理身份可以由已经通过且精确绑定的既有审计继承；若缺少该依赖，就仍须执行其原始验证，不能仅凭文件名推断。

从存储 F64 逐值转成 exact Fraction；以这四个系数向量重新精确形成 Gram 的全部 9 个条目和 c=Σw²，逐项比较 solver witness 的精确比值。不能用 F64 点积代替这一检查。w 的每个 F64 bit 必须等于 analytic.original_selected_head，并接上已验证的 input.head 选行映射。完整 cross 项全部保留。

当前冻结定义为 `alpha[j][l]=Fraction(6)-Fraction(float(C[l,j]))`、`beta[j][l]=-Fraction(float(D[l,j]))`。需确认 dtype 确为有限 F64，列数及 42 条显式 floor 与冻结维度一致。`Fraction(float(...))` 在这里仅用于准确读出已存 F64 值，不用于把新有理数转回 F64。

读取后只调用 `audit_domination(...,left=Fraction(0),right=Fraction(1),c=c,trace=owned_dict)` 一次。调用前先把 owned trace 绑定到待输出结果；失败也保存部分读取和有理工作计数。此流程不运行 scalar.solve、coefficient.extract、candidate_factors、packet decoder 或模型 forward，也不写新权重。

## 2. 执行与输出口径

实际 wrapper 的源、请求、profile、入口、依赖模块和既有独立资格结果须先冻结。建议沿用 1 CPU、512 MiB、180 s 上限；实际是否达到此资源范围需由真实 operator receipt 判断，不能从本次小型合成运行推断。

所有读取/核验均区分 attempted/completed，记录归档打开数、真实 np.load 调用/返回数、所用成员解码数、精确 Gram/norm 的次数以及唯一核心调用次数。完整源、请求、metadata、归档身份在前后复核；所用 ndarray 身份在读取后与结束时复核。原归档文件大小不等于物理或逻辑 I/O bytes；未独立测量的总 I/O 保留 null。

核心私有结果包含每列新线、最小 slack、临界点和可能的正 u 反例，应存入私有 witness。公开结果可包含：父对象和来源 SHA、维度、全域标志、支配列数/违反列数、是否 gvv=0、聚合最小 slack、原线数 cap 是否能容纳非冗余新增线、完整工作计数、operator 成本、以及私有 witness SHA。公布逐列对象前另按现有数据公开范围审查。

## 3. 两类成功完成的实际结果

**支配成立。** 数学审计完成且所有列 h≥ℓ，则旧 κ=h 就是完整可行 κ 族的最优 selector。旧理想标量全域上下界可迁移到扩大后的同一实数族，且旧值函数获得 2c 强凸性。无需新候选、重新优化或 forward 来证明这项范围扩展。此结论仍不扩大到 F32 舍入后的全部权重族。

**支配不成立。** 数学审计同样可以成功完成，但范围扩展未闭合。私有 witness 提供至少一列及严格正 u，使将 κ 从 h 提到 ℓ 可精确降低能量。该解析取值点不是已构造、存储或验证过的新模型。不得把审计成功写成“原 selector 已全族最优”，也不得把 false 当作工具异常后无记录重试。

下一阶段如需重新优化，必须保留新增线的 exact Fraction 系数，使用全新且明确扩大的数学协议。每列 42+1=43 显式线可符合当前条数 cap，但总折点/bit cap 仍可能失败。实际存储候选、margin/probability 检查和统一存储界都需要各自相应的新身份，旧实际结果不能直接充当新增候选结果。

## 4. 作者资格计数的精确解释

一次作者测试 subprocess 完成 12/12 组。原 `AUTHOR_CONTROL_RESULTS_V1.json` 的 `audit_calls=48` 字段是测试包装器持有的 **48 份 trace 记录数**：35 个成功调用、13 个预期失败调用。另有 1 个传入非空 trace 的入口拒绝控制，刻意不创建/改写调用者 trace，因此不在该记录表中。合计实际到达 API 入口 **49 次=35 成功+14 预期拒绝**。

原测试输出、operator、执行源字节和 source freeze 均保留；此次计数说明不修改原记录、不增加控制重跑，也不把没有 trace 的入口拒绝伪造成有部分算术工作。成功/拒绝的具体组名和 source SHA 可以复核这一差别。子进程 wall/CPU/RSS 只计这次合成资格，不能并入实际模型或权重实验成本。
