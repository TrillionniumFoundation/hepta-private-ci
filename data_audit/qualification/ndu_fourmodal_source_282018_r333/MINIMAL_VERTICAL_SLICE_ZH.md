# 最小四模态纵向接合：复用现有 forward 的具体增量

状态：设计与源码定位，不是实现完成或运行授权。本包没有新增生产源/测试/模型入口。

## 1. 明确三个不同可交付目标

A. 直接使用 main6bb 的 InitialStatePortfolio 做冻结特征任务，是现有功能。它的自然 bank 与来源准入尚缺；不能把 feature readout叫自然媒体。

B. 在同一个原 InitialStatePortfolio forward上接四个旧媒体head，训练共同状态与媒体头，并实际序列化/解码。这是最小新的四媒体模型接缝；可以先限制fixed-policy、fixed-clock，不需要复造initializer/rates/actor。

C. 把B的真实输出、执行clock/fee/返回状态接入当前同Episode账户和完整公共历史NDU菜单。该层还需要新的budget/profile和物理law证据，不能从B的训练直接继承。

以下给出B→C的具体文件职责，避免空trait或“以后接好”代替实现。

## 2. initial_state_media_adapter.py（新薄adapter，不复制HCSN body）

输入：
- 已冻结的 InitialStatePortfolio 实例及 named parameter身份。
- 实际准入的 context bank / modality mapping / observed mode。
- 已固定的模型版本、train/eval split、dtype/device与正常环境。
- 四个旧 NeuralMedia head参数的明确 checkpoint 或冻结初始化。

操作：
1. 调用原 encode 得到context及state。
2. refinement只调用原 refine；策略调用原 log_policy，最大两步及21路径保持。
3. 终端把 state.flatten(1) 通过新的 bounded affine+tanh投到16维h；调用原 NeuralMedia.head(h,m,innovation=0)四次。
4. 所有路径保留同一forward图；共享prefix不重复forward，不detach输入状态；同参数多叶贡献由同图累加。
5. 原 NeuralMedia.initial/advance/policy不参与这一组合。unused参数须冻结并明确报告；不得因此声称827,123个原参数全被训练。也不得复制其旧initializer去替换当前HCSN初态。
6. 原 initial_state.decode 的 feature readouts可保持原功能供独立对照；若加辅助loss，系数和总objective须先固定，不能悄悄改变主目标。

默认width12时projection为96→16，新增dense MAC=1,536，参数含bias=1,552。它是新的需资格化接缝；四head本身已764,928MAC，不满足MP1旧固定账。该式不是整模型总资源上界。

替代路线是把HCSN预测features喂给旧 typed initial，但它还需要保存并应用fit-only反归一化、768维原单位/范围、模态重排和f64→f32规则；data.load_bank当前返回的bank是normalized，不能无说明直接当原unit encoder特征。相比之下state→16桥更小，且不重复初态模型。

## 3. media_assessor_and_target_manifest.py（真实目标，不把feature当媒体）

必须绑定：
- context / participant或原group身份；
- 原text、image、audio、video的wire与canonical目标摘要；
- encoder checkpoint/preprocess/code、输入mask、dtype/shape/order；
- bank字节、拆分与fit-only normalization artifact；
- objective/各模态quality/fee单位、输出codec规则和失败策略。

本组合若使用现有head，目标需服从已声明的低分辨率/长度ABI：
- text 至多63个目标bytes加EOS（head为64位置）、有效UTF-8规则；超长不能训练后静默截断。
- image32×32RGB，audio1秒16kHzmono，video4帧32×32/4fps。
- 原始自然媒体到这些目标的裁剪/重采样/下采样/文本处理必须事先固定且可追溯；不能用不相关模板冒作该context自然目标。
- 目标只供训练/terminal assessor，不能进actor公共key或decoder输入。

原encoder bank即使可读，也不单独提供这些媒体目标及物理law；已有公开aggregate也不能重建私有原bytes。先恢复并验证准确自然输入包；不能用合成qualification替代自然训练结论。

## 4. objective_and_proposal.py（目标显式，不混旧entropic与新Riccati）

可保留当前root_loss作为旧目标对照。若本轮选择nested Riccati：
- 固定公共树与合法动作，不把target/hidden innovation塞入public history。
- 每row先条件mean再flow；E、P、fee、publicclock依据明确profile。
- 终端gross与净assessment有固定[-4,0]范围，fee仅扣一次。
- actor概率是参数化law，必须保law项；未来若physical law也参数化，还需其score和clock项。
- 内部HCSN时间参数影响状态，不自动等同物理服务duration。
- 不漏掉failure/unknown mass，不按成功集合重新归一化。

现old text argmax、largest-remainder策略、PNG/WAV/AVI量化不是连续程序。最小proposal可复用旧soft_quality/连续head surrogate，但必须明确“proposal-only”，实际候选经checkpoint序列化/reload后以原bytes/codec/完整law重评。不得宣传该surrogate是actual serialized全梯度或保证下降。

先固定初始化、步长、clipping、样本/group数与全部入口数；validation可作候选接纳后不能再叫独立final test。逐失败保留已发生forward/backward/字节与费用，不能自动replay出一个干净tape。

## 5. 具体 PointService 后端（执行一条已选择动作）

输入必须是原已reserved Execute的 PointServiceBindingV1、借用canonical latents、原PointServiceIoV1和同counter，不能接受一套可替换的账户/clock。

在前置计费成功后：
1. 验model/weights/checkpoint/input binding与当前snapshot。
2. 在既定受控执行环境调用媒体模型；记录实际开始/返回clock、费用receipt、所有返回bytes和失败前缀。
3. 用旧codec做bounded parse，产生新canonical raw输出；显式映射 text/image/audio/video 与owner text/audio/image/video。
4. 同时保wire与raw摘要、shape/codec/postprocess版本。音频WAV不能直接作为PCM raw；AVI不能直接当RGB帧。
5. 原begin_output/record_outputs/confirm_service和ACK保持，不在shadow报告里假装已发布。
6. 若回执返回之后最终account拒绝，仍保存真实完整回执/输出；unwind/Unknown保首错及已发生效果。
7. 宿主工作与计量不足时拒绝；不要只绕开worst-case预费而保留实际复制或模型执行。

现PointService Port测试写latent-LE bytes只是接口fixture，不能作为这里decoder已实现的证据。这个后端可以先是受控进程+严格输入输出caps，但其IPC/环境/执行耗费和权重来源必须进新完整profile。

## 6. 资源与所有权的必须新件

保持当前MP1与200M规则原字。新媒体架构要有单独版本化budget contract，在episode创建时固定，不允许运行中换profile。
- 模型dense MAC、激活/flow/policy、参数/输入/输出复制、hash、codec、IPC、失败路径均有账。
- 同EpisodeCounter负责结构工作；实际utility费/clock是另账。
- 原MAC不足的事实不能用“CPU很快”替代。
- old model FP32、currentinitial默认研究FP64、原nativeQ24/Q32是不同ABI；转换、范围与rounding必须明确。
- encoder来源/模型artifact授权继续原规则；任意caller摘要不是physical provenance。
- 不把hosted opaque API拼接当白盒联合训练；provider收费/错误/可见事件与law仍须独立绑定。

## 7. 有意义的验证入口（仅计划，0执行）

最小固定验证集应覆盖：
- 同forward共享前缀/参数梯度路径、actor law不detach、目标隐藏不变性；
- 四个真实codec roundtrip、模态order、wave/container对raw、empty-text拒绝；
- 正常checkpoint/reload字节身份、dtype转换与actual输出界；
- bank跨group split、offset/重复、normalization artifact、输入/目标错配拒绝；
- 同privateaccount全路径、错误后前缀、返回后拒绝仍保输出、重复消费/错ACK；
- 新完整budget上界和旧MP1明确拒绝；
- 实际固定候选的heldout评估，和训练surrogate/实际bytes值分开报告。

这些测试应使用真实代码而不是镜像实现，但合成fixture只能说明功能。自然资格需确切source数据与控制profile，不能把相同context的四mask/多个seed当新增独立样本。
