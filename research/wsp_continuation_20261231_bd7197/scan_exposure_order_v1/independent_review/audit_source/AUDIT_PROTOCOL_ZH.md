# SCAN exposure × batch order 保存产物独审

这是一次新的、只读的保存数据核验。它绑定原科学 job 1a2d17b4910-5600-d74 的真实成功终态，保留原 900 次训练更新、4 次模型构造及非零但未测全的构造 RNG 费用；不重新执行这些工作。

## 固定检查

先验证原 64 项 ARTIFACT_MANIFEST 的所有字节、原 owner/worker/result 链、14 项新源码冻结、355 项原输入/运行时文件的 SHA256、13 项继承保存输入。完整当前 execution 目录应恰为 64 项加 manifest 和 owner，共 66 个文件。对当前及继承的入包 NPZ 逐 member 做 CRC 与 SHA，不执行其中内容。

只用标准库 NPY 解析器，解析明确整数、F32 原字和固定 shape，不导入 NumPy、Torch、WeightCode、Hepta、ctypes，不启动子进程、不联网、不调用 RNG。30 组评分是 24 组新保存预测与6组继承预测；每行59槽，但只评分冻结 mask 的48个 OUT 槽，包含 END 填充。逐整数重算 EM、正确 token、paired fixed/broken，核 53520 行与2568960有效 token。然后用 Fraction 独立计算四格主效应和交互项，不导入生产 contrast 函数。

以冻结原 parent 的70项参数原字为流式 canonical hash 基础，读取12个新保存257坐标及1个继承坐标，严格按三段 F32 字节替换流计算 canonical commitment 和实际变化字数。不会生成模型、完整候选张量或新 candidate 文件。这项证据认证保存坐标与已记录完整参数哈希；历史 live 张量全支持仍依赖冻结源码的全矩阵检查，不冒称重新观察训练进程。

核三份300×65保存批表的每个索引，保持原两排列，验证 label-blind fold 与 whole-batch reversal，以及 step300 的 exposure multiset。前缀不等价，不声称全面信息/算力匹配。六份保存梯度仅核有限 F32 原字、257 shape 和当时批索引，不重算梯度或 L2。

训练 seal 核证来自原 source 顺序、2700条已保存训练事件、后续单一 gold-return 对 seal SHA 的引用和文件时间一致性；它不是 OS 全内存读取追踪。原 construction 子组指标不在这次30组主评分独算范围。

## 一次性预算与失败

新 namespace 是源目录同级 .saved-audit-v1；只写此目录，原件均只读。Python entry、所有核验、归档和 fsync 共享55秒成功期限；外部 H deadline60秒，CPUQuota100%、CPU软硬50/51秒、AS及MemoryMax各512MiB。一个 Python 进程，零子进程。所有输入哈希流式读，原355项共532712258 B不全部复制；完整本轮结果、原新源码及配置、13继承文件、原parent NPZ和金标/预测进入新的私有完整结果ZIP。原 runtime 清单全部核SHA，保留manifest但不重复532MB运行时镜像。ZIP原始总量限96MiB，压缩体64MiB，完成后逐成员再次CRC/SHA读回。

脚本先经stdlib AST静审、不可变Git source freeze保存，再唯一实际派发。失败保存真实原因与已完成计数，不自动重试，不修改原科学状态。真实外部exit与durable publication仍是最终物理门。

## 发布

私有ZIP保留真实原对象、原工具回执的JSON重新序列化对象，后者不是网络原始字节；capability/launch nonce不进入公开Git。公开review采用安全字段投影并保留私有原SHA。此独审不能把已暴露测试当未来泛化，不能从E的多重变化推唯一因果，也不能推出梯度全局失败、金融NDU增益或checkpoint采用。
