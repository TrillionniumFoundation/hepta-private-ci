# 原 image producer 的新环境单次算术观测

## 目标和身份

只补齐原 64 张 train 图像的可复核 image law 原件。原 e470 的 image 预测与 NumPy loss 未保存；本次不声称恢复历史内存。使用四份原文件（424,592 B）、原 22 image 参数及固定原 producer；只在新实测 Colab CPU 环境中执行一次 8×B8。没有训练、参数编辑、超参选择、speech 前向、validation/test Tensor 读取或 NDU 逆根。

实际环境资格来自 import-only 请求 ndu-image-law-import-probe-288d085a-20270102-v2：Python 3.13.18 / Torch 2.14.1+cpu / NumPy 2.4.6，探针原件 SHA256 9dbcd955ab87182c0f291d49760495f1e15feb1f8c5597903540829cc59f0034。新运行重新核同一 Python 完整版本、两库版本、11 顶层 RECORD 字节和 Torch build/CPU 配置。这些约束不等于对整个宿主或所有已安装文件作身份认证。

四输入是 INPUT_MANIFEST.json、image.config.json、image.pt、image.train.u8。原 manifest 固定 SHA c17e123ebb9951eeb019404fb664f20fda1a2b249a90a6d388ffe68f5b29013b；只选择 image train 行 0..63。完整 raw pins、原参数身份、原 source pins 与 probe 环境在 BINDINGS.json，运行前后均核。来源仍是固定旧模型，没有新标签或数据采集。

## 前向和两个算术 producer

保持原 training_data 的 uint8→float32→除以255→float64 顺序。使用未修改的 model_data.construct 与原 HCSNImage，原完整配置、step100、seed2953、22参数和原分组都由该函数核对；FP64 CPU eval，原 state 初始化 .5。source/audit 中保留原12份Python原件。

前向严格按 e470 collect：first=0,8,...,56，每次 model(x)；trace 默认 False。不会补跑 trace=True。每批只保存同一次输出，然后对该输出执行原 Torch terminal 的 `(out-target).square().reshape(8,-1).mean(1)`，按8批拼接64行。汇总同批输出为64×28×28后，执行原 NumPy顺序 `(prediction-target)**2`、`reshape(64,-1).mean(1)`。最后按原 NumPy算法形成 `-.25-loss` 的64个实际F64 atom词。

原历史 Torch 对照来自固定826554提交 EVENTS.000.jsonl 的 index112/第113行，原行5926B、SHA 99a6c049ca37ada9df443ef10fcaf1b4408a06b6bab4900d213ac6b603aa6afb；label=original_mean.update.0.first、split=train。历史 Predictor.forward 使用 trace=True，而 e470和本次使用trace=False；历史版本也不同。即使参数/输入相同，也不把历史行值差全部归因于 reduction，更不把旧Torch loss当成旧NumPy loss。

## 原数组和精确归约

私有保存9份NPY：target、prediction、Torch/NumPy各自residual、square、loss，以及NumPy atoms。六份64×28×28和三份64数组都是little-endian FP64，禁止pickle；每件有字节SHA、shape和dtype。保留完整数组，汇总数字不能替代它们。

两路各50,176个平方词直接以2^-1074公共分母解码成整数，各行784项精确加和后除以784。这得到“这些已保存F64平方项”的精确均值，可精确计算两种实际F64 mean的归约误差。只有残差词和平方词均相同时，结果才标记同一新预测下的纯归约比较。该证据不认证 elementwise平方对实数平方无误差，不证明历史前向相同，不使用未证明的gamma_n界。

额外精确解码64个新NumPy atom词，记录均值、二阶矩和方差。这些是64项均匀image子law的一二阶充分统计量；未来合成128项任务law时要显式处理image半质量，不能把这里的1/64直接当全局1/128。这里不求F或U的绝对值，不计算sqrt，也没有逆根。

## 工作上限与实际计费

| 操作 | 固定成功数量或上限 |
| --- | ---: |
| 原模型构建 | 1 |
| image模型批次/样本 | 8 / 64 |
| 原source声明dense MAC | 20,021,248 =64×312,832 |
| Torch和NumPy像素算术输入 | 各50,176项 |
| Torch/NumPy逐行mean | 各64行，行长784 |
| NumPy atom减法 | 64 |
| 原始NPY保存 | 9件、301,248个F64词 |
| residual/square/loss逐词比较 | 50,176 / 50,176 / 64 |
| 精确核词解码 | 100,608 |
| 精确像素整数加法 | 100,352 |
| 精确行sum/mean比较 | 128 / 128 |
| 历史Torch行比较 | 64 |
| atom整数平方/累加 | 64 / 128 |
| 反传、拟合、NDU root、参数更新 | 0 |

dense MAC是原已审架构的矩阵乘加报价按真实尝试批次扣记，不是硬件指令计数；非线性、scan、类型转换、序列化、压缩、环境导入和精确整数工作没有被称作免费，分别保留调用规模、显式核验读取字节和CPU/壁钟用量。解释器/native-loader内部I/O、整数/Fraction的GCD与底层指令未逐条计数，包含在整次资源用量中；报告只声明命名算法操作。失败保留attempted/completed及已持久部分。计算后才累加的计数（包括整数sum/square）是已结算完成量的下界；中断可能留下未结算工作，不从0计数推断它不存在。

## 资源、回执和停止

沿正式 private-ml-cpu600-as16g-art96m-v1 profile：单核、AS16GiB、单文件FSIZE4MiB、NOFILE64、CORE0，外层600秒。科学进程主动把CPU soft/hard从550/560降低到120/125秒，另设120秒Python alarm与阶段guard；不声称Python信号能立即中断任意C库。外层正式运行时仍提供600秒停止边界。BLAS/OpenMP/Torch线程固定1，CUDA禁用，所有模型Tensor必须CPU。

新profile允许探针实际UID/EUID0和capabilities；DATA/NPROC没有硬限制，不继承原非特权NPROC资格，不声称cgroup2GiB或整树RSS硬限。科学源码没有子进程启动接口，不更改owner、网络、账户或系统配置；记录真实resource usage与进程内存。所有配额差异写入原回执。

源码/请求各自独立冻结，RUN_ONCE.marker create-only；首回执、每批begin/end和末结果fsync。正常路由只派一次，失败不自动重试；收集并确认本次owned runtime停止/释放后，原件保全Library。标准private ZIP含完整已写数组与精确报告，最大4MiB，未完成时明确complete=false；公开结果不得将原数组私自发布。

正式cloud entry由已冻结bootstrap模板与源码payload确定性装配，payload的manifest/全部成员在导入科学入口前逐字验证。源码freeze不包含自身或最终嵌入文件，最终入口另外以router的code SHA绑定，避免自引用。bootstrap不再启动一层子进程；它运行在CPU600已经受限的科学child里。声明五项产物 RUN_STARTED.json、RESULT.json、EVENTS.jsonl、PRIVATE_ARRAYS.zip、BOOTSTRAP_RECEIPT.json；两个保留attestation名称由正式router自动添加，不由调用者重复声明。

纯标准库合成控制单独执行：31项、两个完整synthetic数组案例，0真实输入、0模型import/forward/root。其实际解释器与源SHA在 controls_actual_v1/RESULT.json；该控制不是新Colab模型前向资格，不冒充在3.13.18上再次做过同一控制。

## 失败条件与解读

源码/输入/历史引用或环境身份不符、非有限/越界输出、错误shape/dtype/device、参数/RNG变化、算术预算不符、资源超限、证据无法保全，均失败并保留阶段与实际partial work。Torch/NumPy或新旧Torch数值不相同本身不是失败；这是本次要测量的量，不设事后调宽的通过阈值。

即使实验全部完成，也只得到这64条固定开发数据上的新环境image law；不能推出全模态质量改进、跨speaker泛化、原NDU全局最优、真正Cell/global-solver接线或生产采用。
