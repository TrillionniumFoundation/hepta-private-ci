# 后验保持控制器冻结来源布局

本目录保存一次 HeptaRuntime Colab CPU 执行的原结果与后继原件回读。科学 4383/4383；保存记录回读 V2 为 5383/5383；V1 遗漏等待因子索引的原失败及两版脚本均保留。这里没有重新执行旧实验，也没有原费用改善或设备成功声明。

[FROZEN_SOURCE_INPUT.zip](FROZEN_SOURCE_INPUT.zip) 是完整可复核来源，共22个成员：21份原科学来源及冻结清单。归档根保留 implementation、partial_observation、count_potential.py 和 posterior_qualification 的原相对层级。包装脚本 RUN_FROZEN_V1.py 内嵌同一原始归档，按其原冻结协议和资源限制运行。完整归档 SHA256 为 d012c4518dcb7c6494c2013e8fc7ab8d02fb9ce5e876313a609c70520f5152e6。

source_view 仅提供新增候选和协议的可读快照；它缺少同层所有旧依赖，不能作为独立运行目录。已有活动算子未被这些快照覆盖。PUBLIC_DELIVERY_MANIFEST.json 的 relative_path 是研究快照中的逻辑路径，实际 Git 路径见 [PUBLIC_PUBLISH_MAP.json](PUBLIC_PUBLISH_MAP.json)。

原结果 HCSN_POSTERIOR_HOLD_V1_RESULTS.zip 的 SHA256 为 c3857ba648d0071315dff5f1a63fdd2b3edb50ba8ec6d3041c64fa90c63118be；其18成员保存前后来源、操作、拒绝、参考、检查和实际资源。独立回读不导入候选，不重算密度或优化器。资源终态和完整原件回收已核对，自有源码目录已清理。
