# 固定四维精确配置资格协议

## 状态与唯一入口

作者只进行源码、手工证明、AST/compile和文件元数据检查。求解器、独立核验器、对照、运行器和安装器均未被作者调用。全部actual值保持null；正文的有理数值是预定方程结论，不是实际结果。

固定key/root为`ndu-joint-allocation-exact-29c21622-v1`及
`/home/qian-qi/HeptaRuntimeTasks/ndu-joint-allocation-exact-29c21622-v1`。
完整source安装在`source_package`，唯一输出`first_exact_v1`，禁止覆盖。
正常执行仅为`/usr/bin/python3 -I -B -S source_package/source/run_once.py`
加精确`--root --source-sha --output`。正式请求由已冻`controls/BUILD_REQUEST.py`只写元数据生成，
或root逐字段采用delivery内同字最终请求；二者都不自动启动作业。

没有模型权重、packet、目标、在线随机源或外部数值输入。六个`cases.CASES`只从冻结源码加载。
source先全字核验，再导入experiment。当前真实模型实验、旧source、旧normal和判决均不改变。

## 固定矩阵

每案依次保存完整CASE.REQUEST、SOLVER_RETURN、BASELINES_RETURN、KKT_VERIFICATION_RETURN、
COMPARISON_VERIFICATION_RETURN，共六案×五件=30件。随后两个固定损坏见证各REQUEST/RETURN，共四件。
成功必须34条完整记录及其逐条fsync/全文读回ACK；不存在每个内部face各自durable的声明。
每个SOLVER_RETURN含全部162面及原线性输入、消元返回、拒绝原因、乘子或候选，不仅保存赢家。

固定调用为6次solve、972次face attempt、6次两对照、8次独立KKT（含两负例）、6次比较核验。
保存24条单行动线和6个均匀对照。六案的8+12个正布尔条件共120条都须成立；
两负例各有8条条件，恰一个预定条件必须为false，其余为true。最终额外两个“正确拒绝”门必须成立。
不能把负例中预期的false改成通过的最优见证。

案例顺序、方程、tie rule、对照定义、两负例、精度、位长、预算在第一次运行前固定。
若失败，不追加方向、不改方程、不增大cap，不更换key重试。任何后继修订必须保留此次完整前缀。

## 成功与负结果

成功同时要求：源码前后完整相同；34记录/972面等数量全匹配；全部正核验及两预期拒绝成立；
所有保存原件完整读回；完整输出ZIP逐成员CRC/EOF/SHA与原文件相同；archive/receipt成功。
`RESULT.json`表示数学部分的完整返回；最终运行成功以外层RECEIPT及root完整normal合取为准。
数学返回后源、存储或归档失败仍是运行失败，不能只取RESULT里的passed。

任意未满足条件立即停止后续案。普通异常保存已完成case与当前face前缀；如记录失败，保留原异常及链式保存异常。
硬截止、CPU、磁盘或进程终止只保证之前已同步原件，不承诺截止后补完ZIP/receipt。
无后台线程、无子进程、无sleep、无网络、无自动重试、无模型/codec/native/区间核调用。

## 有限资源

工作45秒；关闭上限15秒，同一个绝对D=min(entry+60, work_end+15)；正式normal90秒。
工作timer超时先武装不可捕获的关闭timer，再抛异常；随后每次guard沿用同一个D。
正常stdout完整flush后直接os._exit；到D直接os._exit(124)，不能通过异常unwind在截止后继续重归档。
CPU soft45/hard55秒、AS256MiB、单文件FSIZE34MiB。取消先武装同一有限关闭；signal/CPU终止的前缀语义不变。
单记录4MiB、run累计32MiB/64件、归档34MiB；外部报告与receipt各最多4MiB；启动前要求free96MiB。
source最多64文件/单件1MiB/累计2MiB。按本固定成功路径，输出ZIP42成员；不是模型科学归档。

每solve算术cap100000，每baseline/KKT/comparison调用10000，总800000；每次运算前后均核类型/位长。
输入分子分母≤256bit，中间结果≤4096bit；Fraction内部gcd/整数指令不冒充已计数的有理运算。
线性系统至多5维，每case最多162个面，没有无界active-set迭代或容差收敛。
更多体积/复杂度推导见`STATIC_RESOURCE_ZH.md`。硬限制是失败门，不保证任意主机都完成。

## 安装与root接续

delivery/INSTALL_SOURCE.py是真实完整脚本，正式stdin是完整SOURCE_PACKET.json。
新root下create-only写入每个原件，全字读回与AST/compile；60工作+15关闭/75总、normal90秒、AS256MiB。
不导入求解器或调用资格。完整源ZIP与包内MF相互闭合，源外请求绑定最终MF，避免自引用SHA循环。

root审阅源及独立peer后完成源安装，核实际安装normal及结果，然后运行元数据builder，
检查最终请求并只启动一次资格。没有作者自动填真的root review或未经提供的实际结果。
最终报告六个方程精确目标、两个gap、约束状态、负例与所有资源结果；不得换成真实质量/偏好校准/
外部部署/动态全局NDU最优结论。J1共同事件bridge仍是另一个尚未实现的候选。
