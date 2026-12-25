# 独立静态审阅：统一仿射支持修正

审阅者：/root/hia_runtime_audit。范围：完整只读 source/word_transform.hia 1397 B，SHA384dcbe3f3e7aa71ee46815ba268be9f1bbfae12852cc6d17f502ea759a56abc；以及 review_v1/MATHEMATICS_AND_NUMERIC_SCOPE.zh.md 13905 B，SHA7ed22e00193a8d9cf6bf8ace90d69183125eb209df04b4c38c36b68069a1dd06。无模块执行、SMT、native 或模型运行。

静态结论：
- 33 个操作，23 次 double 后减 4m、2m、m，再加 M 的公式正确。
- 整个 u32 域内中间量 <2^55；invalid sentinel 2^46 与有效 n≤2^46−6M 分离。
- 源码结构与原 v8 模板相符；实际 native 支持仍需要后续正式资格，不预称成功。
- Brier 逐标签锐界正确：固定 q_y=t 时其余 6 类等分，极大点 t*=(8−7ε)/(7(2−7ε))∈(0,1)，上下界均可达。
- 理想全域 argmax 与实际 F64 dot 的边界分开正确。
- 声明的正常正数 RNE 路径下，F64 下界 2^-32 保守成立。
- 全域分类、NLL 与非生产采纳边界未发现其他问题。

唯一修正：
第 2 节原文说“这不意味着用浮点加法累加一列会恰好得到字级 1”，在此具体 dyadic 构造中过于保守。S 每项为非负 n/2^46，任意部分和的分子≤2^46<2^53，所以每个中间和均精确可表示；标准 binary64 加法按任意次序累加列都精确得到 1。主文现已更正为这一正结论，仍不外推到矩阵乘法或最终 q 的字级和。

保留原文、原协议和原清单于 review_v1/。只修改主文该段和协议中相关范围说明，HIA/Core/workload 未改。此次独立审阅不构成 Core admission、机器码资格、质量或部署背书。
