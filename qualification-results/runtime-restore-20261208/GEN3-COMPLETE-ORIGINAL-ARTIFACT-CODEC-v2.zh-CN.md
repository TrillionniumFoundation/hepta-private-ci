# Gen3 完整原始结果封装与描述性冷解码

状态：PRETEST。尚未创建实际 gen3 Artifact，未运行这项 decoder 的真实原件门。

新增独立 `hepta.continued-readout.complete-native-training-artifact.v2` 容器：完整 training return、22 个固定原文件及每项实际首次来源 grant 原字节。保留完整 gen2 Artifact、完整 parent readout、原 full V2 manifest chain、gen3 所有数值参数/metadata、新 Dataset / rows /完整反馈字节、运行映像回执、两模型权限全部声明/实际返回/dispatch witness、完整旧/新 source-session 归档。总量不超过 64MiB，每个文件及帧另有界限；有序唯一名字、完整覆盖、末尾额外字节均检查。

类型只表示可完整复原的描述性历史，不带 CURRENT、Replay、ModelUse、ModelUpdate、Selector 或采用权限。解码重建整个父参数/新参数并核对数值 ancestry union；复用原 gen2 codec 与严格 manifest wire，不能以重新填写一个 digest 省略祖先。检查原失败字段、实际四步等计数与新模型 metadata 一致性、原 source grants 的明确成功与原始文件、两原 lease 的不同角色/binding/返回、真实 witness 的原字节域、epoch/时间/owner/lease/revision/store。witness 始终是历史观察，不能转成 opaque token。

新的 immutable manifest chain codec 复用已存在的每个 readout manifest 原 wire，逐个保留原 UTF8、原文件 SHA 和完整语义 digest。没有给 `ValidatedArtifactManifestV2` 添加通用 Deserialize/Serialize，也没有通过序列化构造当前权威。单 manifest 原 wire 与旧模型 profile 不变。

从实际训练捕获对象构造 typed publication material、实际 source/current-owner 重验、gen3 发布及冷回读仍是接下来的独立阶段。只有这条实际全链产出的原件才能支持后续正例；本次未为缺失的 gen3 结果制造人工 native Dataset 或声明测试通过。
