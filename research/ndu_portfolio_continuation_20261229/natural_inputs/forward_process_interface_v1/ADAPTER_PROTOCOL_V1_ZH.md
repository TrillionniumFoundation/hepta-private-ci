# 三个真实已训练 forward process：首次执行前固定协议

本阶段把历史真实文字、图像、语音模型接到同一个可恢复、共享预算的执行接口。它是 `three-trained-independent-request-forward-v1` 研究 profile，不是原生 MP1 四输出协议。三个输入来自三项独立请求；没有同一 context 四模态配对、自然生成质量优势或 NDU 调度最优性的声明。视频 V1 的验证选中 HCSN 是 step 0，训练后的 MLP 又失败于输入路径资格，因此 video 明确 unavailable；任何需要 video 的完整请求不能用占位输出或零分补齐。

## 1. 固定历史模型与真实输入

文字使用 `hcsn_mean_2911` 原 selected step100 权重 `c0f2b1bf…`；图像使用原 HCSN selected100 `d15731bc…`；语音使用修正 canonical cache 字典后的 V2 selected100 `3ec3adad…`。完整 SHA 在 `prepare_private_inputs.py` 与 `model_store.py` 中固定，分别与原 AGGREGATE 的选中记录、训练更新证据和原私有 ZIP 核对。图像/语音配置也逐字绑定，随后比较实际构造配置；新 wrapper 不重训原模型。

实际输入在任何新模型 forward 之前按固定规则取原 TRAIN 数据：PG11 第一训练章 offset1532 的首64字节；Fashion 原固定训练子集 position0、官方 index31757 的28×28像素；FSDD 原固定训练子集 position0 的 `4_george_13.wav`，4096采样前缀、3942有效采样。只保留原归一化，不选择新有利样本。语音长度只供初始化编码，随后不进 decoder 或可恢复 payload。

`prepare_private_inputs.py` 只用标准库，先验证整个父 archive 与成员 SHA，再建立新的0600私有输入文件，原件不修改。实际准备已经完成，job `1a2c1af052e-49c7-15836` exit0，0.144525秒：10文件1,553,084字节，`INPUT_MANIFEST.json`4038字节，SHA `b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998`。此准备没有 Torch、训练或生成。权重与输入只在私有运行区；公开清单只记录来源、字节数、SHA 和协议。

三者都加载同一已冻结 HCSN model `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3` / config `82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e`。本阶段是这些历史已训练参数的明确版本，不能代指不断更新的 main。模型先在 `fork_rng(devices=[])` 内构造再加载严格 state_dict，避免随机初始化扰动 ambient CPU RNG；全部生成采样使用独立 CPU generator。

## 2. 真实状态、合法动作、可取回的输出

`NEW → initialize → READOUT_READY`。初始化文字执行原模型64字节前向，保留两层实际 `(b,ready)` 和最后 logits；图像只执行 stem，保留实际两层最终状态，尚未调用 decoder；语音执行原 mask/64帧 stem，按 canonical layer0/1 从 `cache.blocks` 取最后有效帧的实际状态，丢弃 raw PCM、长度和完整 cache。

文字 `readout` 用 temperature0.8、seed2991 的私有 generator 采样一个真实字节。未达到16字节时进入 `ADVANCE_READY`，`advance` 只能消费它自己的 pending token，并把真实 recurrent state 送回同一个原模型。第16字节后终止，不执行无消费者的第16次 advance。因此恰16 readout、15 advance。生成步骤不接受 caller 提供的 token、原 context、标签或未来 target。

图像 readout 对实际128维状态拼接执行原 learned decoder，返回 `[1,28,28]` float32；语音 readout 对实际最后有效128维状态执行原 decoder，返回 `[1,4096]` float32。两者均一次 readout 后 terminal；没有伪造逐步生成或迭代改善能力。

`OwnerProcess.step` 返回 `CommittedStep(record, emission)`。只有 owner 成功提交之后，调用者才取得独立 clone 的真实 emission tensor；record 是可公开的摘要，不能替代实际输出。返回 tensor 不与 retained history 共享 storage。`output_bytes` 是此返回 tensor 的逻辑字节数；外部文件交付、网络传输和用户接收 ack 尚未证明。`stop` 没有 emission，不能把没有输出的 terminal 当作满足 required modality。

## 3. 共享预算与版本绑定

只使用根代理提供的 `BudgetOwner`；adapter 不再扣一份预算。五项 Binding 为 `model_generation/objective_digest/legal_actions_digest/support_digest/resource_profile_digest`。wrapper 的 register、constructor、restore 在 owner 任何写入前核 `asdict(binding)==adapter.binding`，再检查实际 state digest。legal action 的整体集合固定，当前 phase 的真实动作先过滤；没有通过过滤的动作不会调用模型。

一次动作先 `owner.admit(frontier, operation_id, action, Cost)`，原子保守预留四轴并置 pending；才执行实际 Torch。正常返回以真实 tensor/RNG/history 的新摘要 complete。模型异常 complete 为 failed，预留不退款、过程 poisoned。若数据库 completion 的提交状态不明，wrapper 不重试 completion；保留不确定状态并 fail closed。admit 后、Torch 前的崩溃只证明已预留，不能写成已观察到物理运算。

冻结 batch1 的矩阵乘加 profile：

| 动作 | dense MAC | neural root calls | HCSN输入events | 返回tensor bytes |
| --- | ---: | ---: | ---: | ---: |
| text initialize64 | 1,048,576 | 1 | 64 | 0 |
| text advance1 | 16,384 | 1 | 1 | 0 |
| text readout1 | 0 | 0 | 0 | 1 |
| image initialize | 254,464 | 1 | 28 | 0 |
| image readout | 58,368 | 1 | 0 | 3,136 |
| speech initialize | 655,360 | 1 | 64 | 0 |
| speech readout | 270,336 | 1 | 0 | 16,384 |
| stop | 0 | 0 | 0 | 0 |

完整三请求预算恰 `{dense_macs:2532864, neural_calls:20, events:171, output_bytes:19536}`，共36动作。forward hooks 实测每个 `nn.Linear` 的 `output.numel()*in_features`，包括依旧执行的 inactive terminal gate/out；root hooks 计实际模型/decoder调用，stem/token输入长度计 events。语音虽只读最后有效状态，仍执行全部64帧，故不得按62帧少算。

这些轴不包含 scan、激活、softmax、采样、哈希、I/O 或模型加载；它们没有被宣称免费，实际 scientific wall/RSS 另报。完整成功动作的 observed vector 必须等于 quote。qualification 的参考路径、反例探针和第二次重放另产生实际运算，不能冒充只用了一个 application run 的预算；全父/子进程模型 hooks 额外记录其三项可观测前向计数。

## 4. 快照与独立恢复

payload 含实际状态 tensor、phase、action_index、下一 logits、pending token、生成历史和私有 RNG；管理 frontier 在 payload 外。快照存 `run_id/process_id/epoch/revision/state_digest`、五项 Binding 和 payload；所有 tensor 先 clone 成最小 storage，单文件≤4MiB，`torch.load(weights_only=True)`，逐字 SHA 再校验 payload 摘要。

快照文件 SHA 不能证明新鲜度。必须以同一 host 持久 owner 的当前 active committed frontier 恢复并换 epoch；旧revision/旧epoch/pending/failed 不恢复预算，不自动退费。恢复后的模型 state digest 不包含管理 epoch，才能与连续执行的相同物理状态比较。

连续基线与中断实验使用各自 run，但相同输入、权重、私有 seed、动作序列与预算。先按 image/speech/text 初始化，再文字5次 readout、4次advance；此时 image/speech尚未readout，text有第5个 pending token。三份快照建立后，独立新 Python 进程只收到原权重、配置、manifest和快照；其输入目录明确不存在4个raw输入文件，不调用raw loader。先各自向 owner restore 换 epoch，再执行图像/语音readout及余下文字11字节。

连续与恢复的最终完整 payload 摘要、采样 bytes、RNG、输入诱导状态和36动作的物理因果顺序必须一致。管理 restore 事件、epoch、墙钟单列；owner 的 `reservation_projection` 按operation id排序，仅作集合一致性，不充当因果 trace。原历史模型直接 forward 与 adapter 的 float32误差门为最大绝对差≤1e−6，采样字节/RNG必须完全一致。

## 5. 固定反例、实际资源与保留范围

必须保留所有资格门：错误Binding在register/constructor/restore前拒绝且owner不变；初始化前readout、重复initialize、image/speech advance、额外readout context、caller指定advance token、重复operation id、零预算、未提交tensor修改、terminal重复readout、旧epoch动作、旧snapshot恢复、必需video缺失均在模型前拒绝，状态/RNG与owner余额不变。

独立故障探针在一次实际image stem完成后主动抛错，核预留不退、过程failed、后续retry/restore拒绝。它是预声明故障注入，不是自然模型训练失败。SQLite并发与admit后崩溃资格使用根代理已执行的独立owner阶段；本阶段不重复把那17个独立进程说成真实Torch生成。

首轮固定 `qualify_real.py --mode full`，Torch2线程/interop1，实际CPU affinity1或2，RLIMIT_AS软硬均2GiB；科学上限240秒、独立恢复子进程60秒、完整云合同600秒。优先正常Colab/Kaggle准入，失败保留后用已批准ROG只读Torch2.9.1+cpu环境，不安装或覆盖系统环境。三模型没有训练步，raw输入、权重、快照、输出与数据库留私有。公开只选源码/协议/来源身份/聚合资格JSON/原日志，任何失败均保存，不因结果改input、seed、动作顺序、预算或门槛。

资格通过只能关闭三个历史 trained forward process 的执行、重放与共享预算接线问题。四模态共享生成主干、视频可用训练路径、同context配对、全局效用与风险校准、NDU实际动作调度，以及感知/内容质量优势仍分别是开放任务。
