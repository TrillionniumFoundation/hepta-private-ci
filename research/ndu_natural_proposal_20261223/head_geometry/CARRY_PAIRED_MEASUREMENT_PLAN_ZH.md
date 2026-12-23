# 固定训练输入的旧MLP与持续Hepta成对测量：最小设计

本文件只是下一次测量的源级设计，没有执行模型、训练、eval或新资格。目标是检验已观察到的上下文差异衰减是否与旧advance替换结构有关，不用较大的状态距离冒充文本语义改善。

## 1. 旧根F64物理状态没有持久原件可直接继承

已查原能力训练940成员namespace及精确源码。PhaseInitial在forward中保留完整F64 trace于Torch的ctx；其返回值是读出后转F32的16维hidden。tree_record持久化的是policy node的state_f32_hex；其中feedback_f64_hex是解码输出的反馈，不是膜/适应态。没有发现独立保存自然根完整phase trace的非源码成员。简单关键词检索命中的11个媒体文件只是内容hash含f64子串，不能将其当作物理态。

因此不得把CENTER+SCALE*saved_F32_hidden称为原始完整F64状态。若原读出本来是完整F64，这个仿射坐标变换在实数上可逆，并不等于reset；问题是旧路径已经进行了F32转换，且真正advance用MLP替换hidden。

## 2. 一次固定输入、固定参数、无优化的成对测量

使用原八个训练context8至15与已冻结的initial checkpoint；原head8只改text head，若未来使用其checkpoint，应逐字确认与initial的所有非head参数相同。输入不引入eval。执行环境优先复用已资格的Colab CPU版本，而非静默切换旧依赖。

1. 新执行一次固定encoder与原initial phase路径，显式保存编码器F32输出、初始F64物理状态、完整原phase trace及其末态S0。对F32读出与旧保存根words作逐字比较。若不相同，保留差异并明确这是新重放，不能补值或改容差冒充旧原件。
2. 从这一次相同S0分支。旧分支把S0的F32读出传给原base.advance。持续分支调用已实现CarryReference.step(S0, held_input, body, steps=4)，直接携带完整F64的两层四cell、每cell两坐标；不再次调用encoder，不将F32读出回写为下一物理态。
3. 使用同一四个非STOP动作、动作后remaining=1和原公开mask。既有初始checkpoint的反馈512权重为零。先保留原U0=0、原24个body坐标与零drive，专门测量“继续物理态”和“MLP替换”的上下文保持差异；不为了有利结果添加新随机U0或可学习投影。
4. 原反馈可以从已保存序列化输出的公开feedback读取并原样交给旧分支。它不会改变本次旧分支结果，因为原反馈列恰为零。持续零drive分支也没有action/feedback作用，应明确列出这个受限范围。它是上下文保持诊断，不是完整反馈能力演示。
5. 全部八context、四action及原两innovation分支都留存。可同时保存共享状态只计算一次的缓存身份，但不能把复制记录当作新独立样本或隐藏实际调用数。

steps=4继承已实现接口的固定步数；这给出一次新architecture的明确推进时长，而不是与MLP墙钟/物理时间天然等价的声明。body合法域、工程state界和原sample-and-hold RK4全部保留；越界应如实失败，不增加裁剪以掩盖。

## 3. 只测预先固定的状态量

根和两个分支都保存完整16维F64物理state或明确标记的旧F32 hidden，并在共同线性readout坐标中计算：

- 所有28个context pair的L1/L2距离；每个固定动作单独报告，不能只挑最有利动作。
- 各动作组的精确F32读出Gram/数值F64 Gram、均值、去均值平方能量及相对同一新根的比例；F64计算与F32词量化分别标记。
- 真实工作量、原forward调用数、wall时间、有限性和域拒绝情况。批量/缓存成本不与未缓存旧路径混称速度优势。
- 可用已经存在的训练标签给出同一个B=4 pair-margin必要上界。标签只供离线计算，不进入state、drive或actor。

此最小测量不运行head再生成新媒体、不计算新NDU、不选policy、不修改已有quality分数，也不把状态距离增加当作任务成功。它不重复已经完成的16组NumPy/VJP检查或另外三组Torch连接检查。

## 4. 何时进入真正反馈和训练

保留U0=0使本次比较最容易解释，但也意味着它不能证明action/反馈进入持续物理状态。若上下文保持结果有意义，后续独立设计须显式固定非零U0及公开投影初始化，再将action、16维观测、动作后budget和mask接入已资格的scalar-drive接口；不能把44维投影至一维自动称作信息充分状态。

最终可部署状态还须保留公开历史、已有输出缓存和剩余预算。原目标仍是Hepta内生forward process配合recursive/global NDU；这次成对测量只检验其中一个结构瓶颈。新参数初始化、完整反馈梯度、真实序列化质量和全局NDU更新应在之后明确协议中共同检验，不沿用旧terminal CE结果替代证明。

## 5. 精确源码依据

- carry_reference.py：8948d3294a034f49d8318d510031e447b2818a1ea7b4f98c894ba47c52ce23d3。
- phase_initial.py：3413900c3d637dbe55834f1e52e85d304979e1a9ada99dd0c60e4f151fb538f8。
- neural_media_model.py：54501976bc57e7fa046dc2f57297f57abee4628d1e1d06222a467f1fe04df48c。
- model_bridge.py：af7bae61a46344f54606789db6d7ccc3433416bc6a912a514eecd5d5ff6f7b1f。
- neural_media_tree.py：ebd7b5d8df3e2daac3e181d63a7bb745ea4aa40d35597388a81890daf4025179。
- tree_records.py：a76da8f7f619012b0fc3df168e660fa1cc2ba7e11cf27bc6464045ba6208b3f9。

这是可直接实现的固定forward成对测量，不需要再建立一套新的外围资格框架；本文件不报告任何尚未执行的结果。
