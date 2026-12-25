# 最小真实模态接口资格计划
状态：SOURCE ONLY，尚未执行本计划。以下是新 profile 的固定合同草案；旧四文本请求、原失败、null、模型/权重/来源门均不改。
依据见 MODALITY_CAPABILITY_AUDIT_ZH.md 与 SOURCE_BINDINGS.json；已冻结模型仅有统一 token head 和显式音频注入，媒体 codec 缺口单列。

## P0. 把“输入、生成、解码、完成”分开

InputAdapter 产出带语义布局的合法模型输入；GenerationReceipt 保存实际 token/embedding 操作与成本；OutputCodec 产出媒体；CompletionReceipt 验证最终媒体、任务版本和已结算费用。
只有四层均有实际回执的模态，才计入完成掩码。token 可生成、摘要非零、容器存在均不足以单独证明完成。
所有来源必须在下一版本冻结前确定。当前没有已绑定的原模型音频/图像/video output codec，不伪造兼容性，也不静默换用别的模型。
运行时/权重/官方来源/ABI/device、1260键与4 shard 门继承；增加模态 adapter 是新的科学 profile，不扩大旧成功范围。

## P1. 首个可具体接线的任务：一段真实短音频→文本

先绑定一份已有授权来源的语音 PCM：单声道、16 kHz、0<样本数≤16000、确定 bytes/SHA、固定文本提示。当前审计未选定媒体原件，不能把合成440 Hz波形算作真实语音。
一次有效例固定：一段音频、batch=1、不padding其他请求；音频frontend调用1次；输出特征为有限 L×560，0<L≤32。
SenseVoice 实际附加4个查询位置，N=L+4≤36；audio_indices 为整型 [2,N]，批号全0、位置唯一、全部在提示区内，恰覆盖N个保留槽。
wrapper 在神经调用前拒绝：三列表长度不一致、缺索引、重复索引、越界索引、特征维度/有限性错误。不依赖原 zip 的截短行为。
有效例提示总长度≤128、新生成位置32、总canvas≤160；调用原 generate 一次：steps=8、temperature=0、top_p/top_k=None、alg=entropy、alg_temp=0、block_length=32、cfg=0、add_boa_token=False。
不调用 CTC，不训练或反向，不追加生成直到“看起来好”。保留原step/token/history、EOS/MASK行为、prompt与注入实际位置。

预定神经工作上限：1次AudioEncoder、1次audio_projection、≤8次forward_dream；输入神经阶段预计280次音频Linear、70次depthwise Conv1d，投影2次Linear，主干每步197次Linear/Linear4bit。
这些是源码导出的调用清单，不是实测。observer须分阶段记录实际模块、shape、次数；不能把音频额外调用塞进原 steps×197 文本总门。
每个N位置的音频+投影 Linear MAC 为：
`N [560·1536+512²+2·512·2048 +69(512·1536+512²+2·512·2048)+512·3584+3584²]`。
音频depthwise MAC为 `70·N·512·11`，另列；主干每步canvas长D的Linear MAC为
`D [28(2·3584²+2·3584·512+3·3584·18944)+3584·176264]`。
attention矩阵乘、norm/activation/softmax、量化、frontend、加载与codec各有实际时间/资源账；上面公式不宣称完整FLOP。
保留原CPU8 GiB/GPU13 GiB边界。音频阶段时限、总新任务时限和素材SHA须在派发前写定；不能把本计划的缺失字段当作可执行请求。

最小有限资格列表为4例：1有效音频注入；3个预检查负例分别缺索引、重复索引、位置越界。负例须0 frontend/0 encoder/0主干并留拒绝原因；它们不扩大为所有恶意输入测试。
有效例验收：实际特征与嵌入形状正确、原shape/finite/设备门通过、费用完整、未剩MASK且文本非空，并有媒体输入/源码/模型/运行时身份。
这只验证真实音频输入接通文本生成，不把非空文本称为识别精度、音频合成或NDU提升。质量须另有预声明任务指标与对照。

## P2. 图片接口先补兼容codec

冻结8192种image code的真实ID已查明；这不确定VQ码本权重、latent排列、原生分辨率、颜色空间或归一化。
先定位与固定模型训练协议同义的原始 image tokenizer/decoder 源、配置、权重和码序列布局；不以同码本大小推定可互换。
完成此字节绑定后，最小计划为：1份固定原生尺寸图像的encode→codes→decode格式检查；1次image→text；1次text→image→真实decoder→独立像素/文件检查。
量化重建允许有损，指标不能写成原像素逐字相同。固定重建误差量、输出尺寸、有限像素、有效文件只是接口资格，不是图像质量优势。
生成slot数、steps、canvas上限、codec内存、输出文件大小、时限必须来自已知布局再预注册；当前不能任取32个token就称完整图像。
新增token合法性mask或CFG参数均形成独立采样profile；保留原P/提案变化和全部conditional/unconditional费用。
保存非法码、缺码、错误布局、decoder失败；实际失败不得被替换为预存图片或text描述。
如冻结模型未公开兼容codec，结论就是缺少输出完成接口；不将此缺口用另一图像模型的成功掩盖。

## P3. 音频输出与视频接口的最小先决条件

音频输出：绑定16384码的同义codec/vocoder、码序时钟、采样率、begin/end及长度合同。SenseVoice的25055类CTC是识别头，不能充当该decoder。
绑定后仅固定1条text→audio请求和1次decode，保存码、PCM、实际时长、声道/采样率/有限幅值、封装检查及全费用；可播放/非零不等于语义质量。
视频：须先确定帧码是否复用image family、每帧边界与空间布局、时戳/帧率、容器以及模型训练时序协议。只有video特殊token不足以补出这些信息。
最小随后接口可选固定2帧短片→text和1次生成2帧→对应decoder→容器→独立帧数/PTS/尺寸检查；确切token数和资源预算等协议确定后才填。
两帧试验只检查序列接口，不能外推长视频、动态一致性或四模态联合质量。复制静止帧或只封装现成帧不计模型视频生成。
图片/音频/视频codec首次下载、装载、编解码、失败与重试都单列成本；本阶段不下载、不执行，不提前写通过。

## P4. 首次portfolio接线与可反驳检查

先把一次有硬上限的完整generate作为宏动作，交回真实receipt与完整联合canvas；不要直接把内部任意diffusion位置当独立可提交动作。
若后续要逐步NDU控制，先独立抽出原 _sample 的精确一步，固定step/block/timestep、候选核、transfer排序、RNG消耗与费用；验证其与相同冻结整段轨迹的关系。
所有候选logits/评分、未选候选、CFG双分支、frontend与codec均记账。真实观测后才更新公开历史；下一动作/风险子预算表在后续抽样前固定。
初始encoder不是免费固定状态；输入变化和后续共享hidden/canvas变化都进入状态与梯度。当前no_grad推理不声称完成训练接口。
原NDU driver/递归aggregator/偏好保持；terminal采用同一完整输出组合Ψ与全部费用。四个各自置信度相加或换成固定CE均不能冒称原目标。
STOP需要所有请求模态通过真实完成验证、所需编码/封装/提交费用已付且无未决责任；只完成文本时，只能报告文本子任务。
四模态声明依赖各实际backend、版本与codec，MP1非零摘要仅是结构条件。完整神经共享状态另设joint_state_digest，不能伪装四独立latent。
下一次有效实验顺序是：先P1的真实音频输入链；并行做P2/P3来源与布局绑定；接口就绪后各执行其预注册最小资格。任一门失败保存首错，不能自动换模型、换素材或改阈值。
