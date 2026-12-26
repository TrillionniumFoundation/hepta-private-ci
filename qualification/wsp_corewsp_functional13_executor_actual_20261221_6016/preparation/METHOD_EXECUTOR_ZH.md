# 13参数合成门：新executor唯一执行合同

## 目标与真实来源

只验证训练实现，不训练真实任务。继承2→3→1固定fixture、13个中心差分、step7 Adam、train-only标准化/导出。scalar_reference13.py、qualify_thirteen.py、adam_dense_control.py、control_artifacts.py四件与已审Colab SOURCE_ONLY稿逐字相同；初值/容限/计数/失败规则未改。旧草案已Library保留且仍UNBOUND。

优先资源观察保留：Colab原plan拒绝，后inventory计数1而runtime空，无可绑定owner；Kaggle一次正常evaluate三账号HTTP_ERROR。另一线程随后观察到Colab可用并正使用，是分时不同观察，不改写先前事实。本请求不占其runtime，不绑定/释放旧UNKNOWN。

根授权的新executor元数据唯一观察已exit0：EXECUTOR_DEPENDENCIES.json13972B/a2181e76604660c1ff7ca493a929fd4ed876daa138a251be2ad993c10a87cff2。0科学import/RNG/训练/fixture/安装。实际Python3.12.16、NumPy2.3.5、threadpoolctl3.6.0，明确不同于旧Colab3.13.18/2.4.6。20选定镜像含metadata脚本共55154139B；功能门运行镜像按Python/base/runtime/random去重，metadata脚本另作来源核验。不是完整OS或真实训练依赖闭包。

metadata source/request/claim/exec原响应/RESULT全部pin；这些是本地原件，不伪装Colab attestation。旧官方三fixture复现身份不变。

## 固定科学数量

一次目标gradient forward/backward/BCE，4sigmoid-exp元素；1Adam step7/13坐标；1standardizer fit+1held application；1export+1首层matvec；2次两行目标forward。独立参考27次forward/loss/108行和13次Adam坐标。h=2^-20，梯度缩放容限1e-7，ReLU距离门2^-5，其他有限公式容限2^-40。全部实际F64词保留。

0train_fixed/完整训练/真实fixture/AUC/official build/目标RNG初始化或抽样/新候选/Fresh6。库导入可能创建内部随机状态，不将目标调用0扩大为库内部零构造；其成本照计。失败不换样本、容限、版本或预算。通过仍只是有限功能资格，不是普遍梯度证明，也不授权后继45000更新。

## 数值环境和显式缓存整合

新guard固定实际Python/NumPy/threadpoolctl及选定镜像全SHA，导入前后核；distribution RECORD/METADATA/WHEEL也绑定。线程变量预设1，保留普通threadpool_info前后两调用，核所有实际池单线程和NumPy BLAS原路径。libm FE_TONEAREST前后不改，不声称完整MXCSR/普遍BLAS误差证明。

当前3.6.0的_get_libc空缓存会用find_library，可能启动外进程。新进程先要求类缓存没有libc，然后用已pin libc绝对路径+RTLD_NOLOAD创建handle，放入ThreadpoolController._system_libraries['libc']；随后原threadpool_info照常运行，结束核同一handle。此举确实改变进程内libc发现路径，明确记账，不说调用路径未修改。安装源码不变，未预运行find_library、未暖启动子进程、不放松guard。

audithook/seccomp在NumPy导入前生效，禁止额外进程/线程创建及网络；写限本work，读含真正准备根/Python prefix/系统库，不含真实fixture。新模块以已核原字和真实origin载入，不走普通local import或pycache。0 denied是必需门。

## 父子封套与成本

新key=wsp601614-corewsp-adam-qual13-executor-20261221-v1，旧云key不重用。父层唯一Popen，child CPU5/6秒、AS512MiB、FSIZE4MiB、NOFILE64、CORE0、单affinity/nice15。独立父层15秒wall开始停止唯一进程组，最多1秒TERM宽限后KILL；entry另保留cooperative CPU5/wall15。父层自身CPU8/10、AS768MiB、FSIZE8MiB、NOFILE128、30秒alarm。child hard≤parent hard；父限制不是父子总CPU硬上限。

父层用原pid的wait4保存完整child rusage/退出状态；同时保存父层开始/收据前完整rusage及增量。采样边界明示，不把父等待wall当child CPU；父最终收据写入之后的小段开销仅在实际exec终态wall中，不能把采样称完整进程终值。source本身不调用目标，独立watchdog属于父层，不属于entry RESULT。

create-only根与claim阻止重放。Popen意图/返回/科学完成分开计，preexec/exec异常不自动等于目标已执行或零执行。未知仅原identity只读对账，禁止重投或另一场地。执行前要求至少16MiB空间。

## 原件与通过门

Artifacts沿v2 actual-prefix计数、正写入循环、poison和终态预留。入口通过需body全门、无错误、runtime after、源/来源未变、denied0、关闭及全字readback。父层还须child exit0、未超时、完整归档和输入收尾通过，方可scientific_completed=true。

OUTPUTS.zip存实际control/科学prefix、所有F64词、profile/journal/close/manifest与原SHA，不筛失败；ZIP≤4MiB，rawprefix≤3538944B/280件。PROCESS_RECEIPT另≤128KiB，避免递归自含。硬终止或磁盘故障可能阻止最终保全，届时保留未知与原字，不能造成功占位。

本准备需根完整审读源/实际输入/协议/入口/父层后唯一启动；当前科学调用0。真实三数据集的Parquet依赖缺口独立，合成门不使用也不替换其引擎。
