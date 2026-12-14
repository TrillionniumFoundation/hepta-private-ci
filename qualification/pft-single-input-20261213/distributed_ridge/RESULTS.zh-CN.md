# 真实两宿主列分片 ridge：执行结果与边界

## 已完成的结果

在同一份 R1 训练数据上，ROG 与 Mac 实际分算两片 Gram；Mac 的 Gram 通过 HeptaRuntime 文件通道传到 ROG。ROG 用两片求出 dual，实际传给 Mac，Mac 计算右片权重并回传。随后一个明确的新隔离 ROG 后续作业计算左片并完成中央比较。全部数据传输绑定文件字节哈希、数组维度/类型/哈希、共同目标、列范围与源码。

这个后续计算通过预先声明的 FP64 数值资格。它解决了固定特征、共同观察行、两个特征列片的 ridge 子问题。两次工程异常及原始 unknown 历史仍如实保留。

| 指标 | 真实分片结果 | 中央 static_head.direct |
|---|---:|---:|
| 相对真原始梯度残差 | 7.9095744360812e-12 | 6.747799853373703e-12 |
| ridge 目标值 | 6882.359420654002 | 6882.359420654002 |
| 相对目标差 | 0（当前 FP64 报告精度） | — |
| 相对权重差 | 4.55799123470341e-13 | 参考 |
| 最大绝对权重差 | 7.15946399387768e-14 | 参考 |
| 相对预测差 | 3.032684664005789e-12 | 参考 |
| 最大绝对预测差 | 1.517468789513643e-11 | 参考 |

FP32 转换后 23,552 个权重差分元素中有 1 个 bitwise 不同，最大绝对差 3.637978807091713e-12，相对差 1.3100481925941187e-12。FP32 权重的真残差分别为 6.585799789088399e-7 和 6.585775388084435e-7。这里报告的是 B 的 FP32 转换，未加载 parent 加权后的完整模型；预声明的 1e-8 残差门针对 FP64 求解，不针对 FP32 转换。

## 固定问题与来源

- hepta-private-ci@eb2b6f88976e225af4990f8b0408251a4d9d27e3 的 R1 fresh_training.npz，862,163 字节，SHA256 7d4ea6b231b9a4e231609d6de5c98d31232913ea186f2c5d6d2860f729968b82。
- hepta-private-ci@f43565c98ac0a56221043e04374deb23c16ed5a6 的 static_head.py，SHA256 b8104668f5f5c6efa4e47fcc217e9a44586136bc1fd0a578379998bbe56a922a，原件 4,965 字节。
- rank=0、rho=0.001；n=268、d=512、q=46。244 个正训练前缀加 24 个负锚点，46 个输出类别。没有读取 calibration 或 test。
- 最终共同 alpha=195.4036621435979，binary64 hex=0x1.86ceaccdf2c5cp+7。X/S/class 数组 SHA256 均见 canonical_problem.json。

目标为 1/2||XB-S||²_F + alpha/2||B||²_F。设 X=[X_left,X_right]，则 XXᵀ=X_left X_leftᵀ+X_right X_rightᵀ。每片返回未正则化 Gram，协调器只加一次 alpha I，求 A=(XXᵀ+alpha I)^(-1)S，再由各宿主返回 B_k=X_kᵀA。alpha>0 使本问题唯一，但这是加了正则项后的优化解，不是原 LLM 真实权重的唯一恢复证明。

## 真实执行身份

| 阶段 | 宿主 | 原始运行身份 | 最后核验状态 |
|---|---|---|---|
| 初次源码落盘 | ROG | 1a27332dab5-10ced-16cdc | failed/1，/tmp 的 EDQUOT；尚未算 Gram |
| 左片 Gram | ROG | 1a27334717b-10ced-16d00 | succeeded/0，使用独立 /dev/shm 目录 |
| 右片 Gram | Mac | 1a27332e875-10ced-16ce0 | succeeded/0 |
| 共同 dual | ROG | 1a2733e8307-10ced-16dab | succeeded/0 |
| 原始左片恢复 | ROG | 1a27341b089-10ced-16ddf | 原历史 unknown；后续启动已 fence |
| 右片恢复 | Mac | 1a27346658d-10ced-16e24 | succeeded/0 |
| 明确的独立后续左片恢复及中央比较 | ROG | 1a2734f1a37-10ced-16edc | succeeded/0 |

这两个 operator hosts 由同一管理体系配置。没有独立运营者或硬件可信证明，也没有证明数据保密的联邦学习。

## 保留的工程修正

第一项修正是跨平台 alpha 归约。两个宿主的 X/S/classes 字节一致，但 ROG 的 alpha 为 0x1.86ceaccdf2c5cp+7，Mac 为 0x1.86ceaccdf2c5dp+7，差 1 ULP。原严格门在 dual 之前拒绝继续，记录于 initial_strict_rejection.json。两片 Gram 不依赖 alpha，因此保留原字节复用，不重算。PROTOCOL_ADDENDUM.md 明确了在观察该差异后采用 ROG alpha 的工程修正。canonical_adapter.py 只规范共同 alpha 与元数据检验，保留非 alpha 字段的严格绑定；dual 和两片 B 均绑定同一规范目标。原协议不是无改动首次通过。

第二项修正是未知启动。原左片恢复返回 launch_unknown；原管理目录与预期收据的只读查询失败，没有据此认定未执行。Root 明确授权后，只针对原 ID 和原 digest 调用了一次 process_retire_unobserved。返回 future_original_launch_fenced=true、retirement_publication_confirmed=true，原远端 fence SHA256 为 a160b27a9efc9c492c8dc9b958c6c97b4ac5a4c536a177bdb0d4002fa4ca7da3。

fence_result.json 保留 historical_execution_outcome=unknown、current_process_quiescence_verified=false、business_effects_reverted=false。原请求不得重放。新的独立后续目录只复制已经成功阶段的白名单输入和真实 Mac 返回值，没有读取、覆盖或接受原未知恢复输出。PROTOCOL_FOLLOWUP.md 与 followup_controller.py 记录这一过程。新的数值资格不能把原历史改成成功，原未知任务可能产生的额外 CPU 成本仍未知。

## 计算、传输与时间

ROG 为 x86_64/Linux，Python 3.14.4、NumPy 2.3.5；Mac 为 arm64/Darwin，Python 3.9.6、NumPy 2.0.2。设置了 BLAS/OpenMP 单线程环境变量；threadpoolctl 未能观测实际线程池，因此只报告“请求单线程”。

| 观察到的内核 | 时间 |
|---|---:|
| ROG 左 Gram | 0.382404 ms |
| Mac 右 Gram | 1.782875 ms |
| ROG Gram 合并与加正则项 | 0.043992 ms |
| ROG Cholesky 与 dual 求解 | 1.375083 ms |
| Mac 右 B 恢复 | 3.248500 ms |
| 新独立后续 ROG 左 B 恢复 | 0.100739 ms |
| ROG 中央 direct 比较 | 1.855616 ms |

这是一次冷运行，不能据此建立速度优势。真实数据通信为 Mac→ROG Gram 574,720 字节、ROG→Mac dual 98,752 字节、Mac→ROG B 94,336 字节，共 767,808 字节。含收据与 JSON/base64 包装的已记录中继上传 payload 共 858,104 字节，不含工具传输 framing、启动源码、证据取回或最初两个 NPZ 下载。两个 NPZ 初始化下载合计 1,724,326 字节；对应记录分别约 5.21 s 和 73.30 s。

第一份 Gram 启动创建时间到独立后续终态时间戳差为 1,853.852 s，包含连接问题、控制器编排、原件取回、协议修正、人工/代理间隙和失败处理，不能称为训练内核耗时或网络 RTT。transport.json 仅统计实际捕获到的 RPC；并非每一次预检/只读观察都完整计时。记录到的 RPC 延迟之和也不等于墙钟，因为早期调用曾并行。原未知执行的额外成本不能补成零。

## 正确性检查的范围

中央比较使用完整真梯度 Xᵀ(XB-S)+alpha B，没有只看递推残差。分别记录目标值、参数差、预测差和 46 个输出的相对残差。重复片、缺片、错误 run/source/target/column 和重复正则项七个逻辑变异都被拒绝。它们是对真实收据副本的逻辑变异，不是另外七次宿主故障实验。

Mac 在 Gram 和 B 的 matmul 发出 divide-by-zero/overflow/invalid warning；原 stderr 保存于 mac_runtime_warnings.json。实际数组的有限性检查和聚合后的完整真残差通过。不能删除这些 warning，也不能仅凭 finite 宣称每一个浮点操作已经形式验证。

核心 30 件原件已打包在 archive_metadata.json 所指向的 ROG 路径，2,512,032 字节，SHA256 b705bb813a6e6424b261566d2bf776df29c418e418b35ed9996e30cb764bc6d7。全部 30 件核心原件现已取回：29 个清单文件逐件核对 SHA256，加上清单本身的固定 SHA256。随后以独立的 512×512 原始方程求解作重构，未调用远端 268×268 dual 求解函数。独立原始方程解的真残差为 1.9969553638295676e-14，实际分片解与其相对权重差为 9.720246919514887e-12；预声明数值资格再次通过。1 个 FP32 位差也已独立复核。详见 independent_verification.json 与 verify_artifacts.py；没有把本地重构数组替代任何远端原件。

## 对研究主目标的贡献

本实验补上了共同观察行下跨两台实际机器的固定特征 ridge 训练证据，并暴露出必须广播精确规范标量、处理未知启动、保留原件身份的工程要求。它没有证明全层非线性 LLM 的端到端去中心化训练效率、独立运营者协作、隐私、任意多节点可扩展性或最终语言任务收益。两台机器都持有完整训练 NPZ；当前分片只限制计算的特征列。输入还包含原模型真实前向采集的 hidden states 与 parent gaps，观察条件比仅有初始 input 和最终 output 更强。它不能作为仅靠端点观测即可恢复全权重的证据。

FBSDE/PFT 反演的可识别性、Hepta Neuron 非光滑轨迹、完整训练目标及全层参数 gauge，仍需各自的理论和实验门。这里的凸 ridge 解不能替代那些门。

