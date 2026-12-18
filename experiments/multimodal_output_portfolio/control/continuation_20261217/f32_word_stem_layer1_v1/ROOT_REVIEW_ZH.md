# ROOT：F32 words → 既有 MultimodalStem 第1层源码验收

发布父头 7b34b68349dbfc167581f166f1772cc92c842468；候选基线90461558908c08db66fb93974956cbeab662ed1d。
实际源码改动：新增264行 f32_word_stem.rs、172行必要测试，lib.rs 增加11行 module/exports；无删除。
ROOT全文审阅两个新源及48行合同；lib按唯一前像和两处插入精确重放；control 的57行独立审查e2468bbba92bda04f0135833d6bc59e46d0554fc全文已读。

## 算法与边界

- 先按原IEEE-754 word拒绝非有限和原值超±8，再按整数最近偶数舍入；E<102、102…125、126…130三段的移位与误差界分别核对。
- 正负halfway、subnormal与±8均有精确 dyadic 预期；测试中的3 raw单位乘−1/2在原stem向零后为−1，未另实现一套投影作oracle。
- 所有present原words校验成功后调用一次既有projection.project；原权重、generation、manifest、checked累加、输出域、missing极性不变。
- 新20维 profile 保原始words与Raw/Unit声明，绑定完整projector及槽位；同量化值的负零、不同声明来源不被新身份混同。
- 结果字段私有、仅借用getter、Arc保留；authority固定DENY_ALL。这个数值结果不认证producer，不构造runtime permission或费用receipt。
- 原槽数、宽度、缺失、空digest、全missing和原stem输出超界的拒绝在七个测试fixture中各有实际路径。
- ±8量化误差≤2^-25与逐行affine界成立；不从这些界推出未知head语义、全NDU最优或自然数据收益。

## 实际核对

在发布父头正常Git读取lib前像ecd691d622a7fd3f9dc5f76076382ffc20d7250b，两个新路径均正常404。
37项纯文本检查包括两处lib正反重放、整个三文件patch上下文/行数和后像，以及七个required测试名；全部成立。
正常hepta-runtime Mac纯字节核对job1a28b9333c3-774e-68cd实际succeeded/exit0、full/durable stdout3768 B、stderr0。
9件实际原文本共92467 B输入（含JSON封装；以原回执字段为准）经stdlib UTF-8/SHA256/Git-blob重算全部匹配；没有导入/AST/执行候选或模型。
该任务只核数据身份；Mac detached后端事实保留，不宣称Linux cgroup或物理内存约束。
完整raw start/status/read、stdout和数据核对另归档。

## 工程状态

本提交实际应用三个Rust源和合同；尚未编译、运行七测试、运行whole-crate gate或formatter。
旧153测试对应旧源码，不能计为本提交结果。已安排独立定源的whole hepta-neuron test→fix→fmt工程门，保留原预算、原workspace及CLI。
producer owner、真实四模态成本、动态时钟预算输入、新20维head/calibration和自然64-forward仍需后续验收。
