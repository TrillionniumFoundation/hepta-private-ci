# NDU 原文来源、版本与本次语义审阅范围

## 1. 三篇公开记录是 SSRN 预印本元数据

| 题名 | DOI | 正式记录 |
|---|---|---|
| Neural Foundations | 10.2139/ssrn.5072524 | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5072524 |
| Universal Preference Approximation | 10.2139/ssrn.5125219 | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5125219 |
| Existence and Uniqueness of Neural Differential Utility | 10.2139/ssrn.5267854 | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5267854 |

本轮此前已检索正式记录；没有成功取得这些记录对应的公开全文下载。这里不称它们已在正式期刊/会议发表，也不以 abstract 补造 driver 或证明。仓库 PAPER_TRACEABILITY.json 的三项由官方 abstract snapshots 支撑，fullTextUrl 未提供全文；evidence binding 固定的是 de36bedfbb2ae463e690f5737b22cb280527b142 的 MANIFEST.v2.json。这不是三篇完整论文的字节证据。

随后按 Root 授权，只读检索组织内 hepta-papers、hepta-paper 与现有相关源码，找到了下列固定内部全文。它们可以支持对当前内部稿的定义/证明审阅，不能自动声称与 SSRN 初版全文逐字一致。

## 2. NF 当前内部全文

- Repository：TrillionniumFoundation/hepta-papers。
- Commit：3ddf2f71bd0feb1100519ac10fa270805ed5ffb0。
- Path：papers/Neural_foundations__ECTA_/source/ECTA.tex。
- Blob：93e6a870384a0bad9b57ea091810ed4142ea1675。
- 189729 B；SHA256 6072ca24cd854e6131bfbf2df45fc1c1907cd2ae0411f5b53fa932b6143d1234；1221行。
- 标题仍为 Neural Foundations。目录名称中的 ECTA 是内部路由/稿件标识，不是发表证明。
- 链接：https://github.com/TrillionniumFoundation/hepta-papers/blob/3ddf2f71bd0feb1100519ac10fa270805ed5ffb0/papers/Neural_foundations__ECTA_/source/ECTA.tex

语义范围：原 NDU 的 forward/utility 定义与初末条件；离散连续极限的显式假设；固定控制存在唯一性草图；最优控制草图；动态一致性证明；fully-coupled 附录。恢复记录对应394–414、503–641、666–682、772–796、819–831、1137–1177。完整 proof 片段已读，不将全文传输等同为整篇全部定理审核。

独立 companion 的详细证明在 NF 中是外引。可见附录只给草图；本报告的表示/凸性/前缀问题评价的是这个固定版本中的具体步骤，不推测未取得 companion 如何处理。

## 3. UPA 当前内部全文

- Repository：TrillionniumFoundation/hepta-papers。
- Commit：647bd8d8ae1b0e4c81b46b47c919ce00dc27e19a。
- Path：papers/Universal_Preference_Approximation/source/main.tex。
- Blob：d8ee80c6ddb25d64d4d7edeb3ed6f13d159665b8。
- 54041 B；SHA256 9cedfbd461d325b8252cb8cf6f12d2c6142d232c4067032b75131fbc045fd747；571行。
- 实际标题：A Structural Universal Approximation Theorem for Neural Differential Utility。
- 链接：https://github.com/TrillionniumFoundation/hepta-papers/blob/647bd8d8ae1b0e4c81b46b47c919ce00dc27e19a/papers/Universal_Preference_Approximation/source/main.tex

这与 SSRN 元数据题名 Universal Preference Approximation 不同。当前稿明确是条件化的结构逼近结论，区分适定性、表示、识别和训练；不能将修订版更精细的条件倒填成已取得的 SSRN 初版原文。

语义范围：38–79的定位与范围；104–458的状态/噪声、fixed driver、条件非扩张、正则性、紧集、consistency/approximation contract 与证明；467–505的相关补充。完整相关证明已读。其显式正交鞅项、充分状态和 compact-domain 条件被保留；没有从 UAT 推出 Adam 收敛或真实 encoder 充分性。

## 4. OR 内部稿：另一种明确模型

- Repository：TrillionniumFoundation/NDU。
- Commit：b01d868a33c232981bac6a239258ae0561780a30。
- Path：main.tex。
- Blob：98301c23dd448e8d80d0db60d12581e4c8a5c52d。
- 311254 B；SHA256 ec85e996a19feed0768fdab2e963c065950f3aa57da12b168d8f2730e7f603d2；2964行。
- 实际标题：NDU: A Generalization of Fixed-Preference Reinforcement Learning。
- 链接：https://github.com/TrillionniumFoundation/NDU/blob/b01d868a33c232981bac6a239258ae0561780a30/main.tex

它不是上述三篇 SSRN 全文的无标识替代。该稿在主模型明确采用 additive discounted objective、联合 overt/preference control、affine-in-Y 且固定控制下不依赖Z的 driver；regularized feedback 才通过 selector 引入Z依赖。

语义范围：249–378的 joint state/objective/噪声；611–777的 projected input、output-Z backward map、selector/constant diffusion/固定ε及 contraction 前提；2698–2725的完整残差屏障证明；2822–2912的局部和全局 Picard 证明。PROOF_REVIEW 给出的 self-map 反例专门沿634及2822–2912的 input/output 定义，不评价未读的其余全文命题。

## 5. 尚未取得的独立 EU 全文

在本轮授权的有限目录、索引和相关源码检索中，没有定位可固定为 Existence and Uniqueness of Neural Differential Utility 全文的独立源码。这个结论只是搜索范围内未取得，不是宣称论文不存在或无法从其它合法渠道取得。

因此相关 theorem 的外引证据仍是 open；我们没有把 NF 的草图、UPA 的另一模型或 OR 的受限证明替代成那篇预印本的全文。

## 6. 仓库工程源的证据地位

固定 main cc50d7e0cabefe53f9da8f02d29b139f72107122 的 NDU_FBSDE_SPEC.md、recursive.rs 与 group CLI，以及研究固定39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232的 finite generation DP/owner，证明的是各自公开接口和语义。它们不自行证明论文假设在全模态工程环境满足。

既有 GENERAL_BSDE_LINEARIZATION、DYNAMIC_INFORMATION_STATE、ENCODER_STATE_BOUNDS、RECURSIVE_SHARED_POLICY 和 RECURSIVE_CONTROL 均以固定 blob复用，避免重造框架。本包是这些结论与实际原文/生成路径的对接，没有修改旧文件。

SOURCE_BINDINGS 保存25个来源的完整字节 pins、固定版本/路径、语义范围及只读核验方式。先前会话运行时重置后，来源已从相同 immutable blobs恢复；未封存的旧草稿不再以旧 SHA 冒充当前文件。当前交付每件均 create_blob 后全文读回。

## 7. 本轮不声称的事项

本包没有做一般神经全局最优、全部原文 theorem 验证、真实 encoder Markov 认证、完整物理费用校准、随机票均匀性或库函数正确舍入证明。真实30路径的严格失败保持原判据；Root 提供并发布的实际结果以 source binding 记录，未冒称本代理独立重新全文读取实际大原件。
