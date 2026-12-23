# 自然多模态初值过程：零更新 pilot 与实际模型律接线

自然输入 bank、Hepta 初值过程、四种实际媒体输出、完整梯度保存和独立原件审计已经贯通。一次 Colab pilot 在八个训练 context 上完成一遍 soft forward/VJP 和八棵完整输出树，零次优化器更新、零次 evaluation 语义读取；冻结版独立审计首次通过。实际八树到 typed model law 的后处理随后也首次通过。

这一结果同时明确了质量缺口：**保留的文本输出全部为空**。图像、声音和视频的较高分数来自规定的归一化重建指标。正式训练需要分别报告内容质量、输出深度、STOP 与费用，不能只凭正的 CE 宣布自然语义生成成功。

原始数值和范围见 [独立审计摘要](evidence/pilot_v2/INDEPENDENT_AUDIT_SUMMARY.json)、[执行回执](evidence/pilot_v2/CLOUD_EXECUTION_RECEIPT.json) 和 [实际模型律转换摘要](../ndu_natural_model_law_20261223/evidence/PILOT_ACTUAL_CONVERSION_SUMMARY.json)。完整自然原件、权重、向量及逐 context 结果继续私有保存。

## 1. 实际执行和独立检查

| 项目 | 实际结果 |
| --- | --- |
| 输入 | 既有真实 encoder bank 的八个训练 context；本 pilot 不再次运行 encoder |
| 模型 | phase_trainable：827,147 个 F32 参数，包含 827,123 个 base 和 24 个 phase body 参数 |
| 梯度 | 827,147 个完整 F32 梯度字、19 个块、3,308,588 字节 |
| 计算 | 一遍 soft forward/VJP、一次 clone/restore、八棵实际生成树 |
| 模型更新 | 零次优化器更新 |
| 输出律 | 72 条 policy 记录、584 个终端 atom、总模型质量单位 8,192 |
| 媒体 | 608 次逻辑 payload 引用、240 个不同的实际媒体对象 |
| 语义访问 | 72 次训练访问、72 个不同原文件；evaluation 访问为零 |
| 完整科学 ZIP | 12,136,303 字节、295 个成员、12,067,635 个成员原字节 |
| 执行终态 | 科学提交一次；原生 job 成功停止；收取后 router 为 COLLECTED；自有 runtime/kernel 释放一次 |

8,192 是精确枚举律的质量单位，并非独立观测数。原 bank 全部 295 个文件在语义读取前后均接受身份检查；完整文件哈希读取与 evaluation 语义读取是不同操作。

原 ZIP SHA256 为 `89201766a504d8f5c43201ea5ab3c1e26889b747660623c1f00fb4f92656a914`。执行前已公开的十一模块 reader 闭包为 `b86afcde5c42a76e519301ecbeb2fc80dcb0b43551a4390d65de9bd967e75665`。首次审计用时 2.673544600 秒，完整私有审计为 52,628 字节，SHA256 为 `d779ca77d079d1bfd5959fe65a3101500bb0c025f24b7fbda7a4c148b34fabf5`。[完整覆盖摘要](evidence/pilot_v2/INDEPENDENT_AUDIT_SUMMARY.json)

reader 独立检查实际媒体、有限联合律、CE 区间、全部参数与梯度的有限性和布局，以及输入、源码和运行记录的绑定。原程序报告的 autograd 指令执行、随机初始化、clone/restore 和计时没有由 reader 重演。保存完整原件和独立核对可重算部分，是两层不同证据。

## 2. 保留的初始质量

原固定协议采用 `G = sum(q)/8 + min(q)/2`、终端净值 `R = G - fee(depth)`，风险参数为 1。以下小数便于阅读；原精确有理数期望和 CE 端点均在审计摘要中保留。

| 八个训练 context 的完整律期望 | 数值 |
| --- | ---: |
| 联合质量 G | 0.35915455619031417 |
| 费用 | 0.260986328125 |
| 净值 R | 0.09816822806531415 |
| refinement 深度 | 1.47265625 |
| 文本质量 | 0 |
| 图像重建质量 | 0.937712812585035 |
| 声音重建质量 | 0.9997590700185994 |
| 视频重建质量 | 0.9357645669188788 |
| 文本字节数 | 0 |
| 空文本比例 | 1 |
| 无效文本比例 | 0 |
| Q32 终端净值 CE | 约 0.09667607503266681 |

空文本是合法 UTF-8，因此无效比例为零不能证明任务完成。其余三种指标衡量像素或 PCM 的归一化重建误差，不直接评价事件语义、跨模态一致性或用户请求完成度。上述结果全部保留，不能按是否有利删项。[精确质量、费用和区间](evidence/pilot_v2/INDEPENDENT_AUDIT_SUMMARY.json)

## 3. 实测开销

| 原执行记录的项目 | 秒 |
| --- | ---: |
| 完整 soft forward/VJP | 2.112098861 |
| 完整梯度写出 | 0.036321905 |
| clone/restore round trip | 0.929298690 |
| 八 context 实际输出树 batch | 8.470108256 |
| whole scientific 区间 | 26.060972177 |
| whole source 区间 | 26.377336588 |
| 最终 ZIP 分卷打包 | 0.288319773 |
| 原生子进程监督区间 | 27.683562517 |

每项只测一次。进程 CPU 累计为 20.786155 秒，RSS high-water 为 483,332,096 字节。CPU 来自报告时的 RUSAGE_SELF，没有入口基线相减。whole source 包含入口源码展开、导入、准入和末端身份检查，排除随后的最终 ZIP 打包及 provider 收取。原生子进程监督区间也不是第一条至最后一条模型指令的精确计时。[计时原件来源](evidence/pilot_v2/CLOUD_EXECUTION_RECEIPT.json)

实际环境采用单 CPU affinity、600 秒硬墙钟及 576 秒 cooperative profile。RLIMIT_AS、进程 CPU limit 和文件上限不等于 cgroup 资源预留。pilot 给出了正式任务的实测开销依据；四轮／七 batch 的正式任务仍以各自完整产物和实际终态验收。

## 4. 真实输出到完整 typed model law

转换器、driver、合成资格及 root 源审公开后，对同一原 ZIP 和同一通过审计只执行一次后处理，首次通过，driver 记录用时 0.272597246 秒。

| 完整后处理结果 | 数量 |
| --- | ---: |
| 原树与 typed law | 8 |
| 决策 occurrence | 72 |
| 条件动作律 | 360 |
| 条件联合分支 | 648 |
| 终端 occurrence | 584 |
| 公开 actor 历史组 | 64，覆盖全部 72 个决策 occurrence |
| 输出文件，含完整 manifest | 41 |
| 输出字节，含完整 manifest | 2,593,599 |

全部 law 保留原树字节、固定 actor 质量、条件创新律、输出缓存、Q32 净值及 checkpoint/source 身份。非终端 reward 为零，终端使用原 G-fee，避免再次扣费。每棵树仍为 1,024 模型质量单位，没有创建伪 iid 观察行。

这关闭了真实原件到完整类型接口的接线问题。生产 Rust 的经验计数 world-model 需要单独的模型律入口；跨 context 的可观测后验转移律也需另行构造。当前后处理没有运行 Bellman 数值 backup。定义与接口见 [模型律](../ndu_natural_model_law_20261223/ENUMERATED_LAW_ZH.md)、[driver](../ndu_natural_model_law_20261223/DRIVER_ZH.md) 和 [Rust 接口审阅](../ndu_natural_model_law_20261223/RUST_MODEL_LAW_SEAM_ZH.md)。

该首次实际结果已完整核对全部输出文件 SHA 和 manifest。随后源码复审指出 driver 在创建文件后的 I/O 故障，以及结果最终化失败两条路径上的保留契约仍需补强；旧闭包及此次成功原件保留，通用异常处理另行版本化修复。这个发现不改动自然科学源码、原八棵树或质量结果，也不把正常路径成功当作全部故障路径已资格。

## 5. 原件保留与正式比较

科学停止后，28 个声明产物和两份完整 provider 日志通过终态 gate，共 12,144,349 字节。原分卷、日志与完整 ZIP 在收取前留下两份持久完整副本，并做 fsync 和全 SHA 读回，之后才释放本任务资源。[收取回执](evidence/pilot_v2/COLLECTION_RECEIPT.json)

传输对同一未改动 ZIP 添加 XZ 无损外层，缩为 6,281,504 字节。接收端有界解压、校验原完整 SHA，再次读回验证；早先原 ZIP chunks 仍保留。这没有重新运行科学任务。[传输回执](evidence/pilot_v2/TRANSFER_RECEIPT.json)

完整 stderr 的一条 PyTorch validation warning 私有保留；公开副本仅替换一处私有 job 路径，保留警告正文。[变换记录](evidence/pilot_v2/PROVIDER_LOG_REDACTION.json) native artifact manifest 按已安装 runner 的准确序列化恢复，并核对远端完整字节数和 SHA；不将这种逐字节恢复称作直接 raw 下载。

三组正式候选的 29 个内嵌文件、21 个科学源和全部入口字节已经复原核对。三组共用 pilot 封存的 827,123 个 base 初值；两 phase 臂还共用完整 24 个 body 初值。四轮提案与七个实际 batch 均保持原协议，拒绝提案完整保留。唯一主比较是最终 trainable phase 减最终 fixed phase，其余五项是预设次比较。[三候选源审](evidence/ROOT_THREE_ARM_CANDIDATE_SOURCE_REVIEW.json)

全部正式请求在派发前共同公开冻结：[REQUEST_FREEZE.json](evidence/three_arm_request_freeze_v2/REQUEST_FREEZE.json)，公开提交为 `02e0ca60715cc62ff876eebc181cd3b85dbff970`。比较器直接绑定两份分别有 SHA 的原始 execute/native-status 回执，使用原数字 Unix 派发时间，不以 plan 创建时间替代。固定比较规则和实际回执接线见 [比较协议](comparison_v1/COMPARISON_PROTOCOL_ZH.md)。
