# 真实 g2→g3 readout：固定锚拟合、发布、采用与冷恢复

本次交付将固定原始 g1 的累计 ridge 拟合接到实际服务 g2 的 native readout owner，并实现 g3 的真实工件发布、采用和原文件冷恢复。正常库测试 429 项通过，Agentd 集成测试 79 项通过，另有 4 个默认跳过的 helper；17 个新增 active 覆盖 C3/C4/C5。对应的 41 个源码/测试路径直接安装在仓库代码中。

## 交付入口

- [详细实现、测试与成本报告](package/README.md)
- [Root 最终独立源码与证据复核](root/RUNTIME_DESCENDANT_ROOT_REVIEW_V2_20261221_ZH.md)
- [最终源身份及41条变化](package/final-source/FREEZE.json)
- [完整实际源码核验](root/ROOT_INSTALLATION_CHECK.json)
- [438个归档成员核验](root/ROOT_ARCHIVE_CHECK.json)
- [原始源码与证据归档](HEPTA_READOUT_DESCENDANT_C345_20261221.tar.gz)
- [本次完整交付清单](ROOT_DELIVERY_MANIFEST.json)

最终 codex tree 为 `57dd37d2332a8b84b07bc8e54da2ff95d7887ecc`。Root 核对实际 13,630 条源路径和五组 Git 树，独立复现 24 个格式转换，并对照完整日志与 JUnit；Clippy 另有三个 unused import 删除。原失败及未保存成功 stdout/PID/临时数据库的边界均保留，未为机械处理重跑功能测试。

当前实现覆盖有限 g2→g3 的同 Cell native readout。已验证的是 capture 与采用之间可追加推理历史；同 owner 拟合期间并行推理、g4/任意代、生产选择服务、真实效用与链上奖励闭环、多主机并发和新 foundation model 仍有各自的实现与实验门槛。正确性通过没有被写成通用训练加速或策略收益通过。
