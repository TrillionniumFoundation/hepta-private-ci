# 已发布 HX 全域资格结果的只读增量核验

## 结论与范围

上游已发布的固定 BASE 理想 HX 结果不再是“尚未执行”：保存的 RESULTS 与 PUBLIC_RECEIPT 记录一次 HeptaRuntime Colab CPU 科学执行，原资格 12 项全部通过、结果为 accepted。本次复核对两份 JSON、六份冻结源码及其摘要做了 **19 项字节身份、精确有理数比较和记录一致性检查，19 项通过**，并单独保留一个十进制展示差异。

这不是第二次科学执行，也不是重新证明全域场。复核程序只使用 Python 标准库读取字节、JSON 和 Fraction；没有 import 金融模块、调用区间原语、重新生成场或启动云作业。完整记录见 [HX_PUBLISHED_RESULT_RECHECK.json](HX_PUBLISHED_RESULT_RECHECK.json)。

## 可核验的已发布事实

| 项目 | 本次从保存记录核对的结果 |
|---|---|
| 冻结科学源码 | 93bbb130433dc0a2579e82bfa99a7682cee342ec；RESULTS 所列六份源文件 SHA256 全部匹配 |
| 原 RESULTS 身份 | 137,855 字节；SHA256 199ede83c488c61c2aa275ccb005c03a8b916ff29471d466008618c93e27a492；Git blob 与回执一致 |
| 原资格状态 | 12 个不同检查名、12 个 passed=true；RESULTS 与回执均为 accepted |
| 已报告二分构建 | 157 个接受叶、313 次尝试、156 个失败粗片；满足 313=2×157−1=157+156，且与回执及 cell_attempts 一致 |
| 操作预算 | 11 类 counts 与 limits 在两份记录中一致，全部不超过限制；474 个 field_jet 完成事件与计数一致，另有一次 boundary 的 started/completed |
| 保存点记录 | 11 个 Gaussian 点、13 个 HX 点，共 24 次参考查询；13 个保存重放条目与对应原 observed JSON 完全一致 |
| 实际耗时记录 | 科学 37.54259107200005 秒，小于 300 秒；归档前 wrapper 38.35285804 秒单列保留，没有冒充端到端控制面 CPU 成本 |
| 收集与释放 | 原回执记载 1 次科学执行、1 次 cloud/runtime/kernel 提交、COLLECTED、released；事件链以 complete_and_resources_reconciled 结束 |

所有原语/循环计数仍采用冻结协议的“已准入或已尝试工作”语义，不等同于全部 CPU 指令或 FLOP。复核没有重新测量资源，也没有实时查询 provider；collection/release 的结论限于已发布回执内部一致性。

## 精确误差界与一个展示差异

RESULTS 的 maximum_error 与回执的 uniform_maximum_error_exact 是同一个分数。本次用 Fraction 直接比较分子、分母，确认它严格小于 **1/5,000,000,000,000 = 2e−13**，也满足原协议的 1e−12 误差门。

这个分数正确转换为 binary64 后约为 **1.9646917928948469e−13**；回执的 uniform_maximum_error_approx 写为 **1.9646917928948466e−13**，低一个 binary64 ULP。该字段本来标为 approximation，不能用它代替向外取整上界；正式比较应始终使用保存的 exact Fraction。差异不改变精确阈值结论，也不支持修改任何原科学门槛。

初次复核额外要求“近似展示与 Fraction 转换逐位相同”，因此出现这一个展示一致性失败，原件保存在 [HX_PUBLISHED_RESULT_RECHECK_INITIAL.json](HX_PUBLISHED_RESULT_RECHECK_INITIAL.json)。最终记录把它保留为 observation，并将数学门限定为精确分数比较；没有隐藏差异或重跑科学计算。

## 不能从本复核推出的结论

本次没有打开 **6,858,811 字节 FIELD.json**、**3,400,510 字节原 ZIP**，也没有打开逐尝试 ATTEMPTS.ndjson。因此没有逐叶复算 Taylor/Horner/节点舍入界、确认每个失败粗片实际保留，或独立证明完整覆盖。157/313/156 的标量关系与保存点复放一致，只是摘要记录的交叉核对，不能代替这些原始产物。

原资格范围仍是冻结的精确 binary64 BASE、声明的算术环境、x∈[0,16] 与 x≥16 的固定常值延拓。它不意味着任意金融参数盒、参数梯度、Green/Laplace 求解、有限时间 spike current、HIA 原生全域执行、Agentd 接线或训练泛化已经通过。早期协议中的“0 次科学执行”是冻结时的历史状态，应以本增量补充其后续结果，而不改写旧源与旧证据。
