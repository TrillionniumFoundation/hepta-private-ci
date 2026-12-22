# 可观测特征增广与新 Cell：理论和未执行协议

本目录是源码匹配的完整推导及 P15 保存设计候选协议。没有运行新特征构造、行分组、SVD/QR、ridge、native 模型或 runtime 采用。

阅读顺序：

1. [投影、固定原始 anchor 的 Schur 解、保护和授权边界](FEATURE_AUGMENTATION_DERIVATION_20261221_ZH.md)。
2. [完全相同观察输入的混叠下界](OBSERVABLE_ALIASING_ADDENDUM_20261221_ZH.md)。
3. [固定范围、全部候选/成本和未闭合验证](PROTOCOL_FEATURE_AUGMENTATION_V1.md)。
4. [来源绑定](SOURCE_BINDINGS.json)与 FREEZE.json。

重复特征可能降低正则目标而不增加容量；fixed-g1 与历史 current-anchor/本轮尺度不同；同 schema g4 继续训练与新增 feature/schema 的授权域不同。保存设计改善、旧任务保护、自由前向任务收益及真实采用分别验证。

19 个输入是原字源码、旧结果和原数据快照。准备脚本只复制和核验，没有重算已有精确 collocation 的四个正下界，也没有重新资格整个生产树。

P15 取五个当前 normalized boundary 的全部 15 个二次项，令旧 8 列变成 23 列，属于新研究 profile。协议保留全部四 Cell、所有 active-set 解、bit-exact 混叠组和失败，不按结果改特征族。科学脚本和 launcher 尚未编写，执行前须另行冻结并独立静读。

本目录不修改 publisher、生产/测试树或旧科学包。可以发布实际成员，无需同时向 Git 保存重复归档。
