# 自然四模态 input memory 与 pooled root CE：预注册有限切片

状态：源码草案，必须由 owner 发布完整源码、协议、manifest 和数值环境 lock 后，才能执行合成资格或读取媒体进行模型运行。本文件不包含新实验结果。已有八个 train 与八个 eval context 都已参与历史研究；本轮全部称 development，不称新 holdout。

## 1. 已有事实与本次确切差异

固定研究源为 `bfffb444e74313430427877dc5c433e64942b266`。旧 `stateful_actual.generate_actual_two_step` 已交付完整四输出法则：先在真实初态执行四个 innovation=0 的 head，得到 text/image/audio/video 四份实际 payload；两次预算内的 refinement 只替换相应 cache 项。每个终端已有四份 payload，没有用 None 或默认质量冒充缺失输出。完整树为 9 个 actor 节点、76 个 payload（4+8+64）、73 个终端、81 条条件边、8 个后续 carry。初始 text 可以是合法空字节串，这是实际质量问题。

旧 head 只接收 16 维物理 readout 与固定 innovation，没有输入媒体 memory。它会重建可见区。新 profile 保留初始四 head、原 count16 actor、两个等概率 innovation、两次 refinement、真实持续态和旧基础收费；只给 head→payload 增加 input-only memory composition，并将新训练目标明确写成统一 context prior 下的 root CE。旧源码、旧输出、旧负结果不修改。

本轮复用的是原固定 H、两层各四 cell、每 cell 两个坐标的 **16-state sample-and-hold RK4 Call/Risk profile**，不是后来独立实现的 400 存储坐标 HCSNQ001 QVI/full-law profile。它有真实 `CarryReference.step/pullback` 与 `carry_torch` 的保留 trace VJP，不以通用 tanh body 代替。此切片也不证明 reset/refractory/renewal law、全模态基础模型训练效果或一般 Merton/FBSDE 全局最优。

## 2. 固定数据、模型与权限边界

输入 bank manifest SHA256 为 `c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc`。固定顺序是 **text,image,audio,video**，每 context 的特征为原 F32LE `[4,768]`，availability mask 为四个 1。`memory_inputs.Bank.observations` 只读取已损坏输入及对应 encoder words，检查原 row 的 input SHA、feature SHA 和 unit norm；不打开 target payload。

head8 原件为 3,308,588 bytes，SHA256 `90fab334794c9dbfae2b1eaf8d64fd97497cd14ca6c615a53686ac18d24b6654`；layout SHA256 为 `4fc62b34f96f6ebe23bb8e516ec91fd0d2e81177e056a0c987ed1a3e63a3e3d0`。原 F32 base words 直接复制，原 24 个 body 参数精确提升到 F64；新增 U0=1/16、44+1 projection=0，完整 22-block before words 必须复现历史 SHA256 `adf4fb14a59682863da9f2c594b85972fbc59e0ebea61eca83fbfa66b5325afe`。不加载先前实际 CE 下降后的 joint checkpoint，不重新初始化随机权重。

所有模型参数、decoder、状态转移与 actor 都没有 target、context ID 或目标派生 mask 参数。`Observation.index` 仅用于保存结果，不传入 `generate`。generation 接口仅收 embedding、availability、input memories、当前参数与明确的 actual/soft profile。target 仅在生成完整树后进入 reward 函数。训练候选当然依赖训练 reward；这与把目标作为推理时控制输入不同。

`train` 必须包含原 index 8..15 全八项。所有 train 选择完成并以 create-only `TRAIN_SELECTION.json` 保存后，才读取原 index 0..7 的 `eval` observations/targets；全部 eval 只报告，不能重选、改步长、改 alphabet、改费用或补训练。空文本、非 ASCII 目标及失败 case 不得筛除。

## 3. Input-only damage mask 与实际输出合同

| 模态 | 仅来自 input 合同的缺失区 | 可见区保持与实际交付 |
|---|---|---|
| text | 原损坏规则按 Unicode **字符位置**：偶数位置或 whitespace 保留；奇数非 whitespace 替换为 `_`。从 observed text 扫描此规则，得到 placeholder 的 input byte offset | 可见 UTF-8 字节逐字节保留；偶数位置原本就是 `_` 时仍是可见字节。只在缺失 placeholder 的 head row 中选 ASCII 33..126 的最大 logit，精确 tie 选最低 byte。不读 target length，不允许提前 EOS。输出长度固定为 observed byte length≤63 |
| image | 32×32 RGB 的 y,x=8..23，三通道；input filler 必须为 128 | 其余 RGB8 值精确复制；缺失值按原 `round(127.5*(head+1))` 量化，交付 canonical PNG |
| audio | 16,000 个 PCM16 样本的 index 4000..11999；input filler 必须为 0 | 其余 PCM16 整数字逐个复制，包含 −32768。缺失值按原 `round(32767*head)` 量化，直接序列化为 16 kHz 单声道 WAV，避免 `/32768→×32767` 损失可见字 |
| video | 四帧 32×32 RGB 中间两帧，scalar index 3072..9215；input filler 必须为 128 | 第一与第四帧 RGB8 精确复制，缺失帧用原 RGB8 量化，交付 canonical AVI |

这里的“可见 bytes 不变”对 text 是原字节，对图像/视频是解码 RGB8 sample bytes，对音频是 PCM16 sample words；不能把重新压缩的整个 PNG 容器当作字节不变。实际序列化后必须重新 decode 并检查所有可见 sample。每个终端仍交付四份真实 payload。

ASCII-only 是明确的有限 completion profile：可见 Unicode 保留，但隐藏的多字节 Unicode 字符不能由单 ASCII placeholder 精确恢复。不能从 target 发现这类字符后换 alphabet 或延长输出。完整 head 仍执行；只使用其缺失位置并令可见位置 decoder VJP 为零。没有声称减少 head 矩阵乘法工作。

## 4. Actual feedback 与 soft feedback 是两张图

actual 使用原 F32 softmax 表示概率，原 largest-remainder `1+allocate(11*p)`，每 actor 共 16 份且五动作正支持。两个 innovation 各 1/2。所有 73 叶概率是 1/1024 的整数倍，精确质量总和为 1。

actual 第一次 refinement 完成后，先 composition、实际序列化、实际 decode，再用原 `codec.feedback` 的 15 个归一化 chunk mean 加有效位形成 F64 observation。原 owner 读取当前物理态、已选 action、实际 feedback、剩余预算和 availability，经原 44→1 projection 执行一次四宏步 carry。第二次 refinement 后没有无用的额外 carry。私有 innovation 符号只参与当前 head，不作为显式状态控制特征传入下一 actor。

soft 使用 `1/16+(11/16)*softmax(F64(effective_logits))`，保持全部动作支持。numeric 缺失区暂不量化，按原整数单位进行连续 composition；text 缺失区使用 94 个 ASCII logits 的 F64 softmax 期望 byte。可见值是常数。15 个 chunk mean 基于这份 soft composed output，进入另一次真实 carry；不是 actual 前向加 soft 反向的 straight-through estimator。

两张图分别报告 loss/CE 以及差异。text soft reward 是期望 aligned-byte agreement，并包含固定 output/target 长度不一致的归一化；它是实际 byte-edit reward 的代理。numeric soft reward 使用原 span（RGB 255，PCM 65535）的连续 MSE。实际 reward 始终对实际完整 payload 使用原 `codec.quality` 和 `G=sum(q)/8+min(q)/2`。不再使用上一轮八 target 的 calibrated contrastive proxy。此更改有独立声明；pool/conditional 新两臂之间共享相同新 proxy，可比较 context 聚合差异。

原 anchor 的 projection 为零，因此此处 head→feedback→未来 state 的梯度在 anchor 点为零；projection 参数本身仍可有非零梯度。非零 projection 合成资格检查的是连接在后续参数状态下成立，不把它当作 anchor 已有非零反馈梯度的证据。

实际 codec 的 argmax、integer rounding、EOS 及 count16 allocation 不可据此声称有完整普通梯度。中途 codec 改变后续状态与动作，不能套用仅终端量化的误差界。soft 图的 first-emission feedback、当前状态、held input、物理 body、actor 和 head 路径全部保留；初态 encoder 只连接一次。

## 5. Root objective 与完整费用

固定 η=4。单 context 的 complete-law moment 为 `m_i=sum_leaf p_i(leaf)*exp(-4*R_i(leaf))`。训练 pooled loss 是 `(logsumexp(log m_i)-log 8)/4`，而旧式 mean conditional loss 是 `mean(log m_i)/4`。两者同一图、同一 reward、同一参数；pooled 的 context 风险权重为 `softmax(log m_i)`，并非固定 1/8。有限事件和中的 policy 与 payoff 依赖都进入 autograd，不额外重复 score 项。详见 POOLED_OBJECTIVE_ZH.md。

保留旧基础 research tariff：initial=1/8，第一次 refinement 后 transition=1/32，四模态 refined emission 依次为 1/64、1/32、1/32、1/16，提前 STOP=1/256。initial 覆盖 stem、初始四宏步、四 head、root actor 和初始 codec；transition 覆盖 feedback/projection/后续四宏步/child actor；最终 reward 仅扣一次完整 path fee。

新 memory profile 额外固定 input-memory setup=1/1024，每个实际复制的可见 scalar 收 1/2²⁴，初始四 payload 和每次 refinement 都支付。不改旧基础价格，不用结果校准这项费用。text/RGB 的 scalar 是一 byte，PCM 的 scalar 是一个 16-bit sample。此为前瞻固定的抽象研究收费，不代表测得 FLOP、硬件货币或真实延迟。

独立 input-copy-only 对照直接交付 observed 四份原始合法 payload，保留损坏区，完全不运行 stem/head/actor/carry；收费为 setup=1/1024 + 原四容器总 bytes/2²⁴ + stop=1/256。它与神经法则分开报告，不冒充发生过生成计算。

完整树枚举的离线工作与一条推理路径费用分别记录：每树 76 head、9 actor、9 carry 调用（1 initial+8 continuation）、36 宏步；单路径是四 initial head 加最多两个 refinement，以及最多八宏步。报告全部计算 wall time；不能把期望 path tariff 当作整个离线训练枚举的硬件耗时。已保存 foundation encoder 的建立费用不重算，所有臂都只复用该固定 bank。

## 6. 固定候选、接受规则与拒绝

完整顺序为 legacy_anchor、memory_anchor、pooled_step_1_8、pooled_step_1_32、pooled_step_1_128、conditional_step_1_8、conditional_step_1_32、conditional_step_1_128。前两臂使用同一全部参数、不同 decoder，无参数更新。零 projection 下，二者所有 9 个节点的物理/actor words 与全部 76 head words 必须逐字相等；仅 memory composition 与明确额外费用不同。

在同一 memory anchor 的全八 train soft 图上，分别计算 pooled 与 mean conditional 的完整梯度。18 active blocks 共 825,228 坐标；4 个旧 flow 块保留不更新。每个候选都从同一原 anchor 独立进行 **一次** gradient descent，固定 step∈{1/8,1/32,1/128}，整体 L2 cap=1，再按既有 box 投影（U 与 projection weight ±1，其余 ±4）。不是六次续接训练，不从候选互相 warm-start，不根据 eval 或中途结果增加候选。

每个候选都先完整 actual train 评分。legacy_anchor 始终是 fallback。memory_anchor 必须相对 legacy 的 pooled CE 增加超过 1e-8，四模态均值质量、非空文本概率、四输出均有效概率均不得下降超过 1e-12。六个更新候选必须同时相对 legacy_anchor 和 memory_anchor 满足这些条件。满足者按 train pooled CE 最大、精确 tie 时 expected path fee 最小、再固定 index 最小选择。

actual 的概率与 reward 用 Fraction 精确保存；exp/log 用 mpmath 80 decimal digits 计算，存 75 位十进制。这是有限经验数值门，**不是形式 interval 证明或统计泛化保证**。所有八个候选、所有不通过的条件与负值均保留。若无新候选通过，选择 legacy 原 anchor；任何拒绝都不得覆盖原 22-block 参数。copy-only 是独立参照，不被隐藏，也不用于重新修改接受规则。

选择 seal 之后，对全部八个候选及 copy-only 运行全部八 eval context，只报告原选择的表现和全部对照表。另保存所有 memory 模式的 soft train/eval 值，说明 actual/soft 差距；这些 after 值不再反传或更新。

## 7. 必要资格与保全

发布前只允许 AST、源码 hash、格式及只读审查。发布后先运行 `verify_pooled_objective.py` 和 `verify_memory.py` 的合成资格，不读私有媒体。必要检查包括：

执行时统一由 `verify_memory.py` 在完整 source/environment admission 之后调用一次 pooled `run_checks()`，再继续 memory/恢复/归档资格；不重复运行 pooled CLI。private CPU600 的固定三阶段、增量原件保全和实测时间门另见 PHASE_EXECUTION_ZH.md。

1. 同一合成模型下新 legacy 重放与原 frozen `generate_actual_two_step` 的 76 payload、9 个物理/actor/count 节点、73 叶 cache/path/count 逐字一致。
2. 可见 Unicode、偶数位置 literal underscore、PCM −32768、RGB 边界全部保持；所有 76 实际 memory payload 可见区域精确复制。
3. 扰动 reward target 会改变评分，但重新生成的完整 payload、actor 与物理树不变；生成器 API 不接收 target。
4. 73 叶总概率精确为 1、每叶四 output、每条路径费用独立累计一致。
5. composition 的可见位置 VJP 为零、缺失区解析 VJP 匹配；八条第一次 feedback 路径全部连接，非零 projection 合成例能检测反馈梯度。
6. pooled 完整 policy+payoff+state 梯度匹配独立链式核对，包含 pooled/mean 方向相反反例；不能只查一维常数聚合。
7. 构造真实独立 proposal，再令接受门拒绝，原全部 22-block words 不变。

所有 actual payload、完整树、每 payload quality、每叶 reward/fee、参数 checkpoint、两套完整 gradient、选择及输入读取顺序保留于 **private** 输出目录。输出 create-only，单文件≤4 MiB，总原件≤256 MiB、≤20,000 文件；超过界限即失败并保留已有 prefix，不截断或只保存成功项。需要上云时按 arm 分包满足具体 provider 的原件限额，不能把超过旧 96 MiB 的完整研究硬塞旧容器。public Git 仅存源码、协议、纯数值脱敏报告与原件 hashes；私有媒体、语义内容和权重原件只入 private scratch/Library。

数值环境由独立的已发布 JSON lock 指定 `python` 和 torch/numpy/scipy/mpmath 四包版本；入口逐一核对 metadata 与实际 imported versions，要求 little-endian、默认 CPU/F32、单线程、deterministic algorithms。已锁定的 CUDA-built wheel 可以使用，但本 profile 的参数、输入、状态与全部算子均在 CPU；原 stateful owner 的 exact-device guards 保留，前后检查 CUDA 未初始化，记录 `torch.version.cuda`，不调用 availability/device 探测或 CUDA 运算。旧 encoder venv 已缺失不是可跳过身份检查的理由。可恢复授权独立环境，但不可偷偷更换已冻结数值环境或修改两个既有公共训练环境。

## 8. 入口

先按 UPSTREAM_PINS.json 还原 12 个原 source 文件，不导入未校验模块。使用同一已发布 SOURCE_MANIFEST 和 environment lock：

```bash
python verify_memory.py --upstream-root /PRIVATE/ORIGINAL_SOURCE --environment-lock /PRIVATE/environment.json --environment-lock-sha256 ENV_SHA --source-manifest-sha256 SOURCE_SHA --freeze-commit FROZEN_COMMIT --output /PRIVATE/NEW_MEMORY_CHECK
python run_memory_study.py --upstream-root /PRIVATE/ORIGINAL_SOURCE --environment-lock /PRIVATE/environment.json --environment-lock-sha256 ENV_SHA --source-manifest-sha256 SOURCE_SHA --freeze-commit FROZEN_COMMIT --bank-root /PRIVATE/COMPLETE_BANK --head8 /PRIVATE/head8.f32le --head8-layout /PRIVATE/head8.layout.json --output /PRIVATE/NEW_COMPLETE_STUDY
```

命令是接口说明，不表示已执行；ENV_SHA/SOURCE_SHA/FROZEN_COMMIT 必须填写实际发布并核对的身份。合成资格失败须保留原件、说明原因、单独修订再发布；不能悄悄放宽容差。全部 development 结果不足以宣称自然四模态泛化已闭合。
