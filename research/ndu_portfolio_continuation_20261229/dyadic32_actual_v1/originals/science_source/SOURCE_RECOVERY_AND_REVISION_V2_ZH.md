# 新资格 V2 的来源与恢复范围

旧 qualification V1 的完整 freeze 仅保有身份 a11c9802b439f44521399ad3899ca3d988216431a0207d62bf46a500476e38d4；其完整包没有恢复，也从未执行。不能把新 V2 叫作旧包逐字恢复。

General 的三个独立语义文件 q_decode/q_semantics/q_anchors 已经以完整正文恢复，并保存新的 immutable blob 与 SHA。其旧 a11c 逐文件 pins 未恢复，不能据当前内容反推旧完整包命中。旧 q_calls 曾经恢复过，但第二次环境丢失后当前完整正文不在本包；新的 q_calls 是重新编写并待独审的接线。General 既有 scoped review 只覆盖其已读三件和当时 caller，不能作为新完整资格的独审。新 wrapper 的最终 freeze 独立确定当前可执行闭包。

核心绑定新的完整 dyadic core V3：29 payload + 4 controls，10 个 Python 运行/fixture 与 core V2 完全相同，26 件继承正文保持原字节。V2 的 gap/locations/完整 author-readback 三项未恢复，因此以 V3 新元数据如实记录；V1 原有 5 项缺口也保留。旧 freeze 和 candidate 留在 history，不用摘要拼出旧记录。此前 V2 initializer 的来源变化仍保留其独立审阅范围，本次没有重写科学实现。

本新资格包第一次作者写入尚未完成 freeze 时，工作区再次清空；元数据 freezer 在读取 core/SOURCE_FREEZE_V2.json 时失败，尚未产生四个 metadata 输出，更没有导入或运行候选。只剩 FREEZE_SOURCE_V2.py 和 FIXED_WORK_AND_INPUTS_V2.json 两件作者文件可读。该事件是环境及源码保全事件，不是科学调用失败。

后续作者文件先将完整文本存入 functions.store，再 create-only 写回 W；丢失的未封存 wrapper 重新作为新 V2 草稿编写，未冒称旧字节恢复。AUTHOR_SOURCE_LOSS_HISTORY_V2.json 记录可确认范围。恢复到的 exact core/语义源需在最终封存前与各自现有原 pin 对照。

原错误路径的 bare exists 风险已在新入口处理：存在性检查和诊断写入整个动作放在 Failure.attempt 内。保持 24 + 8 科学范围及全部固定拒绝、输入、手锚，不增加 directional_moments。

模块加载的事实亦明确区分：新 core initializer 会加载 joint backend 定义；候选 seal 前只保证没有调用八次原 validate，不伪称这些模块不存在。新资格自己的独立 checker 模块在 seal 后才加载。

最终完整包以不可变 Git 正文 packet 与逐件 metadata 交付。当前没有本地完整目录物化/after-hash 证据；所用 core V3 的 33 件完整正文和新作者文件先在内存缓存按 bytes/lines/SHA 核对。包含的 FREEZE_SOURCE_V2.py 是未执行的本地元数据辅助源，不被记成这次封存的执行回执。
