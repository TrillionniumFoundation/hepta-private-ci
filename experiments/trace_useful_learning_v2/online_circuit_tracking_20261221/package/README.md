# 在线变化 Circuit 跟踪合同：独立理论包

本包完整推导共同收缩度量下、带消息延迟和更新覆盖窗口的时变算子跟踪界。它只是一项条件性数学交付；没有模拟、数值资格、模型调用、训练或运行时功能验证。

正文：[ONLINE_ASYNC_CIRCUIT_TRACKING_CONTRACT_20261221_ZH.md](ONLINE_ASYNC_CIRCUIT_TRACKING_CONTRACT_20261221_ZH.md)。

在正文列出的共同乘积域、有效更新、统一收缩率及固定点漂移条件下，
\[
E(t)\le R+\alpha^{1+\lfloor(t-B)/(B+D)\rfloor}H,\quad t\ge B,
\]
其中 \(R=[\eta+(\alpha D+B)\nu]/(1-\alpha)\)。
正文给出每块最后更新的推导、初始过渡阶段的预先上界、\(\alpha=0\) 边界、严格 \(\epsilon>R\) 的有限时间条件、算子漂移界与精确达到半径的移动仿射例。

以下范围保持明确：

- 所有版本使用同一完整乘积域、坐标、schema、度量与收缩率；旧版本误差和旧消息年龄分别记账。
- 算子漂移给出实际固定点漂移的可用上界；缩小预算时还要覆盖负时间初始参考。
- \(\limsup E\le R\) 不保证有限步进入闭半径 \(R\)。
- 条件用于相应 SCC 的联合映射；普通前馈 DAG 可用有限传播分析，无须全部套用严格收缩。
- reset 的小阈值编辑反例说明，小参数变化不能替代一致算子漂移界。
- 本文不为现有 HCSN/Hepta 取得新的全域常数，不提供任务质量、授权、墙钟性能或 foundation model 成立的资格。

`reference/FIXED_OPERATOR_ASYNC_CONTRACT_20261221_ZH.md` 是已读固定算子前篇的原字副本。新稿和本包均未改变该前篇，也未改变第四批科学发布材料。输入身份见 [SOURCE_MAP.json](SOURCE_MAP.json)，交付范围见 [REVIEW_SCOPE.json](REVIEW_SCOPE.json)。[PACKAGE_MANIFEST.json](PACKAGE_MANIFEST.json) 为全部其他原字成员记录 size、SHA-256、Git blob 与 mode；其本身不自列。

文件写入、身份计算和封存只处理文档字节，不执行正文中的数学实例或任何科学入口。
