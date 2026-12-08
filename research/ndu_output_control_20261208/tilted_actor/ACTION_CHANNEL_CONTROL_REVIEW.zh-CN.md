# 动作通道容量：独立证明与参考复核

独立全文读取 `ACTION_CHANNEL_ENCODER_BOTTLENECK.zh-CN.md`（SHA `48eddbd7bc50bd532302349185e7ce9e136a2b04df9849025c127a83dbdad51a`）和 50 行 `action_channel_capacity_reference.py`（SHA `93c71d76dd1be782c8b21f00ae0a2a7a7dab5f2ca586c4777a33ecba2cbf3bf9`），没有发现数学阻断。

只在声明的条件下，`Y=F(B,A,R)` 且 `R` 给定 B 与 O 独立，由条件 data processing 与 chain rule 得 `I(O;Y|B)≤I(O;A|B,R)≤H log m`。自适应动作、相关动作与中间反馈没有增加动作序列的有限字母表。

给定 B 的 N 个均匀类别，在固定 R 后最多 `m^H` 个不同输出，因此任何 decoder 即使额外获得 R，成功率也至多 `min(1,m^H/N)`。对 R 积分保留此界。这个计数论证不依赖 Fano 松界，也不需要策略对未来随机数不可见。

参考中的三组固定 shared randomness 与 O 独立；各自排列为 1000 类双射，每个 125 动作序列解码成不同类别，其余类别不能被解码正确。三个 codebook 都恰有 125 个成功类别，混合仍为 1/8。它是上界可达的有限构造，不是所有模型穷举。

实际独立执行原 source 一次，输出到 `ACTION_CHANNEL_CAPACITY_CONTROL_RECHECK.json`。结果 5944 bytes，与原 `ACTION_CHANNEL_CAPACITY_REFERENCE_RESULTS.json` **逐字节相同**，共同 SHA `33e5029735d021a27a834eae4dbe48bb99c73b5d41c9bbd368a4353f5f3f69fc`。没有 random draw、Torch、native、optimizer 或 provider 调用，也未新增有限网格。

实际架构应用的限制写得正确：必须确认内容初态相同，原 raw public 虽能被 full-public actor 读取，却不能通过独立内容旁路直接进入冻结五动作内容核。浮点 mean reduction 不自动给逐 bit 排列碰撞；当前有限合成任务也不等于任意语言任务。verify、外部反馈、连续高精度 control、直接 memory 输入或将两个样本拼成部署输出，都会改变通道前提，不能套用原 `5^3` 结论。

因此这项审查支持新增有序 memory 的接口必要性分析，但没有证明某个新 encoder 已学习语义充分性，没有真实浮点碰撞实验或 native 性能结论。
