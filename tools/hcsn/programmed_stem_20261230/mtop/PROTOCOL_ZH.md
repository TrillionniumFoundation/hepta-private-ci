# MTOP 英文三对象迁移协议

在操作本次数据前固定。只查阅论文摘要、来源、格式、领域名、公开索引与 HTTP 头，搜索结果含少量例句，未将其写入模型。[Li 等，EACL 2021](https://aclanthology.org/2021.eacl-main.257/) 的 [MTOP](https://fb.me/mtop_dataset) 官方链接解析至[原始压缩包](https://dl.fbaipublicfiles.com/mtop/mtop.zip)。只保存汇总与下载摘要，遵守原数据条款。不能排除该语料已在其他工作中使用。

取 en 的 test、eval 和 train 完整分区。按数据给出的领域，alarm 认作闹钟、reminder 认作日历提醒、weather 认作天气，其他均要求拒绝，事件搜索不直接映射到用户的日历。忽略原层级槽位和子动作，只检验三对象。分别报告正例和负例，计与此前 CLINC 和 MASSIVE 英文分词相同的行，不删除重样。

主要比较初始双语父版和[两次增益保护版](../veto_repair/EDITS.json)。在 CLINC 中发现该候选，不能在本批再次改选。各个分区要求至少有一条真实改变、总正确数严格提高、三个正对象分别不降，负类误收不升。零命中只代表没有作用。对照为原 48、最大保护、一次支持、[动作词场](../action_field/README_ZH.md)、相同词场下手写 Transformer 和静态读出。统计真实触发处，不能把全域几乎不写称为持续收益。无设备或在线升级。
