# belief28 本地运输候选 V1

## 状态与来源
SOURCE ONLY。这是恢复本地执行入口后的新运输；尚无 ROOT 最终执行许可。
43 个资格原件沿已公开 f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc 的原字节。
原 Actions V1/V2、独立阻断及修订记录保持；没有创建 executable workflow 或 admission。
H 的 host_list/effective_config 两次只读均在 dispatch 前返回 audit unavailable；未知云容量不能写成无资源。
旧 metric 和所有 UNKNOWN 作业不动。本地实际执行最多一次，其他路线科学调用仍为零。

## 精确入口
LOCAL_INVOCATION_TEMPLATE_V1.json 给出唯一命令、cwd、Python 与 timeout 二进制身份。
未来 ROOT 必须另给 LOCAL_EXECUTION_AUTHORIZATION_V1.json 的实际字节和 SHA。
授权 schema、request、RUN bytes/SHA、原 caps 和 maximum_scientific_executions=1 由父子两层核验。
模板的 authorized=false 保持不可执行；本地 actual 根必须不存在，mkdir(exist_ok=False) 是单次标记。
外层主命令只运行 local_outer.py；local_guard.py 只能由该外层派生。
不执行任何 shell/provider/network 子命令；GNU timeout 是独立外部 120 秒停止门。

## 保留的科学与 metadata 合同
原 freeze_qualification.py、13 个科学/资格 Python 及全部历史原件不改。
首先只运行原 metadata freezer 一次，最大 wait10+cleanup5，实际四份输出逐字保留。
预计 SOURCE_FREEZE_V2.json 身份只作预声明，不是实际 author/AST 结果。
必须核实际43文件/25AST/1 update callsite和零候选调用、四文件链接及预计freeze相等才继续。
共享 metadata/interphase/science/cleanup 90 秒，科学内部60秒；时间分配沿已审 Actions V2。
原科学 stdout/stderr、111 正常文件、141 失败名字 union 以及失败/partial 都保留。
141 是合法名字集合，不是放宽128实际文件帽。
科学与四metadata的原始输出均不能由摘要重建。

## 三层预算
local_common 建立 CPU affinity1、AS soft/hard256MiB、FSIZE2MiB、CPU110/115。
Python固定当前3.12.16，完整解释器字节绑定；平台仅Linux，不主张旧ROG环境。
本地 guard 沿首个 outer monotonic clock 在108秒持久到期，flush/disarm后仍核期限。
外层 supervisor 等到首时钟112秒，原受审清理最多5秒；外层117秒alarm标记持久expired。
异常时仍尝试已拥有子树最后清理，最长至119秒；最终成功需总时间<120秒。
外部 GNU timeout --signal=KILL 120s 是最后停止门；它不替代原科学树ECHILD证明。
任何超时、信号、未知PID、未证明ECHILD的情况均不能判完整成功。
aggregate cgroup memory 未证明；不得把AS256MiB写成整树物理内存限额。
资源门建立前的Python标准库bootstrap不冒称已经受设置后的rlimit约束。

## 原件容量与收取
results/ 内正常125文件：111科学+8运输+4metadata+2metadata日志。
actual 根另保留 guard.stdout.log、guard.stderr.log、LOCAL_OUTER_RECEIPT.json，共正常128文件。
每原件<=2MiB，actual全树<=32MiB-128KiB；额外128KiB专门保留宿主工具两流的字节预算。
最终 actual 原件字节 + 实际宿主两流字节 <=32MiB；宿主两流必须另独立读回并测量。
128是actual交付树文件帽；后置审核报告/源代码属于来源材料，不用它们冒充原运行产物。
失败可增加文件或超过预算：保留原件并拒绝完整交付，不能删证据适配帽。
只在拥有子树ECHILD后读取/哈希科学、metadata、guard两流和全量目录。
原 RUN_RECEIPT、DELIVERY_MANIFEST、LOCAL_OUTER_RECEIPT 的 passed 都是写入时snapshot。
最终通过还须命令权威exit0、最后flush/disarm门、完整原字节读回和实际全部容量一致。
本地文件工具可直接逐件读回；无需把log mirror接入这次实际，也不要求新造ZIP。
未集成的ROOT日志镜像源保留作为已审备选，不宣称已在本次运行或已有完整日志原件。

## 首错与源码差分
completion_supervisor 用已独审修复版 acb21fda…，原8ab67保留在历史目录。
父/子close、清理、诊断的异常保存首primary对象和traceback，后错尽力记录。
local_driver 只修改route说明、外层计量字段和最终原件读回字段，不动科学控制流/阈值。
六份继承运行源逐字复制；原 actions_driver 仅为完整继承导入关系保留，不调用原 Actions main。
新 local_common/local_guard/local_outer 实现本地绑定和监督，实际调用 local_driver。
输送所有前后源身份，包括43科学原件、四metadata和10运输Py。
无运行时安装、无模型/Tensor/native/NDU根、无自然coverage或质量提升声明。
