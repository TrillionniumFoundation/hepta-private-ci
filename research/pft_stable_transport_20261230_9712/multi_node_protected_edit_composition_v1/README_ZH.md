# 多节点受保护编辑的组合：证明与合并合同

本包回答：若若干节点从共同父模型提出局部权重修改，何时可以构造一个同时保持完整保护、命中联合目标、并通过共同风险效用门的候选？

状态：**PROOF_AND_ALGORITHM_CONTRACT_SOURCE_ONLY**。没有运行新模型、Jacobian、矩阵求解、原生执行、策略 forward、DP、PMF、tail 或云作业；没有更新 ref 或执行生产 owner 提交。

## 主要文件

- [MULTI_NODE_PROTECTED_EDIT_COMPOSITION_V1R1_ZH.md](MULTI_NODE_PROTECTED_EDIT_COMPOSITION_V1R1_ZH.md)：最终正文，含完整证明与手推反例。
- [MERGE_ALGORITHM_CONTRACT_V1R1_ZH.md](MERGE_ALGORITHM_CONTRACT_V1R1_ZH.md)：共同上下文、输入、给定系数验收、存储/原生/效用/owner 分层与有界伪码。
- [SOURCE_READING_IDENTITIES_V1.json](SOURCE_READING_IDENTITIES_V1.json)：11 个既有公开文件的固定来源与全文读取身份，另列前一原创 nonlinear 包的两个引用。
- [PRIMARY_SOURCE_READING_V1.json](PRIMARY_SOURCE_READING_V1.json)：CVaR 主来源的正式 DOI 元数据与实际已读作者版本，严格区分。
- [STATIC_REVIEW_SCOPE_V1_ZH.md](STATIC_REVIEW_SCOPE_V1_ZH.md)：作者检查、两条独立符号意见、Root 的 V1 反馈，以及尚未建立的实际条件。
- [RESIDUAL_THRESHOLD_V1_TO_V1R1.json](RESIDUAL_THRESHOLD_V1_TO_V1R1.json)：完整 2+3 literal 澄清；V1 主文与合同原字节保留。

## 关键结论

1. **共同完整线性保护可以精确组合。** 若每个增量都在同一个完整保护算子的零空间中，任意许可线性组合仍保护。若只通过不同局部子集，则没有该结论。给定提案与系数的 iff 使用完整 AVα、跨目标响应、结构与预算；目标线性阈值必须先扣除父 margin。
2. **非线性局部保护留下交叉余项。** 全混合区域上的导数 Lipschitz 界给出 LΣ_{i<j}||u_i||||u_j||；α∈[0,1] 的局部端点缩放另有 1/2·α(1−α) 弦误差。单点 Hessian、各自留域或不交参数坐标都不足。
3. **共同风险必须用共同分布。** 明确定义的 CVaR 反例中，两片局部增益分别为 7/40 与 1/80，而 pooled 改变量是 −7/400。可合并的是同一 η 下真正联合候选的完整条件分布贡献；父 η 最优时，固定 η 下界连接到重新优化后的 J。
4. **多步合并用候选占用。** 固定 DAG 的性能差分可验收全 alias 的联合优势，不能无条件累加局部旧父占用的 B。
5. **数学与提交是不同阶段。** 最终参数/路由只物化一个候选，在同一 generation 持有下完整验收；权威 owner 的整 bundle 比较提交与最终 durable 接受仍须真实实现。

已有 transport/envelope/Schur/GELU/field 稿已经包含若干不可相加警告。本稿新增的是精确条件、一般混合界、共同风险恒等式与可执行接口义务，不把旧警告包装为新发现。

## 范围限制

无实际 rank、曲率常数、联合 head 容量、真实 gain、跨主机 CAS 或生产部署结论。非线性证明要求其完整可微域；字节保持与原生算术仍有独立门。现有特定 fixed-δ NDU 不会因本稿的 CVaR 例子改变定义。未知或失败的既有作业状态保持原样。

文献正式元数据为 Rockafellar–Uryasev，Journal of Banking & Finance 26(7), 2002, 1443–1471，DOI 10.1016/S0378-4266(02)00271-6。实际阅读的是 2001-11-28 作者稿的列明章节及 PDF 图像，不声称取得刊本全文，不自动进入禁止 preprint 的投稿参考文献。第三方全文未收入包。

所有新文本仅含公开来源与原创理论，无私有研究输入、账户或远端执行路径。Root 是唯一 ref writer。最终保全状态见 LIBRARY_UPLOAD_STATUS_V1.json；Git 原件可以完整重建，不以本地临时目录持久性为前提。
