# 持久的 stdlib 零点方向执行 v2

本版本只执行一次已保存 rank8 full-training-refit 候选的训练零点方向；不运行模型、tanh、拟合、SVD、NDU 逆根，不写权重。原两数学核、七件输入的全部SHA与2,803,169B总长度、INPUT_BINDINGS、有效mask及目标不变。主支持固定[-4,0]；窄支持仅条件数学报告，实际资格关闭。

## 与旧执行的区分

旧27f80996已返回exit1、quiescent_postcheck、functional_completion=false、complete_tree_quiescent=true。旧/tmp结果目录丢失，失败原因及数学工数未知；原once、源码、PLAN与工具终态已私存。新解析错误不能追认成取回的旧错误。

新请求为 ndu-zerohead-rank8-288d085a-stdlib-local-v2；使用独立源、输出、预检目录与once，不重放旧请求。

## 解释器与真实解析

使用实际观察的Python3.12.16及PLAN中的解释器完整SHA。原Python3.12.3/Torch2.9.1+cpu/NumPy2.3.5仍是既有HIDDEN/CANDIDATE的生成来源，本轮不导入它们或重生成缓存。

PCM修复只改元数据哈希对象：pcm_prefix_sha256覆盖补零后的完整4096样本/8192B，valid_samples另作MSE mask。原冻结model_data.py与prepare_train_batch4.py证明该含义；实际64整块全匹配、截短仅20行匹配、全部补零为0。新33项合成控制包含截短哈希拒绝例。数据和数学核未改。

正式preflight实际调用load_train，检查7文件、原14件manifest、22参数身份、64来源行/长度、padding、NPY格式/FP64/finite/hidden范围，并复读7文件。对10哨兵、3固定系数和270336输入字逐一核struct→as_integer_ratio与独立整数位解码及字往返，共270349字。±0以字往返区分。系数为F64(.1)、F64(1.02)、F64(.005)，不用1+rho构造a_H。此资格限这批具体字，不宣称普遍平台证明。

预检不消费科学once，也不导入数学核。run须带成功预检的外部SHA，重新核源/PLAN/解释器/7原件；不重复预检的字比较。科学内270336次字转比值单独计费。

## 资源

单核affinity、线程环境1；child真实UID/EUID非0、CapEff=0、NPROC=0、NO_NEW_PRIVS。科学alarm180s、CPU180/185s；整树210s、清理至多5s；外层235s TERM+5s KILL，总240s。每进程AS16GiB；父DATA soft512MiB/hard1GiB，子soft/hard1GiB；FSIZE32MiB。

整树RSS2GiB为目标50ms采样的非原子观察终止门，不是cgroup硬限；可超调、共享页可重复计数。affinity不是CPU quota。supervisor与child shim保持旧已审字节。只有内核ECHILD后才读科学结果、后核身份并归档；实际资源是否兑现必须看本次回执。

数学上限：270336字、262144有效坐标、16777216整数点积项、262144平方/目标项、64行、2支持报告、18二次点、16区间商、2步证书、4292心跳、160事件，每行16KiB。3179/6370 bit仅是局部logit分子/行平方和界，非全部Fraction上界。真实mask工数与attempted/completed原样记录。

## 证据与操作顺序

新源闭包、PLAN、preflight、actual根、once、首尾回执、事件、stderr及64对exact聚合放持久workspace独立路径。文件与关键目录项fsync，写入create-only。输入可从Library精确恢复到独立只读临时路径；路径丢失不能改变pin或重放once。

冻结后先保存完整私有源包到Library；再有界正式preflight并保存回执；根核freeze/PLAN/preflight后唯一run。run在fork前写持久once/RUN_STARTED并flush首条stdout。终末保存监督、RESULT、EXACT_TRAIN_RAY、stderr、前后身份及归档；stdout同时保留exit/quiescence/错误摘要。正常工具及时将原件保存Library，科学子进程不取得网络或账号权限。原先工具返回和Git/store另作恢复副本。

复制/传输、预检I/O与科学整数工数分开记，不能称免费。任何失败、超时或未定方向保留，不自动重跑科学。不为通过而改数据、系数、门槛或支持集。

## 云路由的真实状态

正常CPU evaluate观察到3个Colab ready且空闲（非分配保证），3个Kaggle401。空输入private600 plan明确拒绝PRIVATE600_EXPLICIT_PROFILE_AND_INPUTS_REQUIRED。独立public-ML无输入环境probe已正式plan并请求execute；原执行job正常status/read返回INVALID_ARGUMENT，错误可能来自工具接口，不能称Colab算力失败。probe终态与释放未确认，保留原request只读对账；没有传七件私有输入或启动方向数学。public probe不是private600资格。本地独立有界执行是根代理在观察路径不能确认实际profile时授权的备选。

## 解释边界

正训练方向/数学有限步不代表validation或泛化通过。旧validation/test已见，encoder训练覆盖原speaker；本轮不计算OOF方向。alpha=1就是已知未采用CANDIDATE，不是新模型，不重复回放。这里只资格已存F64字作为精确实数的经验目标；FP64缩放及实际decoder回放另需独立合同。
