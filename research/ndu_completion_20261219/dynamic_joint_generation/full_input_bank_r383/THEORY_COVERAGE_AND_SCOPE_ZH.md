# 完整输入 bank 的范围、覆盖证明与预算

状态：SOURCE_ONLY。本文和四件新 Python 均未 AST、import 或执行。这里证明接口性质并审读调用链，不把测试源码、源文件可读取或旧任务通过当成本版实际通过。

## 1. 原源码的具体缺口

原 context_stream.py（blob 7c8b77c7327e9d8fc296a2a195f0ca90265b6daf，12478 B，SHA256 6de4820634392621a6a8192baaa65345174ee99865b89622f62bfbd8411021f1）的 encode_once 先调用原 input_projection，再将完整 ordered embedding 送入 ContextHead 的 steps*32→32 线性层和 tanh。image 是 28×32→32；speech 在此之前还有每帧64→32。advance_one 每次实际传入的都是同一个 context[:,None,:]，不是下一段原输入。

原 upstream/model.py（blob 36f6c71d0b01cfab16bb28f2d6e22041587444cd，13012 B，SHA256 3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3）的 _forward_blocks 接受 [B,T,32]，将 embedded 直接送给第一层，再把各层 output 传给后一层。它允许单个 raw32 token 进入现有 body，因而无需改变原模型矩阵形状。这个接法改变了输入特征分布，不能声称等价于旧 encoder 或继承旧任务质量。

原 image_models.py 和 speech_models.py 的 decode 仅接受128维 fast-state 拼接，分别通过有 sigmoid/tanh 末层的原 decoder 生成784/4096维输出；没有原输入 skip。新端口保留这一限制。

## 2. 被保存的对象

保存的是已经由原 loader 产生的 normalized CPU binary64 words。不是任意原始图片/音频容器、文件头或可逆的全部预处理过程。

image 原 loader 把 U8 除以255时先用 float32，之后转 double；本 bank 保留的是这个既有结果。speech 的 int16/32768 后转 double 也保留原 words。原训练数据是 source 与 target 的克隆，属于重建任务；本版不把这种关系隐藏成一般多模态生成。

FrozenInputBank 保留：
- 完整输入 little-endian words，image 6272 B，speech 32768 B；
- 原 shape、kind、valid_length、原 word SHA、bank SHA；
- token 宽32、原始坐标顺序、token ordinal 和 coordinate_start；
- image 额外的16个正零 word，speech 的完整原4096坐标，包括已验证为数值零的无效后缀。

bytes 与 frozen dataclass 提供受信单线程 API 下的不可变值语义，不是对恶意 Python 对象反射或任意内存写入的隔离证明。

## 3. 精确保留命题

设原规范化 word 串 x 有 n 个64位字。令 r=32*ceil(n/32)-n，并定义 bank(x)=x||0^(64r)。元数据保留 n、shape、kind、有效长度。因此取 bank 的前8n个字节严格等于 x；两份不同的 x 不会被这个打包函数合并。该命题逐字节成立，包括合法的负零 word。

image：n=784，r=16，bank为800个word、25个token、6400 B。

speech：n=4096，r=0，bank为128个token、32768 B。有效长度 L 是1到4096的显式整数；L之后的原存储 words 仍被保留，并逐项验证数值为零。L不是由波形幅度或输出质量推断。

recover_original_words_for_storage_audit 只用于存储审计；它不是 reconstruction，也没有被 decode_terminal 调用。归档中的 bank bytes 与真正 decoder 输出必须使用不同字段和不同身份。

## 4. 实际读取与覆盖命题

第k个成功 advance 从不可变 payload 中读取坐标 [32k,32(k+1)) 的256字节，复制成私有 CPU float64 [1,1,32] Tensor，并实际调用：

    model.stem._forward_blocks(embedded, states, True, (0,), "sequential")

原源码把这个 embedded 对象交给第一层。新端口要求返回的第一层 edit cache.input 正是 embedded，并将实际 cache input 全 words 与该 token 的全 words 比较。每个成功调用保存实际 input words、位置、SHA，以及四个实际 successor state 的完整 words；这些是以后实际资格需要验收的产物，目前尚未产生。

成功读取 k 个 token 后，已送到模型第一层的有效坐标数为 min(32k,L)。顺序由 private cursor 决定，不允许重复或跳跃读取。覆盖所有有效坐标的充分且必要读取数是 ceil(L/32)：
- image：25次；
- speech：ceil(valid_length/32)，最大128次。

旧2步最多向这一 forward 端口送入64个有效坐标。image还缺720个；speech只有 L≤64 时才完整。捕获/验证 bank 本身已经读取完整输入，所以“64坐标”是模型语义读取的前缀界，不是整段程序只做过64次内存读取的声明。

无效 speech 尾部已知数值为零，存储仍完整；新 plant 不为这些尾部再执行旧64帧 padding forward。最后一个有效 token 中的无效位置仍来自已保存的零后缀。image 最后16个额外位置是显式正零。长度与位置控制寻址和终止，没有偷偷增加新的位置 embedding 参数。

## 5. 初始状态和 checkpoint

新 episode 的四个 fast-state 向量按原 profile 初始化为0.5，共128个 float64、1024 B。这是明确的新 episode 初态，不是从旧 episode 中途续接的声明。

原参数完全保留：
- image：原model 68592 + ContextHead 28704 = 97296参数，778368 B，24个Tensor；
- speech：285024 + 65568 = 350592参数，2804736 B，24个Tensor；
- 合计48个完整Tensor、3583104原始数值字节。不能拿 g002 的44-body-only模型代替。

input_projection 和 ContextHead 仍完整恢复、逐字校验并占用内存，但这条新 forward 不调用它们。原 flags 不被改写。按调用链可能连接到新 terminal loss 的 active 参数只有 image65552/speech280832，各16个Tensor；这是结构上的可能连接，不是已经得到非零梯度。

独立 input_bank_restore.py 保留原 CURRENT.context_ndu.pt 的3597523 B/SHA 3666b2c57055a86299e3e81bcf945e1f458b2f5588e81109cde4af8176851494、原 public binding、48个Tensor值、六次旧accepted steps与原generation门。全部值核对后才逐项 copy；任何部分恢复失败必须丢弃实例，不使用剩余初始化头。它没有模型 forward，不调用旧 mean-target 验证或 all-split Fence，也不把新输入 provenance 的检查冒充已经完成。

旧 composite_checkpoint.restore_complete_context 的目标均值/Fence耦合因此不必进入本次 bank 资格。原 loader 整件与本次差分保留。输入本身另在 capture_once 用完整 normalized-word pin与长度绑定。

## 6. 完整状态与仍未闭合的表示能力

可用于这一新 plant 的完整逻辑状态必须包括 immutable bank、shape/valid length、cursor、四个fast states、checkpoint与配置、剩余读取预算、已支付费用及失败/终止状态；外部随机策略还需自身随机状态。C32或仅fast states都不能替代完整 bank。

但 decoder 仍只读取128维fast states。完整保存输入、读到全部输入、输出能精确重建所有输入，是三个不同命题。本版闭合前两个的接口设计；第三个没有证明也没有实验结果。

具体反例边界：固定模型/配置、L=4096时，所有合法int16 PCM序列有2^(16*4096)种。128个binary64 fast-state word最多提供2^(64*128)种位模式。只依赖这些word的确定decoder不能对整个PCM域逐个精确还原，尽管 bank 本身仍完好。这个计数没有宣称原U8 image域也必然受同一个有限基数障碍；对 image 本版也未证明可重建。

要消除最终 decoder 的这一独立障碍，需要新的 bank读取/attention或逐块输出消费者、费用、模型与训练资格。不得把直接返回 source 的接口冒充此项工作。

本版没有实现 serialized-autograd-graph 恢复或 resume API。保留的完整state words是实际记录和后继设计的依据，不是已证明可以跨进程恢复训练图。

## 7. 工作、费用与原控制合同的变化

一次两层token forward声明8192 dense MAC；image decode58368，speech decode270336：
- image全覆盖：25*8192+58368=263168；
- speech最大：128*8192+270336=1318912。

这不包括RMS、exp/expm1、scan、Python、检查、复制、hash与框架临时内存，更不是总性能结论。

每次操作前后实际全24参数进行复制与hash，因此成功全路径的参数验证载荷达到：
- image：(2*25+4)*778368 = 42031872 B，复制和hash各一次；
- speech：(2*128+4)*2804736 = 729231360 B，复制和hash各一次。

新 ledger 将这些明确收费，不能在后续比较中丢掉。完整 RESOURCE_CONTRACT.json 分别给出逻辑读取、显式复制、hash/comparison载荷、保存字节和dense矩阵计数。它们是指定操作的载荷/字节事件，不是所有实际DRAM流量或总RSS；noncontiguous tensor会被拒绝，避免额外contiguous复制藏在该计数内。

tariff要求每类价格为严格正的有界Fraction，并接整笔shared-model预付invoice身份及分配给本stream的预付份额。两模态若共享invoice，必须事先分配份额或在共同账本只支付一次；不能把两份含同一完整invoice费用的report直接相加。invoice应用由上游证明；本模块不把一个label当成支付证明。报告中的有理数以分子/分母十进制字符串保留。费用是显式声明的模型价格，不是假装测得的硬件价格。host_seconds只是完整操作的墙钟诊断，含guard；硬件CPU/RSS及价格校准须真实资格另测。

旧两次advance预算、旧tick时间单位、旧门控输入C32、旧费用与旧NDU节点不能直接继承。每个新tick是一次raw32读取和两层推进；本模块没有H、风险核、MSE或policy选择调用。

若后继用原固定质量 G，则原重建质量盒仍须来自decoder输出/target的实际范围；联合 G=-1/4-MSE_image/2-MSE_speech/4 在额外费用之前位于[-7/4,-1/4]。扣除新费用后必须重算完整净payoff盒及H逆存在域。这里没有宣布旧[-4,0]逆域仍合格。

## 8. 失败、提交与证据

发生失败后实例poison，禁止继续或重试。模型调用/复制等分别记录 started与completed；某个stage中途失败的名义工作上界不能当成完整实际完成工作，未知前缀保留。known_declared_subtotal只包含已知completed工作与本stream预付份额；失败或未终态时complete_stream_declared_fee为null，不把该小计当成失败总费。

state commit在任何字段修改前写 STARTED_OUTCOME_UNKNOWN；所有字段/history完成后才写 COMPLETED。terminal输出同样处理。中途MemoryError或中断不能被false解释成未提交。失败时另保留当时cursor、实际state word/identity、history长度、closed字段和已保存terminal bytes；观察自身失败则明确incomplete，绝不倒推零效果。硬杀或完全不能分配记录时，外部owner仍需保留不明状态和原stderr，不能仅凭本模块声明全记录完整。

预先准备的successor身份仅表示计划写入值；独立failure observation才标明当时实际字段。history在失败时可能不完整，其字段已避免命名为“全部已提交”。

## 9. 训练与部署范围

这个bank是完整输入的存储和读取部件，不是已训练的全模态encoder。只支持原image/speech单上下文；text/video尚无本版适配。输入梯度被明确拒绝；body/decoder可在固定grad mode下保留图，但本包没有backward/optimizer或旧训练资格继承。

训练teacher可以以后按固定target定义loss；部署actor不能凭未见target挑选token/权重。本版只有固定顺序读取，没有目标评分选择。target==source的重建数据不能当成跨模态生成、真实同事件joint law或泛化收益。

当前唯一结论是一个可审阅的新输入保持/实际forward读取接口。所有真实模型行为、roundoff、质量、训练效果、总硬件费用和动态NDU接合仍需独立验证。
