# B2 V3 身份消费接线：独立窄静态审阅

## 结论

**GO_STATIC_WITH_LIMITS**。已全文读取 7,802 B 增量，核对六个当前生产文件及六份 V2 原文件，逐 hunk 将增量应用到原文本后与当前文本精确比较，六份全部相等。未发现本次 required capacity_config 传播或完整容量资格复用的新增确定性阻断。

审阅只涉及静态字节、调用位置与元数据。未导入候选，未执行 8 项名册、旧资格、编译、Reader、HIA、模型或正式 T/V/E；未修改候选或 Git refs。本文不是新正式 study 的执行授权，也不能把尚未执行的有限元数据资格写成通过。

V3 来源清单为 23,290 B，SHA256 c9f9a9203ca03f52167c224987823992b84d4d281ab29a4bc1ff22332433a5c6；增量 SHA256 15907c777f3bccd1925331331347d468084cd9b68c8077665001f6aba1cd5ffd。V2 83 项清单与 V3 88 项清单比较：原集合无丢失，六个运行文件变更，77 个原成员声明的大小/SHA 相同；另外五个文件是增量、合同、计划、原清单和说明。此处 77 是清单比较，不伪称本轮重新读取全部 77 份原字节。

## 两个原阻断保持分列

第一项是 profile_artifacts.create 仍只接受 V9 的 460ca447… 源清单。V3 将唯一精确值改为真实 B2 清单 636b7b3f36ac77abe2d48b1f4a29308dc2fdca12fc874599d8e87b68301089f1，同时改准确的错误说明。没有增加 old-or-new 许可、任意 SHA 或未核资格 fallback。

第二项是 raw_projection.qualified_a2 把当前 B2 容量回执误按父资格 30 phase/133 Reader 格式读取。它是独立的静态阻断，旧失败 study 尚未抵达该处。不能因第一项 profile 已修，就说整个消费链已经通过。

V3 删除的是 raw_projection 内错误的旧回执解读；原父 30/133 规则仍原样位于 storage_contract.qualified_a2 的 parent 分支。当前新资格仍要求自己的 schema、实际 source/binary、6 次子过程、2 成功/4 拒绝、17 Reader、native0、unknown0、实际 source delta，以及原 root 外部门。两代资格没有重命名或混算。

## required capacity_config 的具体传播

raw_projection.qualified_a2 与 original_invocation 均要求无默认值的 keyword-only capacity_config。校验前先要求：qualification 完整 FilePin 等于 config.a2_qualification；调用记录里的 executable SHA 等于 config.a2_binary.sha256；调用记录里的 frozen source SHA 等于 config.a2_source_manifest.sha256。然后调用原 storage_contract.qualified_a2(config)，逐次复读完整资格和父/外门原件，不缓存一个“已通过”布尔值。

在完整 source 目录作只读内容搜索，四个直接 original_invocation 调用点全部已传参：

- UnitSession.a2 使用 self.config。
- generation_optimizer._parent_from_costed_original 使用 session.config。
- native_inputs.training_batch 继续传播其强制传入的 capacity_config。
- feature_native.parent_from_original 继续传播其强制传入的 capacity_config。

两个外包装调用也都闭合：_actual_training 传 session.config 给 training_batch；_box_step 传 session.config 给 parent_from_original。没有发现被改签名后仍缺少该 keyword 的当前生产调用点。原始 20/2 资格源码保持历史原字节，不作为新 source 的已执行兼容证明。

本轮全文读 raw_projection.py、storage_contract.py、feature_native.py、generation_optimizer.py、session_runtime.py、profile_artifacts.py，并读取 native_inputs 的实际变更及所属完整批次准入块；另外通过完整旧/新文件文本的精确增量比较，确认 native_inputs 余下数值路径没有本次未列出的改动。source/storage_contract.py 当前完整读取的 SHA 113bfb97…与原版相同；capacity_admission.py 和 science_gate.py 以实际 file_info 再核分别 705c99df…、a5d13b19…，均与原清单相同。没有扩大这三门的算法或准入范围。

## 人工容量 profile 必须继续失败于正式投影

raw_projection.original_invocation 在完整容量准入后仍要求 profile.source_kind 为 har_science，且 SHARED_PROFILE.bytes 与实际 profile 原字节一致。之后仍核 RUNTIME_AND_SOURCE 的源/库/profile、完整 head、同目录 BEGIN/RESULT/返回、双截止、真实 score/committed checkpoint、scope/plan、实际 owner payload、journal/CURRENT。

现成容量资格原件的 source_kind 是 artificial_qualification。它们可以用于两项实际容量上下文正向检查和 partial 原件的 16/1 完整计数；完整 HAR original_invocation 必须在“actual scientific shared profile”门拒绝。不得改原件的标签、重写其 profile，或把失败后没有运行到的 HAR 数值消费称为已测通过。

LIMITED_METADATA_PLAN_V3 的八项与这一边界一致：三项 profile 元数据构造/拒绝；两项容量原件身份与 partial 正向、完整正式投影保持拒绝；三项 q/binary/source 单点错配拒绝。其名册并不包含完整 HAR 正向原件投影，也不需要重新调用 Reader/native。正式成功链仍须以后真正的正式调用及其原始结果，不能从人工资料变造。

## 数值、成本与权限边界

六份精确增量不改固定 Q/K、25 参数、任何 HIA/优化器算式、名册、种子、候选数、112 终端后才 E、56 单元、1,200 秒、512 MiB、2 GiB 或原租期。profile 的六编码、T1 normalizer、FeatureBatch adapter 的实际 features.rs SHA、数据源与设计 pin 均保持原合同；没有以新 manifest SHA 代替 adapter 源 SHA。

新增容量资格复核的 CPU、读取与验证发生在原 session.a2/host phase 中，依旧消耗原 gross deadline。它可能增加实际费用；源码正确性不等于在 1,200 秒内必能完成全部方法。UnitSession.a2 只有完整投影成功才把该 phase Reader 计数设为精确；任何异常仍进入原 finish/partial 路径，不因源审失败而清零原已发生的调用，也不刷新期限。原失败 setup 和历史 UNKNOWN 没有被改成 COMPLETE/0。

原 storage_contract 的 OLD_SOURCE/OLD_BINARY/OLD_QUALIFICATION 是父 lineage，必须保留旧值。qualified_a2 的复用仅为原件准入，不授予正式 study、数据读取、执行 A2 或默认生产 owner 的权限。新 study 仍应有新输出与 transport 目录、包含旧失败费用的历史、未续期的资源合同及根代理新的具体 GO。

## 后续有限门

本次静态结论可以供 root 审核分开的 ROG profile3 与 Pocket capacity/partial5 两阶段 runner。它们还需自身冻结源、精确输入、逐个预期拒绝门、原件不改、host 终态、累计资源和输出留存的审查。当前本文不声称两阶段已运行，不扩增既定八项，也不以静态结论关闭原失败的实际科学缺口。
