# Residual15 本地有限路线 V2

## 范围与来源

科学输入为 final9 packet 419213b63e439cf95ffee4486fddf711d5de6447 的完整原字节。5活动源和4历史/修订源全部保留；活动3Python不改。固定15案例，4正例、11拒绝；按冻结分支共14次fit和5次probabilities，原2项Decimal80/128步标量参考保留。所有数值输入、lambda、容差、128更新/8回溯及科学60秒期限不改。

云端一次evaluate已返回三Colab响应无效/三Kaggle401，0plan/0execute。ROG一次NumPy元数据观察在C扩展导入前失败，failed/1、0候选；原环境不修复。当前唯一待授权科学请求为 ndu-residual15-local-ca8ebade3ce1-v1，跨这些路线最多一次科学执行。先前本地草稿因工作区丢失未冻结、未执行。此V2使用新的源目录；actual根尚未创建。旧UNKNOWN任务全部不动。

## 具体入口和资源

BUILD_RUN.py 仅stdlib元数据：原件SHA/AST、当前Python/NumPy二进制身份、空间/实际目录不存在。它不导入NumPy或任何候选，不执行freezer、fit或参考。SOURCE_FREEZE_V2.json绑定全部静态文件，RUN另绑定freeze；RUN自己的SHA由invocation与外部正授权绑定，无循环自哈希。

Python二进制和完整版本在实际BUILD读取后冻结；NumPy/BLAS版本来自已成功的本地导入观察，23二进制/配置/metadata文件在BUILD及执行前后逐字重核。运行限定CPU0、6个BLAS线程环境变量为1、每进程硬AS2GiB和每文件硬FSIZE2MiB。本地没有已证的任务专属cgroup，所以aggregate_owned_cgroup_memory_verified=false、bytes=null；本路线只声明每进程AS，不冒充整个进程树2GiB。最终授权必须明确 PER_PROCESS_AS_ONLY。

科学child由已审acb21fda... completion_supervisor导入路径管理。监督器源原字节10622B不变；actions_io原字节5833B/6385e03d...不变，新增transport_limits把总原件帽绑定16MiB/1024/单件2MiB。只允许当前固定子命令；RUN的child_argv_prefix后只追加当前RUN SHA，父PID/monotonic起点仅由父进程传入。

science_child在自身资源/源与父PID核验后，明确加入原source目录，以runpy执行原 qualify_residual_head.py --output <actual>/science。使用-I的bootstrap不是直接以-I运行依赖平级导入的原脚本。原脚本在NumPy导入前启动自己的60秒clock；包装器不提前导入它。原main返回后记录child退出元数据；任何异常保留最早primary。

## 期限、退出和失败

外层从启动第一个monotonic取值起计90秒；原child监督上限70秒。前置8秒内、child原入口前12秒内；外层84秒持久alarm，超时由父监督器捕获后尝试原5秒清理。所有最终写入、stdout flush与alarm disarm后仍检查90秒及持久expired标志。没有自动重试或超时扩容。

采用PR_SET_CHILD_SUBREAPER实读、waitpid的ECHILD、adopted descendants必须空。任何创建PID未知保持null。退出码0、原科学Q、SUPERVISION、TERMINAL_GATE和最终postflush门须共同成立；提前写出的terminal不能替代真正工具退出。失败中已有Q通过不自动算整体通过。

所有错误诊断、exists/条件检查和清理放在完整Failure.attempt回调中；诊断或close失败不覆盖primary。未取得ECHILD时不读取科学输出清单；保留已创建原件及未闭合状态，不推断零调用。

## 产物和容量

不把299纸面上界当作成功精确件数。result_checks从15个冻结case名、固定writer及各RESULT内连续step_000..128 identity行形成精确集合；保留两个SCALAR_REFERENCE和顶层QUALIFICATION/SECONDARY_ERRORS。仅JSON/JSONL/NPY原字节哈希，不反序列数组、不重算候选/参考。拟合work在completed事件时封存；概率推理的额外score/MAC在最终work中单独核对，不能误要求两时点work相等。

科学及包装原件的inclusive帽为16MiB/1024；单件2MiB。父进程在静止后为外层两流预留4MiB，并为manifest/terminal/失败原件预留256KiB；manifest最多128KiB，terminal与最后失败各32KiB。真正工具stdout/stderr在进程终止后按原字节加入最终收取，必须各不超过2MiB，且再次核inclusive原件总量。输出清单使用原Path组件顺序；集合、duplicates、bytes、SHA全部独立核验，不混用字符串排序。

OUTPUT_MANIFEST仅覆盖写入它之前的原件；其明确列出的自身/terminal/可选LAUNCH_FAILURE/外层流由终态收取补齐，不追改原manifest。没有删除失败或部分原件以满足容量。

最终原件只读收取、ZIP和Library属于之后的数据保留步骤，0科学；不纳入科学60秒。需分别报告原件、归档、静态源及工作树物理体量，不以16MiB原件帽冒充ZIP双份全树帽。完整公开仅合成案例及安全source/resource记录；连接器私有控制记录单独保留。

## 必须保留的边界

仅固定合成残差头资格；没有自然数据、模型加载、HCSN forward、特征梯度或重训。strict_real_error_bound / strict_real_optimality_gap / calibration_error_bound仍null，自然校准、质量收益及物理全成本没有新证明。发生任何失败只保留原件，不自动换路线或再次调用科学。
