# ROG v2：原训练集精确射线分析

本版本只分析两份实际 joint candidate 的单参数非降射线：原384训练行、每表征原354保护、原RMS加权预算4、原μ/符号/role/row_id（包括24220104/24220105）。原F32/F64 payload、父正零q、中心化及12对反对称结构不变。analyze/helper等数学段逐字相同，WORKER_SOURCE_DERIVATION.json逐段双SHA说明；早期区段还含新的execution_id常量，env_check/main仅改监督父链及运行时来源键。

0新候选物化、0原guard/C.score/head/forward/fit/optimizer、0暴露1536数据、0新seed/native/目标ELF/生产采用。端点不是收益或12门通过。后续proposal/质量评估需要另一个明确合同。

## 原字与主机

九个文件已在ROG原任务1a2cf947d53-17916-22b真实成功恢复，外部exit0，5 HTTP/1602672B原对象，9文件，fsync内23.039400933999787s，0数组解码。原RESTORED_INPUT_BINDINGS.json保留。新INPUT_BINDINGS只变路径，原九SHA完全不变。

ENVIRONMENT_BINDING来自原job1a2cf92edc6-17916-210真实sys.version/uname/3runtime文件/CPU0：Linux x86_64 little endian、Python3.14.4、NumPy distribution2.3.5，未import NumPy。旧LOCAL freeze0751a26c5237b7442a7a0d60ca21d090789122ebd99579b778a7492e04dfc6bd及draft review均保留，不提升为本次许可。

metadata-only checker逐字重读全部源/输入/runtime描述符，fsync包内文件，并compile()静态解析包内Python源码；不导入这些模块、NumPy/helper，不解码数组/训练JSONL。成功回执及真实外部exit0须由独立最终review绑定。

## 资源与监督

优先正常Colab/Kaggle的本次只读evaluate：Colab qiqian在10s观察限内未返回，资格UNKNOWN；Kaggle qiqian返回401/ready=false，refresh不确定性原样保留。0 plan/execute、账户轮换、安装、借用旧runtime。该有限观察不是对全部云资源的全称结论。

现有timeout确认为uutils0.10.0；9个明确GNU候选路径未发现，不声称全盘不存在。新Python owner不把uutils当GNU。主线程唯一科学dispatcher，必须以h_process_start(host=rog,timeout_seconds=32,cpu_quota_percent=100,memory_max_bytes=805306368)启动；保留精确请求及真实终态。这个外部监督覆盖Python启动，owner自身不能证明调用方已兑现，最终独审必须核工具原件。

owner从entry起30s成功、32s绝对清理，仅一次Popen，无第二个追加宽限；复用已审C1 observe/exited/cleanup_owned原字。child保持原25s墙钟/20CPU/512MiB AS/4MiB单文件/8MiB总输出、CPU0；owner为3CPU/128MiB AS/2MiB文件，fork前soft限与child所需hard限，fork后owner硬限收紧。AS总640MiB，外部MemoryMax768MiB含监督开销。BLAS/OMP/MKL/NUMEXPR明确单线程。

Popen注册时阻塞ALRM/TERM；worker核完整父argv/解释器/owner源，并验证自身PID=PGID=SID。先WNOWAIT保leader身份，再唯一killpg，再reap；每流日志64KiB在循环及reap后检查。失败也用同一32s截止；若不能证明reap，host_emergency_cleanup_required=true并拒绝关闭。宿主失联、内核不可中断时不伪造清理成功。

源/输入/许可/冻结/metadata前后原字不变，产物/终态fsync。终态文件先写completed而后超30s或外部exit非零，整体仍失败。最终接受须真实外部exit0、child0/reaped、完整身份及a0双通过；内部elapsed不冒充Python启动前耗时。

## 接受门和计账

a0是原half-F32的精确二倍；Gamma=99/(2^53−99)，Tiny=196/2^1074。每行c/A/q±及原weighted L1精确构造，helper仅调用两次。a0通过时，独立slack归约核对lower=a0、first=原canonical word和upper；实数宽度正不保证有更大F32。

两条original_a_pass必须均为bool true。worker可保留completed_parameter_analysis及false统计，但outer必须失败并分类SOURCE_OR_CONSTRUCTION_DISCREPANCY；不能将EMPTY解释成原真实射线无解，更不能给后续proposal资格。

完整成功固定计数见原数学协议/源码：384训练行，9216 q/18432特征F64 Fraction，384字段F32 Fraction，96 RMS/708 margin，708保护，c/A各32568项，helper各2，slack708/归约2。失败COUNTS只代表已完成批次下界；0不证明未解码任何批次前缀。NumPy/module/helper调用单列，导入内部RNG未仪器化。

SOURCE_FREEZE永远scientific_dispatch_authorized=false；ADMISSION_TEMPLATE永远false。实际metadata、最终独审、root独立许可三者原字SHA闭合后才可科学派发。原所有UNKNOWN/旧360s失败/质量拒绝不改；本次不执行任何额外实验。
