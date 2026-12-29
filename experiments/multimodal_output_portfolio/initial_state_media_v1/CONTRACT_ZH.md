# 初态 HCSN 到原四媒体头的薄层契约

状态：新源候选，尚未运行。本轮只接固定路径，不改变 InitialStatePortfolio 原 actor 或 entropic 训练代码。原主体引用 main 6bb85878，媒体头及 codec 引用 0da0c244；完整字节由本轮 source freeze 固定。

`MediaBridge` 取得一个 CPU FP64、width12 的原 InitialStatePortfolio 和一个 CPU FP32 原 NeuralMedia。调用原 encode、至多两次原 refine，用新的 96→16 affine+tanh 投影连接原四个 head。初态/flow 不复制。当前特征 readout、actor 与旧 media 的 initializer/flow/policy 都不参与固定路径目标，明确冻结；未被所选输入/动作使用的其他参数可能仍无梯度，必须如实报告。投影的 seed3419 初始化在独立保存恢复的 RNG 上进行。

输入/内部 state 顺序为 text/audio/image/video；输出和 codec 为 text/image/audio/video。每个请求只允许一个 observed 模态，未观察目标不进入模型数值或检查。固定路径和目标在运行前声明；选择路径不读取待评目标。

FP64 state→FP32 latent、head argmax、量化及容器输出是明确的表示操作。smooth surrogate 的 autograd 仅说明该连续计算约定的候选梯度，不声称是实际 serialized bytes 程序、Q24/Q32 或最优策略的导数。

`canonical_media.py` 调用原有界 decoder，保留每个原 wire；PNG→RGB8、WAV→PCM S16LE、AVI→VideoRgb8，文本保原 UTF-8。即时 EOS 的原空文本得到 `REJECTED_EMPTY_UTF8` 并保留空 wire/raw；不替字、不筛掉该样本。畸形容器保原 wire 与错误。输入 type/外层 cap 违反在 decoder 前拒绝，由原 caller 保留输入。本模块不执行 native Episode 支付/ACK；全部 READY 才可取得按 owner 顺序排列的 payload。Python 的 READY 记录只是转换结果，不是 native 输出准入权限。

各 wire≤32768B，raw固定为 image3072B/audio32000B/video12288B，text1..63B。四个 wire≤131072B，四 raw≤47423B。Python tuple/object、模型参数、临时张量及宿主 RSS 不等于上述 payload 上界。序列化函数逐个写入 caller 持有的字典，后续失败仍保留已产生的 wire。

新增投影1536 dense MAC；四原媒体头764928 dense MAC。还需计算原 observed encoder、initializer、选定 rates、affine flow、激活、转型、复制、容器/有界解析、hash 与失败路径。该组合不符合旧 MP1 330240 Emit / 351232 total 的合同，也尚未取得原 Episode 200M 执行资格。原限额不变。

拟新资格只使用明确的合成机制输入/目标：一次原初态模型初始化、一次原 NeuralMedia 初始化及一次新投影初始化；两次相同固定路径 (1,2) 的 forward，其中第二次只改变未观察的三个输入槽，检查真实输出不变；只对第一次同图做一次连续四头 surrogate backward。预计 encode2/refine4/projection2/head8，actor0/feature-readout0/旧media initial-flow-policy0，另四模态 codec 正常与畸形固定样本。全部案例及原入口计数需在 runner 冻结后才能执行。自然 bank、配对媒体、自然质量收益与原同账户 Port 接入不由本机制资格替代。
