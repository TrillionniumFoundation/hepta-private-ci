# 视频 V2 接入既有持久化 forward owner：固定功能资格 V1

本阶段不训练、不重新选模型、不重算语义质量，不修改已完成的三请求 completion-NDU 实验。要检验的是四个**独立请求**的真实模型过程能否共享一个已有 owner，逐动作正确扣账和提交，并在真实进程退出后只靠数据库继续。它不是同一语义 context 的全模态基础模型，也不是四模态 NDU 调度或 MP1 四输出确认协议。

## 1. 冻结的真实模型和输入

旧 text/image/speech 输入与所选 step100 权重逐字沿用原 `INPUT_MANIFEST.json`：4038 B，SHA `b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998`。文本仍为原 seed2991、temperature0.8 的16字节生成请求；图像/语音是原单次重建过程。

视频只用早已指定的 primary seed2993、原 validation 选中的 step400：33313 B，SHA `8fb43c8d452c0bab3d494a5ac8151ddbaccea1230fc1a57f171f6bee43b910a6`，参数摘要 `a830a48f9b786f1fd89807a42aedf1d8fa09c1d794fdfc97d72f767ea1d86f1e`。选择封存原件1801 B、SHA `745d4cbda47f265e4a036d7aebf142fbf6c4fee08fe271fba1b76370c20ace21`，封存时未打开 test。精确归档 `video_v2_private_hcsn_2993.zip` 为274710 B、SHA `a9615b1db6f7fe349606d81d75fadfc9d8585f7afaf2670e4dbac430a7c4dfdb`；只提取 `results/hcsn_2993/step_0400.pt`。

视频功能输入固定为原 train split 第一个 capture `bear` 的第0–3帧。原 `train.npz` 为1302584 B、SHA `8a74d5b7fdf7e016318fa7cef7764ce74585518e2c170add67174e63e3f487f0`；原数据 manifest 为2858 B、SHA `c2e6505fd848d7282475fd367aa534843ff576d5e7d197dcf3defb1f332bc16d`。标准库准备器验证整个压缩源身份，检查 NPY 的 C 顺序 uint8 `[21,24,32,32,3]` header，只返回第一个 capture 的12288个历史像素 bytes，不载入验证/测试 split，也不返回未来帧。因为只读取 NPY payload 前缀，不把这一操作称为重新验证整个 NPY member 的 CRC；整个 NPZ 的 SHA 已验证。权重 member 是完整读取，CRC和SHA均核对。

实际 `VIDEO_INPUT_MANIFEST.json` SHA 在准备完成后写入独立 RUN_FREEZE，不用占位 SHA 运行模型。原 metadata、所选权重和四帧保持私有。来源许可沿用 DAVIS 的 CC-BY-NC-4.0 与既有归属/例外捕获排除材料；不把它改写为商业许可。

## 2. 原模型、phase 和无未来输入路径

逐字使用原 `patch_models.py` SHA `41972e4cddc30cf28c394f92e5c223ae2365b1e1842b9bf00b91fd9a0f2a267b`，以及3e9df1af… HCSN model、82686f88… config。视频共享16宽、2层 HCSN 权重，64个独立 patch state；4帧是4个真正时间事件。原模型6656个分配参数、6112个训练活跃参数、544个末层 gate/out 未训练参数仍参与原 stem 计算。本阶段全部参数冻结；这里的训练活跃数不是推理 `requires_grad` 数。

原 state 为 `{neural,last}`。initialize 接收且只接收 `[1,4,3,32,32]` CPU float32 历史帧，生成4个 `[64,16]` HCSN state tensor，并保留真实最后帧。readout 调用原 `predict`，由 state 产生 `[1,3,32,32]` clipped RGB 输出；保留自己输出的 pending。advance 仅把该 pending 回灌原 `advance`。第四次 readout 后 terminal，不额外执行未被消费的 advance。last-frame 路径是原模型明确保存的 copy 基底，不能把它称为 HCSN 创造的信息。

合法流程为 `initialize, readout, advance, readout, advance, readout, advance, readout`，共8动作。NEW/readout-ready/advance-ready 可 stop；stop 的 terminal 仅表示过程关闭，不代表已生成4帧。payload 记录 immutable adapter identity、phase、action index、真实 state、pending、history；phase与计数一致，pending必须逐位等于自己最近输出，state.last必须是最近实际回灌帧。除 initialize 外任何 raw/external feedback 参数均在 owner admit 之前拒绝。时间浮点只存 JSON，绝不放进不支持 Python float 的原 Tensor codec。

## 3. 真实逐动作费用和存储

| 视频动作 | dense MAC | root calls | batch×time events | 新输出 tensor bytes |
|---|---:|---:|---:|---:|
| initialize | 729088 | 1 | 256 | 0 |
| 每次 readout | 229376 | 1 | 0 | 12288 |
| 每次 advance | 182272 | 1 | 64 | 0 |
| stop | 0 | 0 | 0 | 0 |
| 完整4帧 | 2193408 | 8 | 448 | 49152 |

独立外层 hooks 计量所有实际 Linear/root/stem 调用，包括 source-direct 参考和所有失败路径；adapter 自己的计量也必须等于 quote。MAC 包含实际运行的末层无用投影，不含 scan、GELU/tanh/clip、采样、layout、验证、序列化、数据库与加载；这些成本另报墙钟和内存。输出 bytes 是新产生并一次提交到 durable outbox 的逻辑 Tensor bytes，不是外部网络交付；重读 outbox 不产生新的模型输出或再次扣费。

视频原 state 为28672逻辑 bytes；加 history/pending 后，8动作保留的 Tensor 逻辑 bytes 依次为28672、53248、40960、65536、53248、77824、65536、77824。另有返回副本、模型参数、codec容器、SQLite和临时内存，不能以逻辑 state 大小代替 RSS。

四个完整请求合计44动作、4726272 MAC、28 calls、619 events、68688新输出 bytes。每个完整 owner run 固定此四轴余额、64 operation quota、64 MiB retained-storage cap。这里是新功能资格的明确预算，不是修改旧 NDU 预算。source-direct参考、不间断owner过程、crash前缀加resume后缀共三份完整前向，总模型计量应为14178816 MAC、84 calls、1857 events；装载/管理及 source-direct 参考费用单独列明，不装作用户服务预算内的免费计算。

## 4. 共同 owner 与固定崩溃点

直接复用已实际资格的 `DurableOwner` b3719903…、原 shared budget/types，以及 `DurableProcess` 2cf30594…，不新写预算账本。四个 process 的 immutable objective 绑定所有4个 model generation 和各自 resource-profile；每步先 admit，之后真实数值状态、outbox和frontier同一次 complete_state 事务提交。失败不退费，pending不确定执行不自动重跑。

不间断和crash-resume执行同一动作序列：依次 image/speech/text/video initialize；文本5次readout和前4次advance；视频readout1、advance1、readout2。16动作前缀消费3394048 MAC、11 calls、480 events、24581新输出 bytes。固定 `video:003` 的 complete_state 事务返回后、bridge返回前，子进程写有限JSON证据并真实 `os._exit(62)`，不手写 Tensor snapshot。

随后新OS进程只拿权重/manifest和原SQLite。所有5个 raw文件均不在它的输入目录，raw loader额外替换为抛错函数。它恢复4个 process 的当前 committed state，逐个增加epoch；视频应处于R2后的advance-ready，pending为第二输出，last为第一输出。通过outbox两次读回遗漏的第二输出，实际模型meter仍为0；本地ack幂等、不改余额，不声称外部exactly-once delivery。

后缀是 image/speech readout，文本剩余22动作，视频剩余4动作，共28动作、1332224 MAC、17 calls、139 events、44107输出 bytes。最终4份完整payload、所有文本RNG/history、视频state/pending/history必须与不间断过程逐位一致；各run88个模型admit/complete因果事件投影及余额相同。恢复管理事件单列。这是原owner的逐成员fencing；**不声称4成员一次原子restore、controller/策略共同持久化或整个调度器崩溃恢复**，这些属于root另一个JointOwner阶段。

## 5. 冻结检查和失败保留

source-direct参考沿用旧3模型实际forward，再调用原视频 `model(context,return_state=True)`；旧数值门1e−6，视频输出与最终state还要摘要逐位一致。视频完整流程8动作的quote、hooks、retained bytes逐项核对，不能只测wrapper。

固定15个parent拒绝案：初始化前advance/readout、改raw摘要、错dtype、5帧结构、错binding注册、未advance连续readout、外部prediction参数、在advance重传context、pending篡改、last篡改、phase计数错、patch state shape错、terminal后advance、第五输出。所有案都要求owner全视图与实际forward meter不变。fresh child另有stale epoch和重复operation两案，合计17案。另执行一个真正NEW-stop，0模型成本、0输出、明确未完成视频服务；不把它算第18个拒绝案。

所有原始源和输入前后SHA、参数摘要、全局CPU RNG保持；加载随机初始化使用fork_rng。公开仅源、冻结协议、完整有限JSON、日志、资源/进程/路由回执；原权重、帧、逐样本输出、Tensor状态和SQLite始终私有。失败保留原partial owner、已保存实际Tensor、真实meter和异常；不修改阈值、不换模型、不续训。本资格不重算旧V2质量；其MLP误差更低且训练更快的事实不受功能通过影响。

科学全进程树外层240 s；每个子进程45 s实际等待帽，entry单进程180 s结果边界。Torch threads2/interop1，实际选择准入affinity中的至多2个CPU；正式云若只有1个affinity，明报1，不称2核。继承的RLIMIT_AS为每进程2GiB；整树内存是否由真实cgroup执行要以实际provider/ROG回执为准，不能用AS冒认。优先正式Colab/Kaggle准入，原许可/大小/忙状态失败保留，既定ROG后备不改变科学源。

## 6. 尚未闭合的四模态NDU容量

旧三请求events预算171，视频initialize单次256，不能admit。完整4过程44动作需45层，超过现有native40层。原有界整数拓扑枚举显示，允许完整四轴费用但保持36slots时已有40446 states、2478最大层宽、162956 edges，超出4096/128/16384；这只是容量核算，不是新调度执行。不能通过隐藏免费encoder、替换输入、扩大native门或把视频设0分数绕过。下一调度方法/预算合同须独立证明、冻结、实测。
