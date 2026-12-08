# ordered-public initial wrapper 独立静审

结论：当前 c6d0c038 版本未见该有限初态接口的静态阻断。完整初稿已读并对真实 model/model_v3/sampled_model_v3/HeptaCore.initial_state 调用链检查，随后逐项核两个窄修 diff；0 Torch import、0 neural/RNG/provider/optimizer 执行。

- 完整公开媒体、mask、按位置 one-hot 的 tokens 和 length 进入新的线性/tanh残差。残差直接写入 context/shared，并据此重算 slots/core 初态；因此这是新增的 content 信息通路，仍然是有限维压缩，不是注意力 memory 或任意输入充分统计。
- 现有 token_limit16/width32 的公开向量宽11777，adapter参数376896、单初始化dense MAC376864；原actor完整feature宽12120不能误作这里的public宽。
- 新外层state schema与旧inner profile分开，旧裸episode被拒绝；原kernel/动作转移实现没有改动。零权重只给数学值一致，不能以此通用推出signed-zero字节一致或继承旧profile执行质量。
- base.encode已经执行一次slots/core.initial；wrapper另执行一次，两次均在accounting列出。validation、feature construction和重新计算也是实际费用，不因初值零就免费。
- issue-001已闭合：Linear显式CPU，避免default-device影响新增模块和RNG；fork_rng仅保护CPU的声明与构造设备一致。Jacobian是相对连续公开feature向量的0.25||W||F上界，不是离散token index导数。
- issue-002已闭合：初态adapter没有target/private-member输入；advance仍可继承合法external feedback，因此receipt另记inherited_external_feedback_used，不声称整个episode永无外部信息。当前拟资格的固定shared/image且无verify/feedback可单独限制。
- outer资格仍须绑定base确切source/祖先、设备/runtime、新adapter配置与全state；检查零初值在实际祖先上的关系、预定非零probe的信息通路、model/RNG和完整费用。没有训练、更高质量、语言能力或连续时钟结论。

被审源码未被审阅者修改。原c0fd62与中间8a77由作者完整保留，最终pin只代表修复后的静态接口。
