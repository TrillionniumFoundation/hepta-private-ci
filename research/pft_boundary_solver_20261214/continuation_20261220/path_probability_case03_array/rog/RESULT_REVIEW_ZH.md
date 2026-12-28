# case_03 总路径概率约束：Colab 规划失败与 ROG 单次结果

本次完成了一次固定矩阵、单 CPU 的科学运行；**进程完成，求解器拒绝候选，scientific_success=false**。保留原阈值、原求解器和失败结果，没有调参重试，没有模型安装。

## 预先固定的任务

- 同一份 COORDINATOR_INPUTS.npz，来自已发布提交 b12e9b095e5771634c8f8bd7c1760d0710b72b40，文件 SHA256 为 200f628fda3a9de5726c4510946817bac447176246220535aecff3d50868a97c。
- H 为 33×128，P 为 16×128，Z 为 33×50,304，可写输出为 28 个；两个方法使用完全相同的 H/P/Z/targets/writable 字节。
- rho=0.95，Q=I；不增加概率缓冲或数值可行性容忍。
- 原 floor solver SHA256 为 22c3bd99789fe503bb687e6a42cecd43c1cb499cef6b2be5d0867bd527ceca57。算法参数未变。
- 这是单独登记的 case_03 矩阵诊断，不是原三案例真实模型协议。旧数据已暴露，不能用来声称泛化。

## 计算路径和资源

先执行正式 Colab plan。此时三个账户均返回 AUTH_KEYRING_LOCKED；原请求 inspect 为 REQUEST_NOT_FOUND，因此云运行时分配数和云科学作业数均为 0。Kaggle 新鲜检查仍为 HTTP_ERROR。CLOUD_ATTEMPT.json 保留了脱敏后的原始原因，没有绕过访问控制，也没有循环刷新账户。

按根线程授权转为独立 ROG 任务。ROG protocol 为 pft-rog-path-floor-case03-array-20261220-aa905-v1，SOURCE_FREEZE.json 的 SHA256 为 2beb008ba68fdc5cc43ca22ba98729559143814039efd205f40dcf01049e4560。在派发前冻结代码、输入、依赖和资源元数据。沿用原 solver、基线与原坐标 dual 源码，runner 只更改 provider/schema/协议输出文件名；没有改变数学候选或门限。

运行固定到 CPU 31，nice=15，BLAS 为 1 线程，地址空间上限 2 GiB；软停止 540 秒，CPU 550/560 秒，外部超时 600 秒。threadpoolctl 3.6.0 只解压到任务独有 deps 目录，官方 PyPI wheel SHA256 为 43a0b8fd5a2928500110039e43a5eed8480b918967083ea48dc3ab9f13c4a7fb，未改系统环境。

观察到的运行环境：Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3、OpenBLAS 0.3.32。原 HeptaRuntime 作业 1a296448698-d253-18d9 为 succeeded，exit 0，无 timeout、无自动重试。这只表示受控进程正常完成，科学接受状态单独保留为 false。

## 原始结果

| 量 | 同问题等 q 基线 | 冻结 floor 求解器内部点 |
|---|---:|---:|
| 完整词表路径概率 F64 | 0.9500000000000014 | 0.9500000005131326 |
| 完整路径 NLL | 0.05129329438754905 | 0.05129329384741094 |
| 参数更新能量 ½||U||² | 1.9520133506409805 | 0.6415384170123769 |
| max abs(PU) | 8.952865640217837e-15 | 3.820948461066438e-15 |
| 已保存、可独立复查的 U | 有 | 无，冻结 API 在拒绝时返回 None |
| 接受状态 | 严格 F64 可行基线 | final_original_coordinate_gates_rejected |

父模型在同一固定 Z 上的整条路径概率为 6.477609455617026e-58。基线 q=exp(log(.95)/33)=0.9984468651101199，边界相对残差为 2.0147137904973283e-15；严格浮点比较实际通过，未加 epsilon。

拒绝原因是原切空间驻点残差。实际值为 1.2088453684407733e-7，登记上限为 1e-7×max(1,sqrt(2E))=1.1327298151036519e-7，超过约 6.72%。其余原始标量门限，包括路径 NLL、保护、能量恒等式、范围恒等式和对偶间隙，均满足登记条件。普通 F64 对偶间隙记录为 1.4932148850732574e-9，但这不能覆盖额外的驻点门限。

内部点与基线的能量比约 0.32865，是**被拒内部点的诊断数值**，不能写成已接受的能量改善、可部署参数更新或严格最优性证明。原 API 丢弃了被拒的 U，因而本次没有执行新 original_space_dual 诊断，也没有进行真实模型/F32 安装验证。NUMERICAL_GATE_AUDIT.json 明确区分“根据保留标量重算门限”和“独立数组验证”。

## 成本与边界

整个受控进程耗时 2.60299614793621 秒，CPU 时间 2.503567941 秒，峰值 RSS 199,572 KiB；floor 调用内部耗时 1.5745716588571668 秒。一次顶层 floor 调用内有 55 次内部求解、1,354 次 L-BFGS 目标/梯度求值、887 次迭代、3 次 bracket 和 52 次 bisection；没有内部预算耗尽，最终乘子浮点区间耗尽。网络前向和网络反向均为 0，但矩阵梯度迭代不是零计算或闭式解。

这些是单次、单平台的观察时间，不能推出相对训练提速。此次研究没有关闭一般大模型权重识别、所有 blocker、完整去中心化训练、真实模型保护失败或 20 小时连续执行要求。当前可具体定位的数值缺口是：在原门限下，求解器的原坐标驻点精度尚未通过；同时拒绝候选缺少可独立复算的数组证据。

## 文件和复现

RUN_PROTOCOL.json、SOURCE_FREEZE.json、execute_fallback.py、run/case03_array_runner.py 记录运行定义。算法源码分别由冻结清单指定摘要；数据从 input_origin_url 下载并校验摘要后置于任务父目录的 COORDINATOR_INPUTS.npz。deps 内容来自上述固定 wheel，精确文件摘要在 SOURCE_FREEZE.json 中。

run/RESULTS.json、run/FLOOR_SOLVER.json、run/PROPOSALS.npz、run/PROGRESS.jsonl、run/STARTED.json 为原始科学产物。EXECUTION_RECEIPT.json 是外层代码对资源、绑定和产物的检查；HEPTA_RUNTIME_RECEIPT.json 是独立读取原 host/job 得到的脱敏进程终态。所有源码与输入终检均通过。已存在执行 claim 的任务禁止重放；复查产物不需要再运行求解器。
