# 连续 signed 内层 Colab v2：独立原件与区间接收审阅

结论：PASS_SAVED_ORIGINALS_AND_RATIONAL_INTERVAL_REVIEW。24 份科学文件及两份日志均已正常 Git 读取、逐原字核对；保存的可行分配、解析值包络、覆盖树和汇总相互一致。
本结论不把这些有限算例提升为真实模型、critic、全局 NDU 或梯度保证，也没有重跑候选、oracle 或求根。

## 固定来源

ROOT_RECEPTION：f1a6a7cb8bfcf65ef376b252a2f5d13624e94057。
实际 report：3b2fac261d2118636b94adb8568e51469f87c3ec，3,482 B，SHA256 aa24137831f9d4ba266edeb9ce3d1d640ab05f81653d5dd0ec94a8e3abb0c69a。
原 worker：2c5f31352cd41f81212be0cc01a1e033bdf4736b，32,139 B，SHA256 32381b505aeacc36776ce318f1747bfea8d311e80bc78a17fd10e4a273bad0af。
嵌入 core：2d180d2f3032281810221295b3285bc8dba32a6a，12,165 B，SHA256 c7d4785e98beceb497c0c249f92492814c227e2ba42d8789a759842861aad7ff。
正文已保存于 sources.json，其原字身份与上述固定源相同。本轮不再次运行或声称重新编译该源。

## 接收与数学数据范围

26 个路径唯一，共80,184 B：科学原件80,130 B，stdout54 B、stderr0 B。全部 bytes / SHA256 / Git blob 相等。
manifest 的22项精确覆盖除 manifest、report 自身外的科学原件；两层 version 字符串分别原样保留，不把传输后 inode 当成原 Colab inode。
stdout 的24文件、80,130 B、passed=true 与原件相符。report 的76,648 B pre-final 字节数恰为科学总量减其自身。
本轮423项检查包括89项身份/清单/环境声明、161项保存输入/有理分配/误差/汇总、173项保存覆盖树及有向上下界算术；全部通过。
这不是 worker 的898项检查重演。144次独立根调用、132次迭代、417次 sqrt、4,670次有理工作仍是原 worker 的账；本轮只核原字段与总5236、前后计数链。
所有运算是已有 JSON 的整数交叉乘、加减乘和平方不等式；未作新 root search、water-level、分配搜索或 RNG。

8个正常例均有非负分配、总量严格等于原 R，并且 U−L≤1/256。检查另保留12个域拒绝的原输入/原因。
sqrt2、sqrt30、平移 sqrt10 的保存参考端点由平方和符号核对；31/30 的负系数解析例核了原多项式因式分解及最优点声明，数学最优性沿已审证明9bbbb5781216d423bed3818c0d97fe5d6b2153c8，不搜索新最优点。
负系数活动例最终 q=(3/8,5/8)，不是解析最优 q=(9/25,16/25) 的冒充；其保存值包络与全局 [L,U] 相容。
该例所选值475/768+sqrt6/4−sqrt10/16 的保存端点另以等价多项式及正根分支不等式核对，未计算新的根。
三例带分支树共17个新节点：每次替换维持原区间完整分割、最终 active IDs 一致；正集合任意合法 ν 的 dual 常数、非正项端点上界、模上界、父上界取 min 和全分支 max 均与保存原字一致。
只核了保存的 transition 下界单调与包络关系；不从缺失的每次中间 q 重建完整执行顺序或计算路径。

预到期第9例保留 [0,8]，true optimum=2、所选 q=(1,0,0,0) 的值1均在内；valid=true、tolerance=false、stop=shared_deadline。
它与前例 budget_after 的工作计数相同，cases增加为9。到期没有伪装为收敛，也未将未工作等同零风险/零目标。

## 运行与成本的确切边界

report 原样记录 CPython3.13.18、/usr/bin/python3、unconsumed argument count=1、nice5、单CPU affinity。
记录的 child 限额为 AS256MiB、CPU55/56秒、FSIZE2MiB、CORE0，normal outer60秒；未从这些字段推断硬物理内存或有效 cgroup CPU配额。
成本是 pre-final-report 快照：CPU0.17124699999999998秒、wall0.21095128100000693秒、RSS109,461,504 B；最终出版和管理成本不能由此补零。
正常 COLLECTED/released 及 request/provider job 对应来自固定 ROOT_RECEPTION；本轮没有再取正常 H 原生命周期全文，因而不冒领新的独立释放观测。

## 收件器自身失败保全

独立 JS 数据 reader 的第一个覆盖检查草稿有多余右括号，未进入检查；第二稿除法未规范化负分母，在 case2 的保存顶点检查失败。
两份失败文本、失败结果、两处精确修正均与最终 reader 原字一并保存。修正只作用于本轮数据检查器，原候选、原报告和全部26件没有修改。
最终423项全通过；没有候选 AST/import、科学执行、oracle、H、媒体/模型下载或 Git ref 操作。
