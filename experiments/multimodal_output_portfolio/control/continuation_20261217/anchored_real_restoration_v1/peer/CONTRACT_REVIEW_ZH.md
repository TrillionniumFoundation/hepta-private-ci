# Anchored 真实恢复链：最终合同及 ROOT wrapper 静态结论

**结论：未发现阻断问题。** 已完整审最终源码、INPUT、PROCESS、WORK、MENU、THEORY及 ROOT 85行 pre-exec wrapper，并核实际请求的全文结构。ROOT可在已完成的正常staging基础上，按既有授权和一次调度规则发起本次科学请求。此结论只是静态准入意见；T没有执行H、模型、VJP、LP、codec、receiver、import、AST或项目测试，且没有改ref。

## 固定身份

| 对象 | Git blob | 字节 |
|---|---|---:|
| 最终coordinator | c9fc25b68862716430dbc495baef5af68bf64608 | 112718 |
| norm | bc98f810dc528246bd07f38d6ed93a5cd653bbdd | 27867 |
| LP child | c985d90eb3f5137b5f92c97f3f7524ba0fee5391 | 42094 |
| INPUT | 7f805d59a8dd4bfe1198d05fb5f59de3b9d96800 | 26943 |
| PROCESS | 2a5c638269cceb147df8ac8f0a121513b2fa7bd6 | 17807 |
| WORK | 35a21ab87214780f62e95b8534364e2dab6bcfd9 | 5118 |
| MENU | c5fe2cbb775476bb130e8a3ee74fa6d877cd1ee2 | 2592 |
| THEORY | 2d67efbf0175a50141177be591c55afd8b491ba1 | 13867 |
| ROOT pre-exec wrapper | bb974bc4f7269ed71f97744b6fd0f63ac844b6e3 | 15533 |
| ROOT实际请求 | a4e31b78af41dbd72941a9d01e9a55e6ec87b687 | 19476 |
| ROOT正常惰性stage原件 | 0821ac4f11efa955cfd2f4f6079fd348362f66e9 | 15593 |

INPUT SHA256为cca0c6835851bdd2c156183707f69e105a0ccb06c2a87a91558160ece026b00e。最终源码只在已全审ec400版本上新增2行终态stdout/stderr各1MiB检查；小diff和对旧driver的完整diff都正反全文相等。源码与数学完整说明分别在4b2d71abab37313f1106d7da02cd9e314419e982、3e0ec39a8feca5fa9ce63a478ce0084283fa99e8。

## 完整合同核对

实际task为 /home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-anchored-feedback-v1。固定14源409697B；5件anchored源203769B，9旧helpers与原闭包逐针一致。源码帽131072B覆盖完整协调器，没有旧65536B截断。原bank145消费闭包与72训练语义文件分开，不删除目录额外历史文件。

原180CPU/240wall、发布189CPU/250wall、RLIMIT189/190、service255s、外层H270s保持。科学父子共享真实1GiB/swap0、CPUQuota100%、CPU5、nice15。外层等待载体128MiB不冒充科学内存限制。child12CPU/20wall及15CPU/25wall均计入父总额；一次Popen、一次HiGHS-ds，4s/10000 iterations；没有额外重试或另加CPU预算。

固定工作量已交叉核：48×827123原生F32梯度词，158807616B写出和635230464B四遍读取；56 norm、83720桶、2304新收缩；child32931加parent4608有理乘积；3个完整参数端点、24真实树、288质量位置；215 scopes/430边界/432原始snapshot。它们是固定完整路径/上限，不是尚未运行的实绩。

INPUT.execute_now=false、PROCESS.prepared_only及peer pending字段保留编制时历史，不需要为ROOT执行再改科学INPUT。PROCESS.request没有未绑定输入针。child描述中的ACTUAL_CREATED_REQUEST_SHA256由固定源码在fresh模型完整创建后一次计算并立即用于Popen，不是人工后填参数。

## ROOT wrapper补审

wrapper在任何项目导入之前核unique task和actual_one/tmp/admission不存在；设置并读回RLIMIT189/190，核实际 /proc/self/cgroup 的service名、memory.max=1GiB、swap0、cpu.max=100000 100000、CPU5及nice15、RLIMIT_AS无限制。它完整核SOURCE_STAGE_RESULT身份、43件总20388055B和全部实际字节，核原Python完整SHA；创建私有tmp并独占/fsync carrier admission，然后exec原Torch Python。

实际请求与原PROCESS.request的所有非args字段全等，service属性、unit、工作目录、环境、唯一idempotency key和所有预算全等。args仅description换为wrapper身份，入口换为/usr/bin/python3 -I -B -u -c加完整wrapper。wrapper中的os.execv参数逐项等于原科学argv，包括原Python、-I/-B/-u、最终源码、INPUT和完整SHA。没有HOME/home/CODEX_HOME覆盖。此处只做JSON/字符串比较，没有执行wrapper。

新增前置CPU不会被当作免费额度：coordinator对唯一整个cgroup累计CPU计费，RLIMIT及service时限贯穿exec。RuntimeMaxSec是实际请求值，wrapper明确没有单靠/proc声称测到该service属性。carrier admission正常只表示资源/字节准入，不意味着科学完成；之后仍需原外部正常终态、完整输出和独立接收。已有stage是ROOT实际结果，本peer未重跑其43件远端检查。

## 科学验收与历史

同一当前θbar只作代理/finite filter参照，实际编辑半径始终相对原677d θ₀。保护四块291920词逐字复制，包括−0；其余535203词按固定F64乘加、box4、F32 RNE更新。完整48新VJP和新2304矩阵不由旧梯度替代。

所有96原κ保留；signed右端不是新增逐行nonregression。两个proxy t-bound flags不能替代实际门，也不阻止三个固定端点评估。正常exit0只说明固定菜单完成；θF必须通过原κ、文本、domain、支持、保护、实际原θ₀总L2及finite filter。NDU不用于本轮排序，heldout/paired arms/encoder新前向/额外轮数均为0。旧79/96部分恢复点和全部失败、UNKNOWN历史不改判。

已核ROOT CPU5固定功能正常receipt f31aba56c14603db825d8455c12fee2a6603988e和直接终态488770e0d5ac38a345c33a3984568bb0ef0c415f，以及同一RESULT/MANIFEST。固定14合成功能不证明本次真实VJP或质量已通过。CPU0前次超时原因仍未证，不从CPU5成功反推唯一原因。

## 本peer的验证记录

源码/INPUT116、最终合同151、wrapper25项显式纯metadata谓词正常，共292项；另有全部文本差分正反重建。早期本地metadata辅助脚本的TextEncoder显示错误、一个多余括号、一次description索引写错均作为准备历史保留，均不涉及候选源码或H执行；纠正后以实际原文重核。它们不应被归因于科学包失败，也不能计作科学测试。

ROOT仍负责实际唯一调度、外部终态及后继独立数据接收；本peer没有为尚未知的新结果填ROOT_NORMAL或可行θF。原目标整体闭合、实数VJP/Gram正确性、全局最优与部署均不由本审阅宣称。
