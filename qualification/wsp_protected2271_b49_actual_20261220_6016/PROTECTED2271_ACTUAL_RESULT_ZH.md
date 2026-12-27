# Protected2271：唯一规划的实际数值负结果

原SAME50加全部BP4当前正确状态，共2271行、7515个合法竞争比较，按冻结v2协议执行一次。完整过程正常退出0；唯一LP返回status2/HiGHS infeasible，没有有限向量，因此没有F32候选。没有重跑、另调mu/eta/精度、扩大数据或启动模型/训练/DP。

## 分层结论

全部2271个点态理想p外区间非空；2271条H各异，没有完全相同H组冲突。固定mu=2^-16与RN32预留后的每行内区间也全部非空。N24有理logit包含计算完成3632次端点请求、2914个唯一端点、一次log2，向外80位dyadic包含全部通过。

联合99变量/4690不等式的单次highs-ds给出数值infeasible，nit202。此结论仅涉及本次固定充分内域的数值提案；没有精确Farkas证书，不能推出所有原R4内B49、所有原保护策略或实际FP域不可行。ideal_protected_B49_excluded=false，actual_FP_exclusion_admitted=false。原2271保护目标保持，没有放宽指标挽救前一个b980失败候选。

## 实际成本与调用

worker CPU8.395383213秒、wall8.458869107998908秒、maxrss150200KiB。LP自身CPU0.3863226389999994秒、wall0.3881207109989191秒。父封套wall8.857456653000554秒；RUSAGE_CHILDREN差额8.739775秒只是回收子进程成本，不是硬aggregate配额。实际LP started=returned=1；candidate=0；模型/H/exp/sigmoid/训练/DP=0。2271个baseline精确线性点积属于新数学计算，不是Actor前向。

所有源/输入前后SHA相同。child exit0/stopped=true，timeout=false，error=null；原CPU45/46、wall60、AS1GiB、FSIZE4MiB、NOFILE64、affinity1、nice15均保持。实际NumPy/SciPy两个OpenBLAS库存都配置1线程，/proc实际线程数前后为1，pool profile稳定。solver threads选项的OptimizeWarning全文保留，未把选项当硬隔离。

Python audit记录一次被拦截的subprocess.Popen尝试。该事件不隐藏，未放宽guard或重跑；其调用来源需要独立静态追溯，不能据事件名猜测。完整LP回执、源、stdout/stderr和资源记录保留。没有把这次本地结果称作Colab成功；原未知云任务未触碰。

## 原件身份

RESULT.json 2691B / b7ad3938f5bd6d1846a3ac66a12b7a92035405d4c97231d3fd93dded93225376。
LP_RESULT.json 1303B / 80477c6a80330348a7ec0c81af70076e400cd8f21273cc7a54a4f34cf7dc912b。
LP_LITERAL_INPUT.npz 3755356B / 9436ffca339a7670913ce725461776c524deb1ecb6411ccb2b1c4709a9037a79。
OUTPUTS.zip 1367717B / 1e17c9f342cd52f1451b0d1b4f73320789a3866fd81a6e51f9558d4a0d189be9。
SUPERVISOR_RESULT.json 5891B / 23259071168cf4eea21c59c5d6b1c7dc369d9a0cce6d148768bd8affd69a4569。

完整点态区间526166B、logit端点370770B、inner rows480024B、无alias/inner失败记录、全部16源/输入及实际LP矩阵原字另存私有完整包，公开源结果目录不含H/Q/权重原字。v1静态缺陷及v2修复记录保留，v1没有科学执行。

2271是已曝光设计/保护集；其中historical Fresh128对应原901行并非新OOS。本阶段没有实际候选、NDU或部署资格。后续可准备同保护合同的梯度对照或精确判别，但不能把当前数值status2提升成精确不可行，也不能将未执行计划写为结果。
