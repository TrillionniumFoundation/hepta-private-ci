# 独立 saved reader 的有限资源与失败保全

本包提供纯数学 reader 和本机 child 入口，不分配 runtime。宿主归档、服务生命周期和运输尚需 root 审阅的独立载体，不能沿用旧 48 MiB 双阶段合同。当前 source-only，未执行 reader。

## 固定数学工作

一次完整正例核二十行、六十一原子、四十个保存前缀、一百二十七个条件、三十九个根见证。固定 JSON 的数组长度和同值字符串分组给出 pairwise 项上界322：每个前缀均按完整行维数计算，是保守上界，不是实际运行计数。十六个负例至多各再核一次，总计最多17次、340行、680前缀、2159条件、663根见证和5474个pairwise项。负例在注册拒绝处结束，producer重跑次数为零。

固定输入13600B，任一RESULT最多3MiB。JSON禁止float/nonfinite/重复键，bool不可代整数。规范有理数单串最多2500字符；约分分子、正分母及运算结果最多8192bit。底层乘法等临时整数可暂达两个操作数位数之和，Python Fraction内部分配继续受AS帽；reduced-bit门不是每个临时对象均8192bit的断言。

每次只驻留一份变异，不在内存缓存十六份。JSON/Fraction及解释器实际峰值尚未资格；AS超帽可使本轮失败，合同不保证所有固定例一定及时完成。

## child 资源和关闭

工作120秒、收尾最多60秒、绝对180秒；CPU soft/hard90/120秒；AS256MiB；当前允许的一个CPU、nice15；NOFILE64、CORE0、FSIZE3MiB。future normal外层timeout210秒、memory512MiB、CPU100%，不是把child工作延长至210秒。

work alarm在抛TimeoutError之前先once-only进入关闭时钟：终点为min(START+180秒,now+60秒)。普通outer异常也在traceback格式化或保存I/O之前进入同一关闭时钟。finally不重置已开始的关闭时间。第二次alarm硬退出124；只保证已实际fsync的前缀，不保证硬截止后还能写receipt。解释器启动及未到达入口的失败应由外部宿主记录。

这个修复保留 `provenance/READER_DEADLINE_DRAFT.original.py` 和精确补丁，承认原草稿先raise、finally才arm留下关闭窗口；该草稿未运行，不能记作实际失败。

## 文件及字节

整个reader source展开含manifest最多1MiB、payload最多64。数学成功52文件，entry另有6份前置原件/关系和4份后置关系/过程/receipt，合62。异常可另有FAILURE_PREFIX，最多63；writer硬帽64不同文件，单件不超过3MiB，并执行更小的分角色帽。

| 角色 | 数量 | 单件帽 |
|---|---:|---:|
| 正例/变异完整RESULT | 17 | 3MiB |
| 完整固定INPUT | 17 | 13600B |
| 实际拒绝记录 | 16 | 16KiB |
| 正例saved relations | 1 | 64KiB |
| 完整suite汇总 | 1 | 256KiB |

数学总上界54,298,400B。外层reader MF、producer MF、producer实际admission三件各1MiB；root review64KiB；source/input前后四件与PROCESS/RECEIPT六件各256KiB；FAILURE_PREFIX512KiB。全部可达分支相加59,606,816B，严格小于64MiB。角色只可O_EXCL一次，partial失败预留不退款，不能靠清理或重试挤出同名预算。

Writer先登记完整长度/pin和文件槽，再创建；全写、fsync文件和直接父目录、完整回读SHA/EOF/token后才列durable_written。每个新目录同步其父目录。超角色/总帽拒绝，没有截断、删证据或跳案例的路径。

入口不创建ZIP。未来宿主同时保存raw和一个STORED ZIP，须另计正文副本、头/目录、报告和运输，不能把64MiB raw帽当全任务磁盘峰值。现规范路径最多4段、UTF-8最多192B、文件最多64，能供future carrier计算完整有限ZIP帽，但此处未预填carrier的容量或actual。

## 来源和失败

future请求须提供精确reader MF、完整root review SHA、producer MF/RESULT/actual admission真实路径及新输出。模板四flags和passed全false，结果/admission pin为null，尚非可执行准入。根签字节后，entry全读原件/源码，保存前像，核数学，再全读后像。绝对路径、无symlink parent，文件owned/regular/nlink1，完整size/SHA/EOF与token均核。

旧checker和producer不被导入；旧源码只作来源原件。本entry不另核H分页/真实job身份，依赖根提供的完整producer实际admission和四项明确审阅。若producer尚无完整actual准入，不能伪造flags或自报pin绕过。
