# 来源、引用与既有包的边界

## 1. 本包新增件

- COMPACT_PIDE_COMPARISON_ZH.md：周期紧致 latent／有限 modes 的完整非局部比较；immutable blob 3fcb1a6b95fcb4fcb08e5c5887903cfcab652321。
- POSITIVE_SCHEME_CONVERGENCE_ZH.md：指定正插值 h 族的存在、半松弛收敛、严格误差及 fixed-policy gap；blob 5129e8ba53bb3cc08db92f607ba0e134de1f22fd。
- IMPLEMENTATION_CONTRACT_ZH.md：可核前件、模型／边界限制、encoder 全初值范围与不连续 reset 反例；blob 4577b4cc0113a94ddafbcf320079879630665776。

上述三件均已 ordinary Git create_blob 后完整 fetch_blob，逐字相等；没有修改 refs。其余文件及最终包的完整字节身份见 SOURCE_FREEZE.json 和最终 handoff。封源、metadata hash 和文本读回不计作科学菜单。

## 2. 直接前件：已冻结局部 jump/cap 证明

JUMP_CAP_LOCAL_CONSISTENCY_ZH.md：
- blob 23a8fae4629145f4c194680d583ff65368e86086；
- 22582 B／435 行；
- SHA256 5253da695c6e879e84c89ae3d089428b986afa9edcd47e520d6b42bdbb896cf1；
- 完整六成员前包 68baba41b2ebd6879e629c8584f90062e7966b88，127209 B／SHA256 c69c238fc45023cfa8dbf436b1d26b7ef29b876b7b1fa35755ccb78a6897803f。

前稿已经证明：有限 h 截顶阈值、全局单调 envelope 的小步 jump/diffusion 极限、β=0／λ=0／tie、同情景费用、H_h 逆、STOP 符号以及 rare-cost 稳定盒。它明确没有证明一般非局部比较或边界收敛。本包接续那个缺口，未修改前稿。前包含完整先前原源 archive；本包不重复复制它。

本轮从 workspace 全字节核同前稿，并直接复读第250–435行；此前本代理已完整写出／全文核对前稿。不得把这种接续误写为“本轮重新阅读整个仓库”。

## 3. 更早原语与固定动态实验

| 固定来源 | exact blob | 已知身份／作用 |
|---|---|---|
| R376 MONOTONE_ENVELOPE_ZH.md | 83c605b9b55512f435c19e4aca1ff9b9b52027c1 | 21081 B／492fb76c3cb71976da757765d4739c5558b9b5ef158939439d87db5df9bca578；barF 的单调、cash、Lipschitz、cap／dual |
| R372 NONLOCAL_RESET_CONSISTENCY_ZH.md | 1737f42b47787eb18ef969b0df2dee1969a067b6 | 13134 B／af43b4815e03863de95680d332a9eaaa19fb2cf8c4677832269394f03bed2fe4；原有限 Poisson 极限 |
| R372 JUMP_HAMILTONIAN_CLOSED_FORM_ZH.md | 9f5949882c1e6b26ff7937a3c67208e6b0e23d9f | 6441 B／40624690cffa7fd432d52f34944feea35091e64f3ff8d305b9fe3b7077bb2e51；已有前缀解，不称新算法 |
| R377 DYNAMIC_JOINT_FEEDBACK_ZH.md | 7909a3161417ea9df9dcfd82085ddcb886d7ce0b | 20150 B／0cb765442453dd2e0787fa15a704096084af8ad9e2bb0eaa8c0c74de2a715776；固定 finite-state 递归DP |
| R377 OBJECTIVE_IDENTITY_ZH.md | 69611b47b37dd75d474cb3b054dd887607d43d0e | 5157 B／d6e990047ec1cbd4b837581c882c8d84b3116dc6ab486f1809029c15c451b236；递归风险不等于扁平 episode law |

这些完整原件已在直接前包的 READ_SOURCE_ARCHIVE.json 保存并被读取；本轮没有重新执行它们。R377 的17源正式路径在 ref fddd47805b0468ac3543df4124255d40fadf2242 的 research/ndu_portfolio_continuation_20261229/dynamic_joint_feedback_r377/。

固定 R377 定义 delta=1、horizon2、每次 continue 扣1预算、正成功概率不随 h 缩放。即使其一次实际资格已由 Root 收取，也不能自动获得本包的 h 族假设。本包不重新审计那批实际结果、不改其计数或状态；“新科学0”仅指本包。

## 4. 实际读取的 primary 文献

Crandall, Michael G.; Ishii, Hitoshi; Lions, Pierre-Louis. User’s guide to viscosity solutions of second order partial differential equations. Bulletin of the American Mathematical Society 27 (1992), 1–67.

作者原稿：https://arxiv.org/pdf/math/9207212
DOI：https://doi.org/10.1090/S0273-0979-1992-00266-5

本轮实际打开作者 arXiv 原文，读取 §3 的 Lemma 3.1、Theorem 3.2 及二函数矩阵形式，并读取 §6 的半松弛极限段。只借用椭圆 theorem of sums；完整远跳比较与离散半松弛接合由本包写明，不把该局部 PDE 文献或通用“单调稳定一致”框架直接当成本问题 PIDE 定理。

出版社 AMS URL 的直接打开先受 robots 限制；随后读取作者 arXiv 版本。没有以未读的二手介绍作证明前件。本文不附全文 PDF，也不大段转载原文。

## 5. 执行与状态

本包只有理论文稿、实现合同、来源索引及 narrow peer note。没有新的风险原语、isqrt、H inverse、native、模型、采样、训练、provider 或科学菜单执行。后续任何实际实现仍需单独冻结、Root 全文审阅及正常 owner／资源流程。既有 Git 普通分支和任何 provider 状态未由本包修改。
