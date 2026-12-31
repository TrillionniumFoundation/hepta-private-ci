# Stage D：原生候选的真实完整模型验证

[完整结论与12行表](D_RESULTS_ZH.md)说明这次冻结实验：4 CURRENT × 3组输入 × 未编辑/直接法/PG512/零输出，672次完整前向，12次编辑和恢复。原生候选完整文件来自已完成的HIA桥，D内没有缩放、梯度或重新选k。

12组直接法与PG均劣于零输出。停止在该一维族继续搜索；该结果不支持语义能力增长。第三组仅对当前checkpoint lineage未见，全FSDD已经在较早项目研究暴露，不作为独立新盲测。

[原字节结果](RESULT.original.json)、[独立精确复核](INDEPENDENT_REVIEW.public.json)和[机器可读表](D_QUALITY_12_ROWS.csv)保留了负结果及所有恢复检查。原字节结果为332354字节，SHA256 `4a500b897e73a6332aaeda80274f70c9e18d64656bfc37b0da6ec1d72bcebab0`。

本目录公开科学源码、结果、输入摘要、暴露审计摘要和[协议路径投影](PROTOCOL.public_projection.json)。路径投影不是实际执行字节，不能代替已冻结协议。完整协议、原始任务回执、CURRENT、WAV、PCM、激活缓存与候选权重由授权私有环境及本轮私有证据包保管；这里没有复制输入数据或模型权重。实际回放必须使用对应摘要的私有输入与原协议。

科学dispatch仅一次，终态exit0。旧管理未知尝试已正式禁止未来重放，历史执行仍unknown。`review_stage_d.py`只是保存结果复核，未追加任何模型调用。模块源码身份见`module_evidence/IDENTITIES.json`，解释见[六模块映射](MODULE_MAP_ZH.md)。
