# ROG CPU 六次完整前向：独立数值 epoch 与三个准备阶段

当前是待源审的完整 CPU 封套，尚未导入 Torch、安装目标依赖或运行模型。六次严格指当前同一个 checkpoint 的三条原输入索引 0、15、31 各重复两次，不是父子模型各一次。新 WATCH226 只保留既有评价角色，本事件不读它。

## 真实来源和前置失败

只读现场核到 Python3.14.4、现成 Torch2.15.0+cpu 与 NumPy2.3.5。Torch 来自已经完成的另一 SCAN 事件声明的确切安装路径；没有重跑 SCAN，也不以该任务的成功替代本模型资格。原两次 Pocket 封套失败、Colab keyring 拒绝与 Kaggle HTTP_ERROR 计划拒绝均保持。

公开资产下载 H1a29d945cbf-d253-9f3b 在原 180 秒 alarm 处失败，durable exit1，不是 UNKNOWN。原输出表明完成25个对象共689,207,395 B，包含全部5个基座文件；第26个 regex 已记录 GET attempt，body0。CPU .989608198秒，墙钟180.004663秒。完整原结果 c750d8ca…12971 和原 stdout/stderr 留存。不得把它写成37件成功或据此安装。

独立缺件草案先对这25个完成对象作稳定FD/全SHA核验，再仅取剩12个固定wheel，共25,444,744 B；不重复643,835,514 B主模型，不修改原事件状态。新的37项闭包索引明确旧25/新12来源。轮子族、版本、SHA、默认TLS验证均不变。失败后不自动切换版本、账号、key或延长预算。

## 分阶段动作和开销

| 阶段 | 实际动作 | 独立预算与门 |
|---|---|---|
| 原公开下载，已失败 | 37个固定对象请求轴；实际26次对象尝试、5次redirect、25完整 | 30/31 CPU秒，256MiB AS，180秒alarm/200秒H，H单核384MiB；原始失败保留 |
| 缺12件，待审批 | 25旧完整文件689,207,395 B重新全字校验；12固定wheel GET25,444,744 B | 同30/31 CPU、256MiB AS、180/200秒；0安装/包导入/模型；请求数另列redirect |
| 隔离安装，待实际完整闭包 | 32wheel全SHA、每RECORD/路径/CRC；create-only私有site；只导入已验packaging25.0工具核标签、Python约束和依赖 | 30/31 CPU秒，384MiB AS，45秒alarm/55秒H；32MiB单文件，展开预收费256MiB/20,000文件；metadata每文件8MiB。目录数量在mkdir后验收，不声称写前硬目录帽 |
| 私有小输入运输，待审批 | 10个固定文件，含原五个私有输入、CPU source pack、三控制源、协议 | 3/4 CPU秒、128MiB AS，8秒alarm/12秒H；压缩384KiB、解包1.5MiB、实际输入≤1MiB；0目标导入 |
| 真正科学一次，待最终审 | 从同SHA公开base严格加载F32模型，恢复原9988B adapter；3×2完整encoder/scorer/ACT | 240/241进程CPU秒、8GiB AS、180秒alarm/210秒H；实际H cgroup2CPU/6GiB必须在Torch前观测；新ROG宿主8GiB余量、自己5GiB余量与有界ancestor核验 |

安装的“0 native”仅指不导入所下载的 wheel native extension、Torch 或模型；CPython和packaging标签检测使用的标准库本机辅助不是零原生指令。所有准备成本属于总研究开销，不藏到科学事件之外。安装成功也不证明 Transformers/native ABI 实际能够完成完整模型调用。

## 原模型、数据与最小移植

复用原 SOURCE_PACK 中 `laya_cell/model.py` 的已有 `enforce_gpu=False` 路径，`local_files_only=True`、`trust_remote_code=False`、严格 state_dict 复制。这个 CPU 分支先建立全F32模型再复制checkpoint，没有GPU `assign=True` 优化。全321M模型、暂存checkpoint及后续激活都受实际6GiB cgroup约束；16MiB哈希分块绝不是模型RSS上界。

18个源文件中模型结构和Laya代码16个保持原字，仅 `capture_saved_inputs.py` 两个device改CPU、移除CUDA同步，和科学入口更换平台/资源接线。原五个输入tensor原字构造，不重新tokenize，不替换为尾部缓存。七个历史参考通道和两个新观察（encoder CLS+markers、layernorm前markers）全保留，每次93,264 B，六次559,584 B。

实际RowLoRA仍走 `base(x)+B(Ax)` 原未合并调用；W1/W3/ACT参数不编辑。构造器与结束 `assert_frozen` 分别扫描完整冻结F32参数，初始化、严格加载、全部基座哈希、两次overlay全文件哈希、两次adapter字快照及六个额外7类softmax均计入事件。源码只记录模型API调用轴，不虚构每个内部kernel数量。

CPU数值设为原已观察Torch公开接口的IEEE F32、oneDNN matmul/conv/rnn IEEE、CPU autocast关闭、denormal flush关闭、2 intraop/1 interop。库默认的其它状态记录为实际profile；不以Torch版本相近宣称旧ROCm逐字等价。公开encoder config未显式声明reference_compile，保持原配置与库默认；本封套禁止Python级网络和新子进程，若真实程序需要额外compiler进程就失败保留，不暗改config或算法绕过。

## 准入与终末结论

新ROG门独立于Pocket原PSI/内存门，没有降低或重派Pocket守卫。CPU控制器要求实际own cgroup `memory.max=6GiB`、`cpu.max=2CPU`，而不是相信H请求字段；观察ancestor headroom与宿主MemAvailable只是当前快照，不是预留。AS8GiB是本进程虚拟地址限制，和6GiB实际cgroup内存不是同一个指标。

Python spawn/network audit不是防御任意原生代码的安全沙箱；真实cgroup限额仍是内存与CPU速率边界。父进程CPU含其线程，RUSAGE_CHILDREN与cgroup usage另报。缓存2MiB/256文件/128目录为终末有界库存，不是预先硬磁盘配额。源码仅终止自己的单次进程，不删除生产、他人目录或旧失败。

成功必须同时满足原H durable exit0、完整日志、科学报告science_completed、严格6次调用、九通道CPU重复全字一致且有限、全部adapter原字不变、完整冻结base哈希不变、overlay前后全字不变及终末资源门。科学入口正常return本身不算成功。原ROCm历史比较始终给出，但仅为平台差异诊断；INPUT_PLAN里原历史比较文字作为原证据未改，新协议明确资格只取CPU内部重复。不推断准确率提高、部署通过或经济NDU为正。

这是建立真实完整模型可复现观察的基线。完成后才有依据准备少量上游机制干预；本次没有选项置换、数值扰动、拟合、训练、后验标签选择或新world。
