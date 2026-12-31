# 同 capture 的过去／未来任务、真实前缀与隔离终端评分 V1

状态：SOURCE_ONLY。本冻结只允许源码、字节身份和 AST 审阅。准备、加载权重、Torch、模型、评分与条件控制实际执行均未发生；执行仍由 runtime_compute 在根审及具体运行冻结后唯一负责。

## 1. 固定问题与证据范围

只使用原 DAVIS RGB32 开发库的 34 个 capture，保持 21 train / 7 validation / 6 test 的既有顺序。每个 capture 只取 window_start=0：过去帧 0–3，未来帧 4–7。旧库每段有 24 帧，本阶段不使用其他滑窗作额外独立样本，不重新下载或按效果换 capture。原 split/媒体已经被项目研究过，validation/test 是 development heldout，不是 pristine confirmation。

图像输入是当前 capture 第 3 帧的固定灰度 crop：每个像素 floor((77R+150G+29B+128)/256)，取 rows/cols 2:30，输出 784 个原始 uint8；图像模型任务仍是已知过去重建，输出时间是 3。视频输入是同 capture 的 0–3 帧，输出时间为 4–7。两视图真实共享一个来源，但不是两个独立传感器，也不证明跨模态语义对齐、语义收益或 foundation model 能力。文本和语音没有同 capture 配对，本阶段不补造它们。

使用原 image step100 和 video primary seed2993、validation 选中 step400 的完整权重与原模型类。图像模型原训练域是 Fashion-MNIST；不得因换成 DAVIS 灰度输入而声称已学会场景语义。全部旧质量负结果保持。

## 2. 三个有界执行阶段

1. prepare_bank 是纯标准库准备器。完整核原 DATA_MANIFEST、三个 NPZ 及其唯一 frames.npy 的 CRC、NPY header、所有 uint8 原字节 SHA。原始数组形状分别为 21/7/6 × 24 × 32 × 32 × 3。只截取固定窗口，不解 JPEG、不中途改变 resize、不调用 Torch。固定输出写入全新私有目录，模式 0700/0600，原始源不改。建议 1 CPU / 256 MiB / 30 s；实际输入输出 SHA 必须在准备完成后另冻。
2. collect_bank 使用单个只读模型池，对 34 个请求顺序执行固定完整路径。Python3.12.3 / Torch2.9.1+cpu，CPU float32、1 observed CPU、Torch1/interop1、逐进程 AS16 GiB；内部180 s、整树240 s、外层600 s。ROG 的 H 内存请求与实际 cgroup 观察另列，AS 不当作 aggregate 证明。正式 Colab/Kaggle 优先按实际环境和已装传输合同准入；不能借用旧 NO_READY 或假称云执行。
3. score_bank 是独立标准库进程。只有完整 collection seal、最终 collector receipt、其实际外部 SHA 和成功运行回执均封存后才能启动。它才收到隔离 terminal-inputs 目录。建议 1 CPU / 256 MiB / 内部60 s，外层明确有界。它不导入 Torch/NumPy，不读取 owner Tensor，不执行模型、NDU 根或优化。

第三步不会回调第二步，也不会重选模型、前缀、窗口或阈值。阶段之间每次输入来源和运行身份都需另冻；当前不提前编造实际 manifest 或成功结果。

## 3. 真实数据隔离

准备器形成两个目录：

- policy：PAST/IMAGE × 三 split 共 6 个 raw 文件、POLICY_MANIFEST、model_assets 内 9 个旧模型/配置/来源文件，共 16 个输入；每件 ≤4 MiB，总量必须 ≤8 MiB。旧 bear 的 image.derived.u8 与 video.context.u8 不复制到 model_assets。
- scorer：FUTURE/IMAGE × 三 split 共 6 个 raw 文件和 SCORER_MANIFEST。图像 target 是过去第 3 帧，视频 target 才是未来 4–7。所有 future 字节及每请求 future SHA/分帧 SHA 只在该 evaluator 侧；policy 请求记录连这些随 capture 变化的 future identities 也不包含。

原全库的固定 NPZ / dataset manifest SHA 是来源身份常量；它们不是可以读取未来像素的能力。POLICY_MANIFEST 的 request 行是严格字段白名单，只含 capture/time、过去及派生图像身份、typed input digest 和两个过去特征。collector 不接受 scorer 的目录参数或返回值。目录分离和审定代码的数据流是本研究的信任边界，不声称已建立针对恶意代码的 OS 文件访问沙箱。

特征精确采用共同 return_contract.py d8a6cd3e…：last_rgb_sum 是过去第3帧 3072 字节之和；temporal_abs_sum 是相邻3次过去变化的9216个绝对差之和。固定 cell=2·1[last≥393216]+1[motion≥73728]，不看未来或损失选阈值。准备和 collector 的独立过去验证都记录工作/墙钟；它没有神经 MAC 也不等于免费 NDU 决策。本 collector 没有 NDU decision 阶段。

## 4. 原模型接线与新请求绑定

ModelPool 仅复用旧 SharedCaptureRegistry 的已审 checkpoint/source/config reload 路径，绝不调用它的原 bear raw_input、support 或 adapters。旧 manifest 中的 bear 说明只保留模型来源，不冒充当前请求。旧两 raw 文件实际缺失；旧 raw_attempts/returns 始终为零。新 CaptureRegistry 对每个当前 capture 实际构造其 uint8→float32 归一化输入，并将真实 tree_digest 与纯标准库准备的 typed digest 比较。

新 registry 每请求使用自己的 source/support/objective/resource 和真实 input digest，原 NeuralAdapter / VideoAdapter / JointForward / JointOwner 字节均不改。model_family_generation 只表示共同冻结权重、配置、数值/adapter/composition 源，不能塞当前 capture。execution_bindings_sha256 独立绑定该 capture 的完整实际 controller+image+video Binding，全部 Binding 同时保留，不把不同请求伪造成同一个 objective。

每个请求有独立 owner DB。controller setup、8 个固定 round、close；前两轮每轮 image+video，后六轮仅 video。实际神经核依次执行，但同一 round 的 controller 与所有被选模型先在同一 owner batch 预留，再原子提交状态与 outbox。每个真实 stem/head entry 都独立检查整个 pending batch、全部成员 epoch、预扣余额和 operations。snapshot 与持久 owner 行保存实际模型 state/RNG/history；本阶段无需重做已经通过的崩溃资格，且没有恢复重跑分支。

记录注册前缀、每次真实 round 前后阶段/余额/frontier、报价与实际 records、实际 hook 计数、outbox 新 emission 及完整 trace。这里只观察一个固定 interleaving，不把未执行的替代 interleaving 说成实测路径。后续 selector 如复用这些完整输出评价其他前缀，必须另外证明冻结独立 adapter 的路径条件并保留这一边界。

## 5. 固定计量，不新增诊断 forward

每个 capture 的 image.initialize/readout 为 254464/58368 dense MAC，1/1 root calls，28/0 events，0/3136 逻辑输出字节。video.initialize 为 729088 MAC、1 call、256 events；三次 advance 每次182272 MAC、1 call、64 events；四次 readout 每次229376 MAC、1 call、12288 字节。

因此每 capture 是 2506240 MAC、10 root calls、476 events、52288 逻辑输出字节；8 round、10 模型动作、20 owner operations（setup1 + 8 controller dispatch + 10 模型操作 + close1）。34 capture 的唯一完整采集上限为：

| 量 | 固定完整值 |
|---|---:|
| dense MAC | 85212160 |
| 真实 root calls | 340 |
| stem events | 16184 |
| 新逻辑输出字节 | 1777792 |
| owner operations | 680 |
| 实际 raw 返回 | image34 + video34 |
| collector 过去特征验证 | 34 |
| 训练 / native / scalar root | 0 / 0 / 0 |

模型只加载一次，其墙钟、source/hash/输入验证、过去特征验证、serialization、DB、fsync、archive 和 retained storage 与上述神经四轴分别报告。每请求 owner retained payload 上限4 MiB，不等于 DB 文件体积保证。所有 weight/state digest、全局 Torch RNG 和原始输入/源码前后身份须一致；无参数更新。每轮真实输出在追加资格检查前 fsync 到私有 F32 文件，owner 已同时保存真实 committed state/outbox。

## 6. 隔离终端评分和共同数据合同

每请求保留一个 52288 B 的私有 little-endian F32 文件，严格顺序 image(frame3)、video(frame4/5/6/7)，并保存每段 shape、offset、SHA。Scorer 对完整实际输出逐段核字节，图像 target 784 元素、视频每帧3072元素；target 先按原 uint8/255 的 nearest-even F32 归一化，然后准确提升至 F64。误差为 math.fsum((prediction-target)^2)/N，以 struct.pack('>d',value).hex() 保存，不把十进制打印当原始浮点身份。

每条 scored row 严格沿共同 return_contract：同 capture、同 window、过去和未来 SHA、共同 model family、独立 execution bindings、固定 feature/score digest、图像1个 MSE、视频4个有序且保持配对的 MSE、5个实际输出 SHA 和实际 trace SHA。禁止混 capture 拼四个未来返回。完整路径只接受五个真实输出；缺输出处罚1是后继前缀效用合同，不能用来填补本阶段缺失或失败输出。

独立 train_bank.json 恰含原21个 train 行；validation_evaluation.json 恰7行；test_evaluation.json 恰6行。不能让 policy 先读34行再过滤。三个输出文件分别具备固定来源 identity；所有评分部分行先逐条 fsync，完整 bank 最后封存。

这份数据足以描述一个明确的、保持配对的经验 future-return 数据集，不识别任意 P(future|完整X)。每个 capture 只有一次观测未来。General 的后继 selector 使用固定过去 cell 内等权视频联合经验 law；image 用 cell mean 作确定性点预测，不把跨 capture 的已知过去重建差异当未来随机风险。单原子 cell 的经验方差0不能叫已知未来；empty cell 必须 unsupported。学习/评价训练 capture 时需排除其自身，不能拿同 capture 已记录未来当部署 oracle。

## 7. 失败、部分结果与实际门

不自动重试模型，不补跑失败 capture，不换数据/预算/阈值。每请求异常保存已发生 meter、真实 admission observations、raw 计数、joint.history、当前 owner 视图、实际已写 trace/emission 身份；原 DB/所有已生成文件保留。保存失败不覆盖首个异常。硬 kill 后尚未落盘的物理工作仍未知，不声称可以免费恢复或退费。

准备、collector、scorer 各自使用全新 output；源码冻结在执行前后逐字核验，原文件不覆盖。必须同时保留唯一 H/云 job 的权威退出、完整资源观察、source/input before/after、每请求完整 trace/输出身份、所有成功与失败报告及 artifact 封装失败历史。数据、Tensor、权重、DB、raw emissions 留私有，只发布源码、哈希、有限评分和公开审计。任何交付容量不符应如实失败并保留原字节，不删除样本或压缩证据范围来通过。

本阶段的通过仅表示按固定来源和同 capture/time 获得真实输出、隔离终端评分与完整记账；不是条件律校准、NDU最优策略、共同语义收益或自然质量优势。训练、求根、selector 部署、额外基线和新语义判断均须后继独立合同。
