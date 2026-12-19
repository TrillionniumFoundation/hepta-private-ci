# 修复 I1–I5 夹具目录冲突后的一次验证

## 来自真实原件的原因

原run50141019854 integration_gate/stderr.txt（Git blob c7fe9bfd6b3429f791846fcb7c6e2d85d28e234f）记录FileExistsError。
wrapper_checks先建立root/success，real_phase_checks随后重复建立同名目录。恢复run50151721572已完整取得该803B原stderr。
原failure及缺失verification保持；原scope20、旧T1–T8和科学任务均不重跑。

## 唯一行为修复

verify_priority_integration.py的real_phase_checks把folder由root/mode改为root/("phase_" + mode)。
mode仍为success/stdout_overflow/stderr_overflow；原I1–I5断言、7个wrapper case、3个短stdlib子进程、3个模拟进程边界保持。
run_priority_integration_bounded.py只刷新上述verifier的size/SHA256。

## 执行身份和资源

由新RUN_PRIORITY_INTEGRATION_FIX_20261217.json一次push触发新workflow，attempt必须1，源码checkout必须等于event commit。
固定CPython3.12.16、Ubuntu24.04、隔离-I -B。没有numpy/torch安装、模型、RNG、训练或provider操作。
原bounded gate仍CPU5/6秒、AS268435456B、单CPU、whole10秒及cleanup2秒，超时不能延长。
外层集成包装30秒用于源核对、原gate及receipt；不增加10秒gate窗口。
新phase仅preflight/format/integration/inventory；格式检查运行实际just1.51.0 fmt --base，format phase90秒。
全输出8MiB保留预算，逐phase stdout/stderr各256KiB；该字节预算不是磁盘硬quota。

## 源与发表

新manifest固定15件源及大小/SHA256/Git blob，运行前后及staging逐件核。
preflight编译全部固定.py，保存manifest和source；格式运行后要求git diff --exit-code。
原bounded runner的全部stdout/stderr/receipt/verification以及wrapper回执保存；失败也保留。
inventory在日志转述4件关键输出，逐件标明bytes/hash、是否完整，超64KiB仅显示前缀，完整件留artifact。
新通过只归属新source/newrun，不追认原run通过；实际结果尚未发生。

## 与全模态研究的关系

这里关闭的是生成制品与进程收尾接口的已定位工程故障。它不会改变原teacher的负结果、自然媒体缺少实际forward或全局NDU最优性尚待证明的状态。
