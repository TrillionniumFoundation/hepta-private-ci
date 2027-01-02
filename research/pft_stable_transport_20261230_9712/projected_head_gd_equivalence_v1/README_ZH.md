# 固定特征解析头与投影 GD：公平对照

状态：PROOF_AND_ALGORITHM_CONTRACT_SOURCE_ONLY。没有选择模型、生成数据或运行任何优化/模型/原生/云任务。

- [PROJECTED_HEAD_GD_EQUIVALENCE_V1_ZH.md](PROJECTED_HEAD_GD_EQUIVALENCE_V1_ZH.md)：完整证明。
- [FAIR_COMPARISON_CONTRACT_V1_ZH.md](FAIR_COMPARISON_CONTRACT_V1_ZH.md)：三条解法、共同输入与全成本、停止/失败/量化门。
- [SOURCE_READING_IDENTITIES_V1.json](SOURCE_READING_IDENTITIES_V1.json)：既有 SVD/保护/单锚点来源及精确读取范围。
- [STATIC_REVIEW_SCOPE_V1_ZH.md](STATIC_REVIEW_SCOPE_V1_ZH.md)：独立符号意见与未覆盖边界。

固定 Π=I−HH†、Z=ΠK、R=T−W_0K，编辑变量 U_0=0。在 f(U)=1/2||UZ−R||² 下：
- 投影 GD 极限是最小范数最小二乘代表 RZ†；精确目标另须 R(I−Z†Z)=0。
- 单目标 z≠0 时，η=1/||z||² 的一步 GD 就是 r_o z^T/||z||²。
- 多目标的收敛由 σ_j² 的谱控制；一般一个标量步长不能一步得到解析解。
- 右预条件 (ZZ^T)† 可使一步相同，但其生产与应用就是必须计费的求解工作。
- H/K、投影、完整 R 的取得、目标选择、storage/native/恢复都纳入共同成本。代数等价不是实际 bitwise/耗时等价。

正文将 W_0（parent）与 Π（projector）分开，保持完整 m×d 符号维数，不从某个现有模型继承 rank。低秩 factor、CE、动量、正则与非线性 body 是不同合同。优化迭代索引不等于 token 时间或 FBSDE 时间。

本包是标准线性关系的自含推导与比较规范，不把闭式或一步写法当作新优化原理。没有任何新运行结果。公开内容不包含私有数据、账户或远端执行路径；Root 是唯一 ref writer。
