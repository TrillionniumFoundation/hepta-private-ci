# 视频 V2 接入真实四请求 forward owner：接口与资格草案

本阶段不修改正在执行的三请求 completion-NDU 实验。使用已冻结的主 seed 2993、按原 validation 规则选出的 step400 HCSN patch 模型，接入既有 owner；不重新训练、不按 test 结果选择 checkpoint。四个输入是四个独立请求，不是同一语义 context，也不据此宣称已完成全模态 foundation model。

## 1. 既有真实身份与输入选择

原 `patch_models.py`：6121 B，SHA256 `41972e4cddc30cf28c394f92e5c223ae2365b1e1842b9bf00b91fd9a0f2a267b`。原 HCSN model/config 保持 `3e9df1af…` / `82686f88…`。选中权重 `hcsn_2993/step_0400.pt`：33313 B，SHA256 `8fb43c8d452c0bab3d494a5ac8151ddbaccea1230fc1a57f171f6bee43b910a6`；state-dict 摘要 `a830a48f9b786f1fd89807a42aedf1d8fa09c1d794fdfc97d72f767ea1d86f1e`。原选择封条 1801 B / `745d4cbda47f265e4a036d7aebf142fbf6c4fee08fe271fba1b76370c20ace21`，封存时 test 尚未打开。

本轮功能输入预声明为原 train 数据的第一个 capture `bear`、window0、仅 frame0–3。原 `DATA_MANIFEST.json` 为 `c2e6505f…`，train.npz 为 1302584 B / `8a74d5b7fdf7e016318fa7cef7764ce74585518e2c170add67174e63e3f487f0`。准备入口只提取这4帧 RGB32 的 uint8 原字节，随后按原 `float32/255` 与 NHWC→NCHW 变换；不能读取或传递 frame4–7 作为部署目标。本次不计算新的预测质量指标，重复使用既有训练窗口仅检验原程序等价性和预算/恢复功能。新私有输入文件实际 SHA 在准备后进入独立运行冻结。

## 2. 实际状态和动作

视频状态保留原模型的 `neural` 与 `last`，另有阶段、动作序号、已经产生的 frame history 和待反馈的自己生成帧。`neural` 是两层 `(b,ready)`，各 tensor `[64,16]`；`last` 是 `[1,3,32,32]`。原始4帧 context 不进入恢复 payload。无视频随机采样；旧文本分支仍保留原私有 RNG。

| 当前阶段 | 合法动作 | 实际计算与后继 |
| --- | --- | --- |
| NEW | initialize / stop | initialize 调原 `model.initialize(context)`；进入 READOUT_READY |
| READOUT_READY | readout / stop | 调原 `model.predict(state)`；前三次进入 ADVANCE_READY，第四次直接 TERMINAL |
| ADVANCE_READY | advance / stop | 仅调用 `model.advance(state, pending)`，pending 必须逐位等于最近提交的自己生成帧；进入 READOUT_READY |
| TERMINAL | 无 | 拒绝额外 readout、advance、initialize 与 stop |

完整路径为 initialize、readout1、advance1、readout2、advance2、readout3、advance3、readout4，共8个模型动作。第4帧输出后不做无消费者的 advance。最终 neural/last 对应第3帧已反馈状态，history 保留第4帧；不能错误地把“最后产生”与“最后已经反馈”混为一谈。非 initialize 动作拒绝任何外部 raw_input。部分 stop 仍保留已生成 history，不算完成4帧服务。

## 3. 每动作成本的源推导

一个 patch 事件的 stem dense MAC 为 `50×16 + 2×4×16×16 = 2848`。初始化64个 patch、4个时间事件；一次 advance 是64个 patch、1个时间事件。每帧 head 为每 patch `64×32 + 32×48 = 3584` MAC。末层未被任务使用的 gate/out 仍按原程序执行，全部计费。

| 动作 | dense MAC | 根神经调用 | stem batch×time events | 新生成逻辑输出 bytes |
| --- | ---: | ---: | ---: | ---: |
| initialize | 729088 | 1 | 256 | 0 |
| 每次 readout | 229376 | 1 | 0 | 12288 |
| 每次 advance | 182272 | 1 | 64 | 0 |
| stop | 0 | 0 | 0 | 0 |
| 完整4帧 | 2193408 | 8 | 448 | 49152 |

输出每帧 `1×3×32×32×4=12288` bytes，四帧49152。events 定义为共享 stem 输入的 batch×time 向量事件数；不是物理秒或逐神经元操作数。旧三分支 batch=1，所以该定义不改变其171总 events。MAC 不含归一化、scan、GELU/tanh、clip、采样、编码、序列化或数据库成本；这些另列实际墙钟和内存。

原模型基础状态16384 B neural +12288 B last=28672 B。adapter 还真实保留 history 和 pending：各阶段 tensor 逻辑 bytes 依次为28672、53248、40960、65536、53248、77824、65536、77824；这不含模型参数、独立交付副本、序列化容器与 SQLite。不能只报28672 B 作为整个进程内存。

## 4. 复用 owner 与恢复契约

VideoAdapter 遵守既有 `quote/execute_admitted/validate/initial_payload` 契约；不新写预算账本。优先衔接 root 已独立审查的 `DurableProcess`，其通用 register/step/restore 不限三个 kind。视频 resource-profile 使用相同四轴，并明确 output_bytes 是新产生并一次提交到 outbox 的逻辑 tensor bytes；重读 outbox 不算新产生，不声称外部交付 exactly-once。旧三分支使用现有 durable rebinding，视频使用自己的不可变 resource-profile；共同 objective 绑定四个模型 generation/profile 的明确映射，不能假装原三模型 generation 本来包含视频。

所有输入身份、模型源、选中权重、objective、动作集合及 resource-profile 在注册前固定。预算先 admit；失败不退款；真实 tensor、pending/history 和 outbox 随 owner 的完成事务一起提交。恢复从 owner 的最新状态读取并换 epoch，不能用旧 snapshot 恢复余额。pending 未确认执行不免费重跑。原始4帧、未来帧、训练目标均不得传给恢复函数。

资格前冻结确切 owner/bridge 依赖 SHA，不能把不同 output_bytes 定义或旧摘要-only owner 混入新 profile。Private float tensor 使用原有有界 codec；Python 计时 float 只进入 JSON 证据，不放进 tensor-state envelope。

## 5. 四请求功能资格与边界

先 source-direct 参考，再44动作的同 owner 不间断执行，再真正新 OS 进程中的前缀/恢复后缀对照。原 text/image/speech 的 raw、seed2991和已选权重保持不变；视频只是新增独立请求。完整合计4726272 MAC、28根调用、619 events、68688新输出 bytes。每动作 quote 必须与实际 Linear/root/stem hooks 和已提交 tensor bytes 对上；state/history/RNG 与原完整前向逐位或沿用1e−6数值门比较。新输出、权重、raw 和数据库都保持私有。

拟固定恢复前缀：四个 initialize；文本5次 readout+4次 advance；视频 readout1/advance1/readout2。共16动作，3394048 MAC、11 calls、480 events、24581输出 bytes。剩余28动作应为1332224 MAC、17 calls、139 events、44107输出 bytes。恢复时视频 pending 是第2帧、last 是第1帧；必须从真实 state-only 数据继续，不能重新编码 context。若采用提交后真实退出夹具，先以单独运行冻结明确确切 operation 与退出点，不复用旧三模态实验结论代替四模态执行。

本阶段保留原 V2 的事实边界：两 seed 的 HCSN 比 copy 改善，但 MLP 总体 MSE 更低、训练更快；函数接线通过不改变质量排名。copy/恒速度与语音 silence/mean 仍是语义效用比较时必须保留的独立动作，不能因特定模型服务接口而被宣称全局不合法。

## 6. 原 NDU 可达图约束不能偷偷放宽

原三请求控制预算的 events 上限是171，视频 initialize 单次需要256；逐字沿用旧四轴预算时，视频 initialize 无法 admit，不能把它作为零成本/零分数占位模态。四个完整过程需要44模型动作；加 terminal 是45层，已经超过现有 native 的40层帽，尚未计入 wait。全完成所需的物理成本向量只是核算结果，不是对旧预算的修改授权。

下一步先用准确动作/cleanup/quota枚举可达 state 和逐层宽度，报告现有限制下的可行/不可行。更换时钟、合并动作、剪枝、扩大预算或 native limits 都属于新的模型/算法契约，必须另证另冻；本阶段不能借四模态接线修改当前三模态 completion 实验。
