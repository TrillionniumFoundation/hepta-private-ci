# 训练后 QVI encoder / 双输出头 / critic 的原生接线审计

审计基线：主线 `c85ff8b89a7111f5deb37e0c42434ab78dac2026`；现有接口读取固定于
`bc902fb7edb8f3683705db73e3eb57fa94ec2fae`。本文件说明实际接口差距和下一段
可实现的装配；不把 probe、内容哈希或数值资格当成生产 admission。

## 1. 已存在的真实接口与不兼容点

| 部件 | 实际接口 | 对当前训练模型的影响 |
|---|---|---|
| HCSNQ001 | 166 参数：76 body + 8×10/10 readout；8-cell full population law | 本轮训练的 64→5 encoder、48 初态参数、8×42/42 双头不是原 166 参数格式 |
| 新初态 adapter | 5 个 f64 输入，48 boundary + 2352 optional mass 参数；不可变 400 状态 | 可复用真实 step；冷启动训练使用前 48 参数，不能把其余 2352 槽算成有效训练容量 |
| NeuronModelPort | feature_vector_q24、drive_q24、prediction_q24 与实际 runtime receipt | 不能把 F64 QVI 快照直接塞成 Q24 向量并宣称同一 numerical profile |
| FeatureSequence V3 | 带 mask/坐标/身份的不可变 Q24 sequence | 有序输入支持存在；其 reader 是另一 Q24 attention 实现，不是 QVI 执行器 |
| HcsnShadowReadoutV1 | 固定七个旧 streaming 特征、旧 observation law、固定训练/合同身份 | 不接受新的 415 维 QVI state critic；相同“continuation”名称不代表兼容 |
| MP1 SessionV1 | 固定四模态 action menu、两次 refinement、固定 MAC profile | 与本轮两个输出、joint QVI advance、三个 continuation stage、抽象 tick tariff 不相同 |

源码依据：

- [NeuronModelPort 与 Q24 请求/回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bc902fb7edb8f3683705db73e3eb57fa94ec2fae/codex-rs/hepta-neuron/src/runtime_types.rs)
- [InferenceControlModelPort 验证与转接](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bc902fb7edb8f3683705db73e3eb57fa94ec2fae/codex-rs/hepta-neuron/src/inference_control.rs)
- [FeatureSequence V3](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bc902fb7edb8f3683705db73e3eb57fa94ec2fae/codex-rs/hepta-infer-core/src/sequence_feature_v3.rs)
- [现有 sequence reader](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bc902fb7edb8f3683705db73e3eb57fa94ec2fae/codex-rs/hepta-infer-worker-host/src/model_worker_sequence_v3.rs)
- [固定旧 observation-law readout](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bc902fb7edb8f3683705db73e3eb57fa94ec2fae/codex-rs/hepta-neuron/src/hcsn_shadow_readout.rs)
- [MP1 profile 与 reserve 检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bc902fb7edb8f3683705db73e3eb57fa94ec2fae/codex-rs/hepta-ndu/src/modality_portfolio.rs)

MP1 当前明确要求 budget=351232 MAC、init=3584、decoder=[6656,69632,53248,200704]、
refine=[8704;4]、max_refinements=2。四个 decoder 合计 330240；余量恰好容纳两次
8704 refinement。不能把本轮 `1+ticks+2+controller` 的抽象单位重新命名为这些 MAC，
也不能把一次同时改善 token/image 的 QVI advance 任意命名为 Text refinement。

## 2. 应冻结的训练后模型封装

最小可复用对象是独立、有版本的 QVI 输出模型 envelope：

- 上游输入 profile：64 维可见/遮挡图像特征的顺序、数值缩放、mask、来源身份。
- encoder：64×5 权重与 5 bias；明确 tanh 只用于输入编码，神经动态仍为 QVI。
- body：76 个 HCSNQ001 body 参数与所有 grid/phase/FIFO 常数身份。
- 初态：ResetDeposit 的 8×6 参数与本次新 adapter profile。
- 双头：8×42 权重与 42 bias；前 10 logits 为 token law，后 32 经 sigmoid 补像素。
- readout：每个退出点的累计上层 boundary 与最终 boundary；depth=0 的均值槽复用最终槽。
- critic：415 维 feature profile、训练得到的 center/scale、各 action/stage 权重、
  moment 的 eta/回报区间/费用合同、固定 continuation-policy 身份及 action 顺序。

参数字应按实际 f64 bits 或有版本 F64LE 编码绑定，保持训练导出与原生读取可逐字节比对。
双头不能覆盖 HCSNQ001 原来的 10-logit SHAPES 后仍声称二进制兼容；可把原 body
放入独立 envelope，显式携带新头和初态 profile。

### 已修复的 415 维 feature 约定

首次接线审读发现 `joint_model.observable_features()` 的前八项曾使用原始 boundary，
而 `visible_state.VisibleState.features()` 使用归一化 boundary。这个差异已在训练源码
`96e5dc0` 冻结前修复：当前两个 extractor 都使用
`2*(boundary-LOW)/SPAN-1`。这已不是剩余 blocker。原生导出必须遵守修复后实际训练
extractor 的逐项约定，不能仅核对长度后混用其他 profile。
mean/final readout、held input、depth 和 remaining budget 同样应固定顺序与缩放。

## 3. 可独立落地的原生装配切片

第一段是只读的 `FrozenQviOutputModel` 与有界请求会话：加载上述完整 envelope，
运行实际 encoder→初态→原始 QVI ticks→双头，在 0/16/32/64 等冻结退出点给出
实际 token 概率与重建图像。depth=0 必须按约定读取初态，不能暗中运行一次 step。
这段应先用训练导出的 checkpoint 与所有退出点的参考输出做原生比对。

会话需要保留四部分实际状态：400 维 QVI law、4 维 readout 累计量、5 维 held input，
以及当前 depth/剩余预算。`observe()` 只构造声明的可见 feature，不能接收 label、
缺失像素答案、候选未来真实 reward 或根据答案选择的 future route。

第二段是显式的 QVI qualification control profile：使用已冻结 critic 估计完整 net-return
指数矩，在合法动作上选择；controller 自己收费，Continue 后留足 Emit reserve。
每次实际执行后才提交新的 law/ledger/receipt，不能把估计的 successor 当成已发生的推进。
离线枚举全轨迹可用于评价；原生动态执行若要声称节省计算，必须实际只运行被选中的前缀。

本轮应该先用独立 QVI menu/抽象费用 profile，不改 MP1 既有合同。若下一步扩展 MP1，
应添加明确版本与单位的注册 profile，并保留旧 profile 的完整拒绝/预算测试；保留
已有全 owner-context 绑定、legal support、reserve 和真实 execution acknowledgment。
新增自然模态/硬件 MAC profile 需要自己的 encoder、decoder、操作计数和资格证据。

第三段才是实际 inference.control host 装配。现有 `NeuronFeatureDriver` 要求已加载
模型、resource grant、真实输出身份与资源观测；`NeuronModelPort` 的注释明确禁止
digest-only stub。应新增真实执行上述 bundle 的 backend 或明确的 F64 feature profile，
沿既有 host grant/terminality 路径返回观测，不生成假的 runtime receipt，不扩大权限。

纯 encoder/QVI/head 运算可继续归 neuron owner；qualification 组合应留在 learning.eval
等既有资格层。若增加 qualification→neuron 的本地依赖，需按真实关系登记 module uses
及验证现有架构规则，不能为省事让 production owner 反向依赖资格层。

## 4. 当前还没有被证明的内容

本节保留 `bc902fb7` 审计时点的判断；后续已完成项见第5节，不能将历史缺口当成仍未实现。

初态 adapter 与 native probe 使真实 HCSN 初值和轨迹可以被核验，不等于训练后
encoder/双头/critic 已经原生加载，也不等于 ordinary production dispatch 已连接。
有限样本 critic 估值、动态收益、自然媒体语义、实际硬件节省与全局最优性分别需要证据。
这份接线审计保留这些区别，后续实现和结果应各自记录完整源码与模型身份。

## 5. 本轮后续实际实现记录

`9950816b2ef1347def2a6a9fb2987d7fdca7dc3a` 增加了独立 HCSNO001 F64LE
envelope 与原生 `HcsnQviOutputModelV1`：模型完整保留891个F64字，在四个注册
退出点执行真正encoder→ResetDeposit→QVI→双头，产生categorical token law和
mode-L 8×8的u8像素。333个scoped tests通过；合成权重32请求及真实训练fixed17、
conditioned17各16请求均有原生执行与独立比对。具体被测/格式化源码、容差、原包和
结果见 `NATIVE_OUTPUT_RESULTS_ZH.md`，不能把之后注释变更冒充既有binary的构建源。
因此“训练后的encoder/初态/body/双头没有原生加载”这一限定缺口已在该profile闭合。

`aa89e977b3d6d5a5bba407cf7b32e350c504aa16` 进一步增加 HCSNC001 policy
envelope、415维实际当前状态观察、原固定critic的后继身份校验与Continue/Emit执行。
旧静态API与动态API共用实际carry；完整费用由71-unit独立profile核算，末端controller
仍收费，完整net-return moment不再重复减费。源码有6项新增行为测试，原生门禁和
cross-language运行结果分别记录，不因源码存在而提前宣称通过。

它们仍是显式研究资格API，未接普通inference.control host，没有替换Q24 reader或
既有MP1四模态MAC合同，没有安装新的runtime model、grant或生产dispatch路径。
8×8可见图像→十类token+缺失像素也是具体任务，不能自动升格为自然文字/音频/
图像/视频全语义decoder。剩余的效果、校准、全局最优性和普通生产装配需各自证据。
