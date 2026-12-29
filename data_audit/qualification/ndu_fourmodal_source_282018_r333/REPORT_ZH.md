# 四模态输出生成器、当前初态 HCSN 与 Episode 接合审计

## 结论

仓库已有两组应直接复用的实际源码。main 的 initial_state_hcsn 实现可训练初态、共享 HCSN 状态、最多两次 refinement、21 条停止路径及 actor law；历史 NeuralMedia 实现四个可训练媒体头与真实 UTF-8 / PNG / WAV / AVI 编解码。前者输出冻结 encoder 特征，后者才输出媒体 bytes；二者目前没有一个已经接好且资格化的共同执行入口。不能继续把“缺整个 encoder backward / 初态训练器 / 四个媒体头”作为全仓缺口，也不能把已有模块的存在写成自然四模态联合生成已经闭合。[S26](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/model.py) [S28](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/train.py) [S50](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/tools/hcsn/direct_stem_20261227/upstream/model.py) [S12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_model.py) [S11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_codecs.py)

本次发现的两个直接接合阻断可以从原源码定量确认：

1. 旧四媒体头仅 dense-weight MAC 就有 764,928，已大于 MP1 Emit 的 330,240，甚至大于其整个 351,232 MAC 配置；旧 typed adapter 又需 12,288 MAC，现 MP1 init 合同只有 3,584。不能把旧模型直接装到现 MP1 并继承其资源资格。[S12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_model.py) [S06](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/modality_portfolio_f32.rs)
2. 旧媒体输出是 PNG / WAV / AVI 容器；当前 completion seam 要 canonical RGB8 / PCM S16LE / VideoRgb8 raw bytes。必须做有界解码、明确模态排列、同时绑定原 wire 与 raw 身份。旧 immediate-EOS 空文本在旧 codec 可成为有效空文本，但当前 Utf8 raw layout 明确拒绝空 bytes。[S11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_codecs.py) [S10](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/decoder_completion_layout_v1.rs)

所有判断来自源码和既有公开记录的读取。本审计没有执行模型、import、forward、backward、codec、数值参考、测试、H、服务调用或下载，也没有修改 ordinary ref。

## 1. 读取范围和身份

本包完整保存 51 个选定文件的原文字节，共 459,455 source bytes，并为每件列出确切 ref、Git blob、SHA256、读取范围及源码 URL。完整字节保存不等于对全仓所有文件作逐行语义审计；selected-scope 文件的范围在 SOURCE_INDEX.json 单列。

- 原 main 读域：dcf21de7635ae7f295f87748bee040bc49f62bd5。
- 原研究接口读域：7be9dec1ac33cd86ea544ad78f3370027585b53b。
- 历史 control / media / MUNI 读域：0da0c244afc878464e9e68d2667eeb763213cf32。
- 此次只读 main ref 实际返回：6bb85878eed3cacb0e1f11a18efcae0d610e734e；新 initial_state_hcsn 的 10 个目录文件及其原 upstream model/config 均按此 commit 读取。
- PointService 是独立 source-only 候选 8cd7c7218f132f9efb6584845e1dd04b3d433ce1；本包只审其中 service/execute 全文和测试 Port::emit 片段，不把它冒作已发布或已运行接口。

目录身份/文件名搜索用于定位相关模块，不能作为全仓没有其他实现的证明。未读取或研究任何密码分析主题。

## 2. 可复用实现与执行范围

| 实现 | 真实入口/输出 | 权重或数据来源 | 本次可支持的结论 |
|---|---|---|---|
| initial_state_hcsn | InitialStatePortfolio.encode/refine/log_policy/enumerate/run；4 模态 feature readout | 新小模型参数；冻结 encoder 特征 bank；复用原 affine_coefficients | 初态、rate、readout、actor 全参数训练源码及合成功能资格记录存在；不是自然媒体 decoder |
| NeuralMedia | initial/head/advance/propose；媒体 logits/samples/pixels | 固定 seed 初始化的 827,123 参数，完整 F32LE checkpoint；非预训练 decoder | 四个实际可训练生成头与 codec 源码齐备；所核 typed V2 DELIVERY 明确科学执行未开始 |
| tiny_multimodal_joint | 从两个预定值选择实际 bytes，再真实 decode | 8 个固定模板、两个学习概率参数 | 旧报告有实际有限机制执行；不训练 encoder/decoder |
| 原 neural portfolio | Generator/critic 和 AdamW 更新 | 合成 token/wave/image/frame 任务 | 有全模型训练代码；不等于自然输出/输入来源 |
| MUNI release adapter | MLPFeatureDecoder(context) → 特征向量 | 固定 MUNI code/checkpoint 映射 | 是真实释放组件适配，但 decoder 是 feature reconstruction；本范围无视频 head 和自然 renderer |
| OpenAI Images 扩展 | generate/edit → provider base64 bytes/persisted artifact | hosted gpt-image-2，当前 provider/auth | 是实际 API 调用代码，非仅 MCP 声明；没有已读 NDU ledger 接合或本地可训练权重 |
| Responses client | POST responses → SSE | 当前 provider/model configuration | 可复用外部文本传输；不是本地 text decoder / HCSN 训练实现 |
| Realtime v2 | text/audio 会话，audio delta/done/error | hosted session；24 kHz mono格式 | 可复用音频传输/完成信号；不是已固定本地声码器或共同物理 law |
| Episode / SharedEncoder | 真 encoder callback、canonical latent、账/输出 hash/ACK | caller 已准入输入与模型/费用/时钟合同 | 是执行所有权与计量接缝；本身不生成四模态媒体 |

源码依据：[S26](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/model.py) [S28](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/train.py) [S12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_model.py) [S15](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/DELIVERY.json) [S17](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/tiny_multimodal_joint_20261218_v1/tiny_multimodal_train.py) [S18](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/tiny_multimodal_joint_20261218_v1/ACTUAL_RESULT_ZH.md) [S19](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/neural/run_neural_portfolio.py) [S20](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/real_backbone/muni_pretrained/upstream/decoder.py) [S21](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/real_backbone/muni_pretrained/pretrained_components.py) [S22](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/real_backbone/muni_pretrained/PROTOCOL.md) [S30](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/codex-rs/ext/image-generation/src/backend.rs) [S31](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/codex-rs/ext/image-generation/src/extension.rs) [S32](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/codex-rs/ext/image-generation/src/tool.rs) [S33](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/codex-rs/codex-api/src/endpoint/responses.rs) [S34](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/codex-rs/codex-api/src/endpoint/realtime_websocket/methods_v2.rs) [S35](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/codex-rs/codex-api/src/endpoint/realtime_websocket/protocol_v2.rs) [S36](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/codex-rs/codex-api/src/endpoint/realtime_websocket/methods_common.rs) [S04](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/codex-rs/hepta-neuron/src/shared_encoder.rs) [S07](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/modality_portfolio_ledger.rs) [S08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/modality_portfolio_episode.rs)。

在已读实现中没有找到同一已资格化入口完成“自然四模态输入 → 现 HCSN/actor → 四种真实媒体 → 当前同账户 ledger → 自然联合 law 与 heldout 接纳”。这是一条明确的未完成接合结论，不是全仓不存在其他模型文件的声明。对视频 hosted generator、其他 provider readiness 或当前权重是否仍位于某设备，本次没有充分证据。

## 3. 最新 initial_state_hcsn：保留并接目标，不再造一套初态模型

### 3.1 实际 forward 和因果边界

model.py 的 MODALITIES 为 text/audio/image/video。每个请求只读取 observed 指定的一个模态特征，经其 affine encoder 与 mode embedding、tanh 得到 context，再以 sigmoid initializer 得到 4 × 2 × width 的 boundary/ready 初态。默认 width=12，所以状态有 96 个词。未观察的目标向量不进入 encode；资格源码专门检查目标替换不改变预测、概率和同随机种子下的 sampled 轨迹。[S26](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/model.py) [S44](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/qualify.py) [S46](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/QUALIFICATION.json)

四个 rates 网络读 joint prestate/context/step，复用原 affine_coefficients。一次动作内 rates 冻结；model 传入的 duration 范围是 0.05..0.8。refine 只替换所选模态的两个状态分量，其余三个保持。此 duration 是模型内部 flow 参数，不是已测服务耗时或 Episode public clock。原代码没有宣称此 joint-state-dependent flow 可作同层并行 scan。[S26](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/model.py) [S50](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/tools/hcsn/direct_stem_20261227/upstream/model.py)

21 个停止路径是 1 + 4 + 16。前缀 state 与 actor 计算共享；每个中间决策为 stop 或四个 refinement；深度 2 强制终止。run 提供真正逐步 greedy/sample/fixed-path 执行，并且仅最终 decode。它不在运行时读取反事实目标，也不生成自然字节反馈。不能把 run 的 greedy 结果与训练 softmax law 的期望自动视为同一个策略。[S26](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/model.py) [S29](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/README_ZH.md)

### 3.2 实际目标与训练

隐藏三模态的均方特征误差加 step_cost × 动作数构成路径 cost。eta>0 时 root_loss 是请求和路径联合的 entropic objective：

\[
J_\eta=\eta^{-1}\log\left(\frac1N\sum_{i,\tau}
p_\theta(\tau\mid x_i)\exp(\eta\,c_\theta(i,\tau))\right).
\]

eta=0 单独计算期望 cost。actor 的 log_probabilities 没有 detach，因此同一 autograd 图保留 path cost 导数和 actor-law 导数。它不是对各请求条件 CE 的普通平均，也不是当前逐事件 conditional-mean → Riccati flow 递归。接 global NDU 时须换一个明确的新目标 wrapper，并保留当前原目标和原结果。[S26](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/model.py) [S29](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/README_ZH.md)

train.py 已使用四臂 direct_mean/direct_entropic/renewal_mean/renewal_entropic、Adam 和全参数 backward。默认 3 seeds、120 epochs、width12、step price0.02；validation 选 checkpoint/固定路径，evaluation 分开报告随机期望、sampled、greedy 与 hindsight oracle。并非缺少 encoder/initial-state/rate/actor backward。这里的 encoder 是小型特征输入适配器；不等于源大模型权重已经端到端训练。[S28](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/train.py)

### 3.3 数据与已有资格

data.py 严格限制 dimension 1..4096、12..1024 contexts、模态名称重排、F32LE 范围与有限数。它拒绝同内容容器的重叠范围、重复完整 context 特征字节及跨 split 重复；保留原 train/eval 划分，train 最后两条作 validation，其余 fit。均值/RMS 只用 fit。只有实际输入确为 E64 的 8 train + 8 eval 时才得到 6/2/8；四 masks 和 seeds 不是独立 context。loader 明确 source_provenance_verified_by_loader=false。[S27](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/data.py) [S29](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/README_ZH.md)

原 QUALIFICATION / PROVENANCE 记录 80 flow cases、21 paths、5 个选定参数中心差分与 256 sampled 轨迹通过；另 PROTOCOL_QUALIFICATION / DRIVER_RECEIPT 记录合成 6/2/4 contexts 的四臂一 epoch、重复/重叠拒绝和 greedy/sample 入口通过。本包核了这 3 份记录中全部 14 个 source SHA 字段，均逐字对应所取源。这是已有公开功能资格的来源接合，不是本代理重跑，也不是对其所有原 H 日志的重新审计，更不是自然任务收益。[S44](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/qualify.py) [S45](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/protocol_qualification.py) [S46](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/QUALIFICATION.json) [S47](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/PROTOCOL_QUALIFICATION.json) [S48](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/PROVENANCE.json) [S49](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/DRIVER_RECEIPT.json)

README 明确自然 E64 私有 bank 尚未定位。另 native_joint 公开说明曾报告 16 contexts × 4 × 768、64 次真实 encoder forward，但没有取得私有原包；应保留“已有旧真实 encoder 历史，当前目标 bank 尚未完成重新准入”这两个事实。不能把找不到该 bank 写成从未有过 encoder forward。[S29](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/README_ZH.md) [S38](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/experiments/multimodal_output_portfolio/native_joint_20261223/README_ZH.md) [S24](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/natural_encoder_bank_v1/encode_epic64.py) [S25](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/natural_encoder_bank_assembly_v2/CONTRACT_AND_PLAN_ZH.md)

## 4. 旧 NeuralMedia：有真实四媒体头，但不得虚构已运行资格

NeuralMedia 以 4×768 typed input 经四个 768→4 adapter 得到 16 维 latent；四个 dense head 分别输出 64×257 text logits、3072 image值、16000 audio samples、12288 video值。非文本用 tanh；text 每位置 argmax/EOS，旧 decoder 对63B以上返回 missing-EOS 失败。完整模型 827,123 参数、3,308,492 checkpoint bytes。固定 seed 3126701 初始化、policy 初值为零、EOS bias 为0.5。没有加载一个 pretrained text/image/audio/video foundation decoder。[S12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_model.py)

codecs 真正写 UTF-8、32×32 PNG、16 kHz/1秒 mono PCM WAV、4帧32×32/4fps AVI，再严格有界解码。feedback 来自实际解码的 bytes/pixels/samples，terminal joint quality 结合均值与最差模态，fee 按定义一次扣除。它比“把四个 latent 的 LE words 写到四个槽位”更接近需要的真实媒体机制；不能因此将其自然质量或语言能力外推。[S11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_codecs.py) [S13](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_tree.py)

typed worker 读取 8 train + 8 eval 的 4×768 bank，计划 16 proposals、28 strict batches、224 trees、17 checkpoints 和128个代表输出；旧完整树具有公共实际输出前缀，不能把私有 innovation 符号直接当 actor 可见 key。propose 用连续 surrogate 的 autograd 更新全参数，但实际树使用 dyadic rounded action counts 与序列化输出，源内明确不声称是实际 serialized objective 的梯度。[S12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_model.py) [S13](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_tree.py) [S14](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/neural_media_worker.py)

所核 DELIVERY 的状态为 STATIC_PEER_PASSED_ACTUAL_BANK_RESOURCE_AND_SCIENCE_PENDING；AST/import/initialization/model/codec/gradient/RNG/interval/H 均 false。ROOT_DATA_STDOUT 是源/数据结构静态检查，不是模型执行。这个 typed V2 的可用性应写“完整候选源码，待实际 bank/资源/科学资格”，不得把旁支 tiny-template 的旧实际结果移给它。[S15](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/DELIVERY.json) [S16](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2/ROOT_DATA_STDOUT.json)

MUNI 的 MLPFeatureDecoder 只重建 feature，固定 release映射并不能补上 renderer。其权重 map 与 protocol 可复用为来源绑定示范，但不应下载或宣称它直接提供 video/audio/image/text 四媒体输出。[S20](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/real_backbone/muni_pretrained/upstream/decoder.py) [S21](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/real_backbone/muni_pretrained/pretrained_components.py) [S22](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/real_backbone/muni_pretrained/PROTOCOL.md) [S23](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/real_backbone/muni_pretrained/WEIGHT_MAP.json)

## 5. MAC 与 wire/raw 断口

### 5.1 源码静态 MAC

| 模态 | 旧 head 输出数 × 输入16 | 旧 dense-weight MAC | 现 MP1 decoder MAC |
|---|---:|---:|---:|
| text | 16,448 × 16 | 263,168 | 6,656 |
| image | 3,072 × 16 | 49,152 | 53,248 |
| audio | 16,000 × 16 | 256,000 | 69,632 |
| video | 12,288 × 16 | 196,608 | 200,704 |
| 合计 | | 764,928 | 330,240 |

旧 typed adapter 4×4×768=12,288；MP1 init=3,584，整个 budget=351,232。以上只算 dense-weight multiply-accumulate，没有 bias/activation/state-flow/policy、复制、hash、codec 或宿主开销；既不是实测 wall time，也不是新模型完整上界。结构计量 EpisodeWorkAccount 的200M也不是这些 utility/MAC单位的替身。详细原式与单位见 MAC_LAYOUT_RECONCILIATION.json。[S12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_model.py) [S06](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/modality_portfolio_f32.rs)

### 5.2 字节 ABI

| 模态 | 旧 wire 输出 | 当前 completion canonical bytes | 必须补的实际工作 |
|---|---|---|---|
| text | UTF-8，立即 EOS 可为空 | 非空有效 UTF-8 | 预先声明空输出失败；不能测试后静默替字 |
| image | PNG/filter0/zlib0 | 32×32 RGB8 / 3072B | 验容器、有界解码、保存 wire/raw 两身份 |
| audio | WAV / mono16kHz / PCM16LE | 16000 frames PCM S16LE / 32000B | 验 format 和长度、移除容器并保原 wire |
| video | AVI / DIB-BGR / 4fps | RGB8 32×32×4 / 12288B、fps4/1 | 验 frame/order/channel 格式、固定转换摘要 |

canonical/model order 是 text,image,audio,video；MP1 owner order 是 text,audio,image,video。必须用具名槽位或显式 permutation，不能仅借同样长度的数组。[S06](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/modality_portfolio_f32.rs) [S10](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/decoder_completion_layout_v1.rs) [S11](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_codecs.py)

## 6. 现有 owner 与 encoder 的可复用边界

SharedEncoderDriver::encode 是实际可调用 encoder 接口；wrapper 保留一次调用与有限 Q24/Arc 特征。它不包含媒体 decoder，不凭 digest 认证某模型权重的充分性，也不能把任意 feature向量自动声明为同一个 pretrained encoder。multimodal adapter 和 F32PortfolioSession 的实际 refinement 路径能复用，confirm_output_bytes 只确认已返回字节及 hash。[S04](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dcf21de7635ae7f295f87748bee040bc49f62bd5/codex-rs/hepta-neuron/src/shared_encoder.rs) [S05](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-neuron/src/multimodal_shared_encoder.rs) [S06](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/modality_portfolio_f32.rs)

原 ledger 的 Plan 预留/实付、完整菜单、实际 clock、Execute/payment、refinement 或 begin_output/record_outputs、confirm_service/ACK 顺序是真实接缝。Episode wrapper 复用私有账户预费并保首错/已付账；失败不会自动退款或重置。原 service completion 要与所选 atom、next state、费用与时间一致。[S07](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/modality_portfolio_ledger.rs) [S08](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/modality_portfolio_episode.rs)

decoder_completion_join_v1 保存 local pinned 或 hosted opaque 模型身份、wire/output hash、布局、完成状态及 caps，最终仍依赖实际 retain/owner 回执；模块为 crate-private seam，不是模型 provider。它没有替调用方执行 decoder 或提供物理联合分布。[S09](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/decoder_completion_join_v1.rs) [S10](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7be9dec1ac33cd86ea544ad78f3370027585b53b/codex-rs/hepta-ndu/src/decoder_completion_layout_v1.rs)

PointService source-only 的两个入口把既有 ledger、actual canonical latent、borrowed IO/同 counter 接起来，emit 具体实现仍由 Port 提供。其测试 Port 只是输出 Q24 latent LE words，不能用该 fixture 证明自然媒体输出。本次不提升其源码资格，也不替换后续作者 clock 修订。[S41](SOURCE_INDEX.json) [S42](SOURCE_INDEX.json) [S43](SOURCE_INDEX.json)

## 7. 最小可实现的下一纵向增量

先复用现有 forward，而非再造初态/actor/body。具体源级方案见 MINIMAL_VERTICAL_SLICE_ZH.md。其最小媒体版为：

- 直接调用当前 InitialStatePortfolio.encode/refine/log_policy，保留21路径与共享前缀。利用其最终 4×2×width 状态；不复制 affine/HCSN 实现。
- 增加一个明确的 bounded state→16 learned projection，调用旧 NeuralMedia.head(h,mode) 的四个原 head，以及原 codecs。默认 width12 的投影只有96→16，但整个模型仍不满足旧 MP1 MAC 合同；需要单独版本化资源 profile。旧 NeuralMedia 的 initializer/policy/advance 在此组合不参与，不能把 unused 参数算作被训练主体。
- 使用真实的四模态配对目标与已经准入的 encoder bank；已见 CLIP two-modal 2049 ABI不能塞成4×768。原大 encoder 先冻结；把“训练其输入adapter”与“更新源 encoder 权重”分开。
- 一个新 objective wrapper 在同一 forward图上累计所有共享前缀和参数贡献，显式选择原 entropic目标或新 nested-Riccati目标；选择后保持训练/评估目标一致。软 surrogate 只产生候选，实际序列化、重载、有限验收另做。
- 具体 PointService backend 在被选定的执行 binding 下运行媒体头，预付实做工作，保存所有返回 wire/raw/错误前缀、实际 clock/费用与 ACK；不能新建一个旁路 counter 或用声明的时延替代测得时延。

开始前真正缺的材料是：精确自然 bank/配对媒体来源准入、与当前环境对应的权重/依赖资格、上述 dtype/state/media ABI adapter、新资源 profile 的保守全成本、同公开信息时序的 source law 和实际 owner 接合。现有小型研究模型能降低实现量，但不消除这些边界。

第一次限定为 fixed-policy/fixed-clock 四媒体 emit，可验证 joint head训练和实际媒体返回，但不能证明自适应 multi-action NDU 优于普通任务损失。增加两次 refinement 的策略收益还需完整合法菜单、训练/部署 law一致、heldout分组及实际时序来源。永久保留失败/Unknown，不删失败样本后重新归一化。

## 8. law / clock 可学习时的遗漏项

本包 LAW_CLOCK_GRADIENT_ZH.md 给出固定有限公共历史/共同支持下的完整一阶式。核心是每个动作 row 既需要 child path derivative，又需要 conditional-law score；参数化 clock 还需要 flow 的 logE derivative。随机 duration 改变存活信息/披露结构时不能仅对一个终点 duration求导。此为符号推导，不是新数值或模型执行。

现 InitialStatePortfolio 的 entropic objective 已保 actor-law 导数；旧 NeuralMedia 的 soft policy proposal 也有软路径导数，但 rounded count/argmax/codec 的实际字节程序不因此变成光滑函数。新 same-forward fixed-law bridge 不能在不改前件的情况下继承可学习 physical law 的资格。[S26](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/model.py) [S12](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_model.py) [S13](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_online_v1/neural_media_tree.py)

## 9. 审计结论的限度

本报告支持“存在可复用源码/明确接口和真实断口”的结论，不支持“当前设备已备齐权重”“四模态自然生成已执行”“训练已提升自然质量”“law或公共状态已识别”“200M与MP1原预算自动通过”。已有 published qualification records 的 source pins已接合；没有把这些记录改成我们的新实际结果。

后续实施应从当前6bb初态模型与旧media heads的明确 adapter 开始，保存来源差异和先前失败。没有必要重新发明初态/actor/encoder backward，也没有依据跳过数据、cost、codec、公开披露或同账户门。
