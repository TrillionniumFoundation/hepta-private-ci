# 2027-01-01 主干研究对 Weight-Space Programming 的约束

本次读取固定版本：hepta-private-ci `b63d56340a6d74e00c911b47ea61b2954d67c285`、hepta-runtime `9af04654e504c6b8a7887eff1b2e27c5378aa547`、HeptaTrader `a8711309425905e30945e14aac20390e74455d89`。以下是已读文档与实现契约的集成判断，所引并行研究的实验不是本线程新执行。

## 状态表示与首达

[相位干细胞研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b63d56340a6d74e00c911b47ea61b2954d67c285/research/hcsn/20270101_phase_type_stem/README_ZH.md)已明确：四相位 CTMC 的完整 posterior 与只保留两个聚合概率不同。已知生成律面板共12000不同episode，包含新增6000条确认；完整phase在这些任务中较二状态表示有效。其原生更新与Python forecast分别计账。更大的解析参数场没有普遍胜过小型模型，字节预测也未胜过bigram。不能据此宣布通用RSI、未知law预测或金融收益已解决。

这给WSP planner一个具体排序：先检查输入/状态/时钟是否丢失决策信息，再在固定父预算内搜索参数。若修改core/encoder改变特征，旧feature cache必须重放或重新验证，不能直接拿旧缓存评价新readout。

## 原生 owner 不能仅替换一个函数指针

[当前 HIA owner adapter 审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b63d56340a6d74e00c911b47ea61b2954d67c285/research/hcsn/20270101_phase_type_stem/HIA_OWNER_ADAPTER_REVIEW_ZH.md)区分了现有三缓冲区/六C参数接口与相位模块的两缓冲区/四C参数接口。后者返回打包状态，不等于现有返回长度约定。当前phase输入200B、输出72B；需要新的ABI wrapper与独立build身份接入。

已有安全owner crate应复用。正常step、validate_commit重算、冷journal replay可能分别调用kernel，不能只统计第一次。参数、posterior、时钟、forecast horizon与runtime/build身份必须共同保持；旧journal的backend身份不能静默换成新版本。

本线程的新SDK结果证明两个保存候选的borrowed artifact buffers完成真实native编辑与精确恢复，尚不证明这些live状态语义已连接。完整结果已推[Runtime提交a8b6aaf32963](https://github.com/TrillionniumFoundation/hepta-runtime/commit/a8b6aaf329637ecc91f47f9dc501d1eaa9b4f93a)。

## Pocket实际张量与模型质量

[Trader PFT边界审计](https://github.com/TrillionniumFoundation/HeptaTrader/blob/a8711309425905e30945e14aac20390e74455d89/docs/research/pft_boundary_readout_9712/AUDIT_ZH.md)报告了同一个322M模型的旧/数值路径逐字一致检查，以及真实6因子与合成梯度的optimizer-state恢复。这些验证有具体范围：合成梯度事务不是学习目标或端到端性能实验；其保存的226条未来样本也不是本线程新采集的独立市场样本。

本线程已有Pocket对照中，DIRECT和BP只略降Brier，命中9/32且ACT均0。新的whole-A分析在明确实数几何和舍入假设下排除32行中的31行翻转，尚未证明实际完整浮点后端的全域条件；不能把条件数学结论升级成实际域证明。原件和独审已推[Trader提交226d17d7f108](https://github.com/TrillionniumFoundation/HeptaTrader/commit/226d17d7f108108274a2046961da5a3420edf9e4)。

| 用户关注部分 | 已有证据 | 下一项具体判定 |
| --- | --- | --- |
| 状态表示 | 相位已知law示例支持完整posterior；Pocket encoder与scorer已定位 | 对真实历史检查状态别名与缓存身份；不能仅以张量名字解释功能 |
| First-Passage / Reset | 解析编译器已有；phase/time契约可审 | 首达事件与末时刻occupancy分别验证，恢复保留实际相位与时钟 |
| Call / Put双通道 | Pocket scorer/ACT存在，但尚无双通道语义绑定 | 固定两通道支付、障碍和费用，再对地址与行为建立对应 |
| Belief | HMM/phase固定域与原生面板已有 | 证明实际观察law、posterior及迁移后状态充分性 |
| Continuation Q | 可用单步解析和有限策略枚举作为局部依据 | 区分完整收益与递归continuation，绑定每步目标和horizon |
| NDU价值控制 | 已有完整收益L2误差转移和单步矩结构 | 补齐真实收益law、费用、耦合与统计误差，才能接受正向价值改进 |

## 直接编辑与训练的当前证据

SCAN原程序完整编辑新任务2563/2568；仅65-gold的旧Adam面板为0。但补齐14232行硬教师暴露后，固定主Adam达2317/2568，另一固定末快照2489/2568。必须保留这个修正：旧结果不证明BP无能。新比较仍不完全匹配full-logit/centroid/margin信息与计算预算，且含已暴露测试输入，不能宣称一般方法优越性。全部快照、一次完整科学执行与独审见[新实验报告](weightcode_scan_exposure_adam_v1/README_ZH.md)。

12月9日论文的原发布checkpoint与官方MNIST四原件已按哈希固定；实际当前源码与历史记录有版本差异且缺少panel/config脚本。后续将明确标记当前公开源码的数值适配，不冒称复现缺失的完整历史执行。12月30日论文当前公开仓库仍只有说明，无可复现原代码。

## 当前采用边界

本线程没有新交易、生产模型替换或正向质量采用。源码、证明、样本内质量、native事务、真实目标改善分别记录；上游并行工作的文档陈述与本线程取得的实际执行证据分开归属。需要验证的缺口继续推进，不因已打包或已推Git而关闭。
