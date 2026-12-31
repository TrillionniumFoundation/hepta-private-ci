# 同一 bear 捕获的派生图像与视频：固定功能资格 V1

## 1. 研究问题和边界

本阶段把既有真实 capture 的两个确定视图交给既有两个训练过的 decoder，并使它们的真实状态、输出和协调进度共同持久化。唯一来源是已封存 DAVIS train/bear 的 RGB32 帧 0、1、2、3。图像由第 3 帧中心 28×28 crop，按 (77R+150G+29B+128)//256 确定地转灰度；视频输入仍是原四帧。所有来源、原帧 SHA、派生规则、typed Tensor SHA、原权重和输出时间索引必须绑定。它是同一捕获的派生视图，不是两个独立传感器，也不是跨模态语义训练或新的真实文本/语音配对。

image 只重建当前第 3 帧的派生灰度图。video 保留原 seed2993、validation 选中 step400 的 HCSN patch 模型，预测时间索引 4–7。时间索引不是时间戳秒或帧率；原数据中这些值未知。text/speech 在此 context 下不可用，required 需求不能以 0 分、dummy 或 class label 补齐。旧 Fashion image 100-step 和视频 V2 的质量、MLP 对照及其他负结果不变。

图像模型训练域是 Fashion-MNIST，本派生 bear 图属于域外诊断输入。因此只报告其当前图像 MSE 和零额外神经调用的源视图复制 MSE=0，不设质量优势门。未来视频真值像素不读取，不报告新预测质量。没有 NDU 求解、全局最优或 semantic alignment 结论。

## 2. 源、准备与身份

六件 core 已独立固定在 shared_capture_joint_source_v1；本资格新增 common、negatives、child、full、entry 五源。本候选仅 AST、逐字身份和文档，不导入候选、不做准备、模型反序列化、NN/native/训练。

纯 stdlib prepare_capture_inputs.py 另经根审后由 runtime 唯一执行，预算 1 CPU、256 MiB、30 秒。原始输入仅为已授权原 three-input manifest、image.pt/image.config.json、原 video manifest/video.pt/SEALED_SELECTION/DATA_MANIFEST 和既有 12,288 字节四帧 raw。它不打开原 train.npz、future frame、其他 capture 或音乐。原 checkpoint 均不改变。

准备生成 10 个 manifest 引用文件，加 INPUT_MANIFEST.json 共 11 个正式私有输入；其中仅 image.derived.u8 和 video.context.u8 是两个原始视图。PREPARE_RECEIPT 是独立准备证据。新派生图像实际 SHA 与 typed Tensor digest 必须在真实准备后固定到 RUN，禁止预填成功。归一化为 CPU float32(uint8)/255，video 转 NTCHW。纯准备器的精确 float32 byte 推导必须由实际 Registry.raw_input 的 Torch typed digest 独立吻合。

full 模式另外用既有 raw 重算 validate_prepared_context，实际检查两个视图的派生关系；这两次主机文件读取单列，不是神经调用。entry 的前后文件 SHA I/O 同样不计为模型 raw loader 调用。fresh 恢复只复制九个非 raw 文件，两个 raw 真正缺失，Registry.deny_raw=True，不重算原像素派生。

## 3. 固定执行合同

两个原模型均为 CPU float32、eval、requires_grad=False；image 是原两层 HCSN final-state bottleneck 与原 decoder，末层 gate/out 的执行 MAC 仍完整计费。video 保留原二维 patch-state cache 和最后真实/自己预测帧，只在三个 advance 消费自己先前产生的帧，最后一个 readout 后不做无用 advance。原 image 固定 0.5 初态不被改称输入编码初态。两个模型在本阶段均为确定性，image payload 的 RNG 为 None，video 无随机状态；全局 Torch RNG 前后必须相同。

固定计划共 8 协调 round。round0 同批执行两个 initialize；round1 同批执行两个 readout；round2–7 仅视频交替 advance/readout。总模型动作 10，最大批含 controller+2 模型=3，后六批含 controller+video=2。固定 1 setup+8 dispatch+10 模型+1 close=20 owner 操作；预算不能从 snapshot 恢复。

| 阶段 | dense MAC | neural calls | stem events | 新逻辑输出字节 |
|---|---:|---:|---:|---:|
| image initialize | 254464 | 1 | 28 | 0 |
| image readout | 58368 | 1 | 0 | 3136 |
| video initialize | 729088 | 1 | 256 | 0 |
| 每次 video readout，共 4 次 | 229376 | 1 | 0 | 12288 |
| 每次 video advance，共 3 次 | 182272 | 1 | 64 | 0 |
| 一条完整路径 | 2506240 | 10 | 476 | 52288 |
| crash 前缀，两 round | 1271296 | 4 | 284 | 15424 |
| fresh 后缀，六 round | 1234944 | 6 | 192 | 36864 |

neural calls 为实际 stem/decoder/head root 入口；events 为 stem 输入 batch×time，其中视频包含 patch batch。MAC 只计实际 Linear dense forwards，不计 scan、激活、布局、序列化、哈希、模型载入、反向或 I/O。setup/dispatch/close 的主机时间与 owner 操作计数单列，无原生求解。所有神经 root 的独立 hook 在实际入口检查整个当前批已 pending、同 epoch、四轴总费用已预扣，记录实际账本。

## 4. 三条实际物理路径与唯一崩溃点

只执行一个 full 科学入口。父进程先执行原始模型 direct reference，然后同一 Registry 的 normal joint 路径。source-direct reference 不经 adapter/owner，是独立计量的完整第三份工作，不能当免费 baseline。原始 image.forward(trace=True) 与原 video initialize/predict/advance 均使用同一已绑定输入。原始图像结果先保存后才执行视频，后续失败不丢已产生结果。

第三份完整路径拆成 crash 与 fresh 两个独立 OS 子进程。crash 在 owner.complete_batch("capture-round-01", completions) 原方法真实返回后、JointForward 尚未收到返回值时，fsync CRASH_BOUNDARY/异常 context 后 os._exit(76)。数据库协调 round=2、progress=(2,2)，本地仍 round=1、pending 不为空；image 已终态且有真实重建，video 第一帧已经提交并待自己反馈。账本已 7 次 owner 操作。此进程没有正常 SOURCE_AFTER/ENTRY_RECEIPT，也不写外部 PT snapshot，不能要求它正常退出。

fresh 进程从同一个 SQLite 当前 bundle 恢复，两个 raw 文件实际不存在，三个成员 epoch 同事务从 0 到 1。恢复本身不加预算；再执行六个视频动作与 close，共 13 次 owner 操作。不得用诊断 PT 或父进程对象恢复，不重新初始化模型过程，不调用 planner/native，不读取 raw。模型权重可按原身份重新加载，权重载入不是神经调用。

恢复后重复读取两份已提交 outbox emission，须与恢复 history 相同且不别名；每个 ack 首次 True、重复 False。重放和 ack 不增加 NN/四轴余额，存储 reclaimed bytes 是实际序列化字节，不能与 logical output bytes 混同。外部交付 exactly-once 未证明。

三条完整物理路径合计 7518720 MAC、30 calls、1428 events、156864 新逻辑输出字节。raw_input 归一化 loader 合计六次（reference 两次、normal 两次、crash 两次），fresh 零次。另 full 派生验证两次 raw byte 读取、entry/transport 哈希读取及模型载入 I/O 均分别说明。

## 5. 固定比较与二十拒绝

原始模型与正常接口比较 image 两层四个状态分量、重建，以及 video 初态、最终态和四真实预测，固定 max_abs≤1e-6。normal 与 fresh 的完整模型 payload、真实 history、pending、Tensor dtype/shape/value 必须 bitwise 相同；管理 epoch 不入模型摘要。完整 controller 因计时 JSON 字符串不同只比较语义投影，不能声称 controller 原字节相同。恢复后缀实际 emission 与 normal 同 round 后缀 bitwise 相同，账本物理动作投影相同。

二十个负例已在执行前固定：required text、required speech、伪四输出要求、context digest、future frame 输入、灰度系数、同一输出时间谎称、Fashion 来源替换、class label 伪配对；duplicate setup、premature close、缺注册视图、错误 image support、错误 objective restore、四轴预算溢出；stale controller epoch、stale video epoch；terminal dispatch、repeat close、setup after close。均必须在模型调用/owner 变更前拒绝，每例实际记录 owner 摘要与余额/frontier、meter、raw 计数、adapter physical_calls、模型与协调状态摘要、RNG 前后；不以硬写零代替观察。

源视图重建 MSE、零神经复制误差、非对齐输出时间和域外来源全部保留；资格 pass 只表示来源、真实前向、共享预算与恢复合同，不表示内容质量优势或两个 decoder 语义一致。

## 6. 资源、失败与归档

科学环境固定 Torch2.9.1+cpu/cudaNone、1 CPU affinity、Torch1/interop1、逐进程 AS16GiB。内部 180 秒、完整科学树 240 秒、外 H 600 秒分开。H 请求 2GiB 单列；AS16GiB不是 aggregate 上限，实际 cgroup/进程树约束必须由当次运输观察报告，不能借旧 run 证据。每个 crash/resume 子进程最多60秒并受父 remaining；正常异常会终止已启动子进程并保存原 stdout/stderr，外层仍必须 owned subreaper/ECHILD 后才哈希和归档。

所有科学门预先固定，不因弱输出、异常或超时自动重跑、不换 capture、不调阈值。普通异常保存 bounded context、实际 meter/owner/history、已完成 raw 计数和最新已提交私有 payload；失败写入不得覆盖原异常。硬 kill 不能从未记录的调用推断零成本，也不免费重试 pending 操作。所有已有 PT、SQLite、raw、权重与逐像素输出只留私有；公共结果只含源码、哈希、数值摘要、原日志和安全资源/生命周期回执。

本阶段候选尚无实际 input manifest SHA、RUN、科学结果或模型执行许可。先独立 source review，随后 runtime 按根审做一次纯准备、冻结新身份、具体 transport 末审，再唯一执行。
