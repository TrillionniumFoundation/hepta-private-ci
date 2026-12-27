# pocket4 当前训练与权重复查（2026-12-17 22:42 EST）

这次只读观察已实际完成，job `1a2873e46b9-774e-428d` authoritative succeeded/exit 0，stdout 30,759B完整、stderr为空。

当前训练状态为 WAITING_FOR_NEW_MATURE_LABELS，114 completed、2 failed、0 running、0 admitted，新成熟标签0；当前资源诊断的阻塞列表为空。136,821个旧anchor超过24小时新鲜度规则。训练服务存活，但所读主进程没有训练子进程或Torch/HIP映射，瞬时GPU busy为0。

最新adapter完整SHA仍为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`，9,988B、6个F32张量/2,379系数；parent仍为 `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73`。两者这次完整读取并重算SHA，读取前后stat未变。最新候选仍标记 REQUIRES_INDEPENDENT_FUTURE_EVALUATION。

643,835,514B基础模型本次只复查header和元数据，与此前一致；完整SHA沿用19:11的完整读取，不冒充本次重新哈希。非原子多文件快照不能排除没有被观测到的并发变化。

source readiness仍 HOLD_NEW_FUSION_WINDOW，0/24可用，最后authoritative quote仍为2026-11-03 23:59:12.990 EST。tools/supervisor socket缺失；execution服务退出状态6、restart计数38,951；gateway进程active仍不能证明数据入口ready。本次未重读journal或重跑catch-up，既有缺失关联完成证据的结论继续按先前采集时间引用。

这次0模型forward、0训练、0broker请求、0生产写入，automatic_trading=false。模型未获得新的独立未来效果证据，不能把旧checkpoint、服务存活或114个历史job解释成持续能力升级。完整私有回执与只读脚本保存在本轮证据包；公开摘要见同目录JSON。
