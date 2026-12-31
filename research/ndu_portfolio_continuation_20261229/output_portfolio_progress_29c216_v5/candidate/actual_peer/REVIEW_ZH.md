# 056de8 候选保存算术：独立实际核验

## 结论

**VERIFIED_COMPLETE_SAVED_ALGEBRA_ACTUAL**。本次实际的完整字节、来源和新派生有理算术均通过独立检查；没有剩余必须修复项。此结论绑定 source MF `056de8f4aeb01cd9fb387f669e942e2aac916a0431060b572a739bf946d1c4e7` 及下述唯一 actual，不更改原 43ac 的源码 HOLD，也不替 root 创建最终准入。

实际目录：

`/workspace/library-files/hepta_private_ci_29c216_restored/q4_candidate_enclosure_local_v1r1`

独立检查器 `VERIFY_ACTUAL.py` 已实际运行，终态 exit 0。共核对 **6,790 项关系**，自身记录用时 5,577,303,290 ns。它只使用标准库读取原件及 Fraction 新派生算术；不导入 ce_*、父数学模块、模型、求根器或父 verifier，没有 H/Git 调用。

主报告 `ACTUAL_VERIFICATION.json`：720,106 B，SHA256
`75127e4f37efabb60ef42aa6fee1db2f58faafe462d13839b6ad4cf461f80ccd`。

## 完整实际来源

| 核验对象 | 实际范围 |
|---|---:|
| actual 精确文件集合 | 147 件，47,355,214 B |
| OUTPUT_MANIFEST 内部行 | 145 件，另加 manifest 与 receipt 两件 |
| source 当前原字、before/after、保留副本 | 37 件，286,986 B |
| 完整父原件及逐字保留副本 | 82 件，46,740,602 B |
| 保存的两遍父读取费用 | 93,481,204 B |
| 外部 stdout / stderr | 533 B / 0 B |
| 原 PROCESS elapsed_ns | 6,382,341,538 |
| 独立检查读集 | 275 个完整文件 |

逐文件读到 EOF，校验完整 SHA256、长度、常规文件类型及读取前后 token；最终再次核所有已读文件 token 和 actual/source 精确 namespace。每件父文件同时比对：固定物理路径、当前完整原字、INPUT_STABILITY 保存的六字段 token、保存 pin、actual/originals 的完整副本。源 before/after 完整正文相同，并接回当前 37 源和最终 manifest。实际包内只有 originals 与 source_originals 两个目录，没有静默忽略额外文件。

外部执行链使用 `tool_originals/ACTUAL_CALLS.original.json` 的完整两段原件：exec chunk `185476`、session `7967`，同 session 空输入 poll chunk `cb4b7b`、严格整数 exit 0。实际 request 与 RUN.normal 完全相同；从 argv 用 shlex.join 独立重建 timeout/pipefail/tee 命令，逐字相等。两段完整 output 拼接等于 external stdout，再逐字等于 RECEIPT；external stderr 完整为空。RECEIPT 接全 manifest、PROCESS 和 RESULT 原字 pin；REQUEST 连接真实 root review、input binding、argv、source、output 和本机捕获原件。

self PID/boot/start_ticks 并未单独当外部执行证明：它们通过上述真实 exec 原文和 receipt/process pin 接入。两侧记录的 Python 隔离 flags、单 CPU、nice 15、CPU 90/120、AS 768 MiB、FSIZE 40 MiB、NOFILE 64 完整一致。实际文件总量和数量处于原 128 MiB / 256 名帽内；这是本次实际观察，不扩大任意故障或断电保全保证。

## 独立算术范围和结果

父 Q4 根准入 SHA 为 `13a8d22e8ee85fb559efb65abe4b73b09e313af35d9c1f868c16956d2d63fdd3`，Q128 根准入 SHA 为 `c28462575cbb234c9342f1bb1985c551e1697e9529a77d2993b3b576b949a1f7`。两套 producer/reader 的原 manifest、receipt、process、result/summary 全量接链。原 40 条 math index 全部 pin 与原 producer manifest 对应；本次实际消费的完整正文逐件读入。

数学前提明确继承这两份已准入父原件，**不重放父图、父平方见证或父 verifier**。独立检查器从原 13 own 文件、39 point-jet 文件、6 segment-jet 文件、moment/reverse 原件重新提取操作数，逐字段重建 ADMITTED_EVIDENCE 关系，然后只重算新代数：

1. 13 点各自的 Q4 own 与三个 Q128 零阶区间交集。
2. 6 条原始中心 FD 的原端点、`epsilon² sup|jet3|` 余量、direct/intersection；再用收紧后的点值重算 6 条 refined FD。
3. 3 个基点梯度的 moment/reverse/方向 jet 三者交集，以及加入两种步长 FD 后的完整交集。
4. 全部 12 候选的 VALUE 差区间、有向段导数积分区间、Taylor 二阶加三阶余量区间、强制全交、半线性充分条件与保证。
5. 按原注册顺序、精确下界最大、严格大于才替换的稳定选择；完整 13 点有限集合 gap。
6. 十二份独立 CANDIDATE 文件、SELECTION_RECORD、RESULT 与 future handoff 的完整连接，保留所有 HOLD 行。

**6 个候选严格改善，6 个保留 HOLD。** 这 6 个 HOLD 的保存 gain 上界均为负；通用 HOLD 标签仍原字保留，并不将未分离状态一概解释为下降。CENTERED_FD 在此作为导数收紧证据进入 Taylor；它不是伪造的第四个独立 gain 区间。

选中：

`theta2_plus_1_64`，候选参数 `(0, 1/64, 0)`。

严格 gain 区间为：

\[
\left[
\frac{7306083050772021541383055543630749}
 {340282366920938463463374607431768211456},
\frac{7306083050772021541383055543630773}
 {340282366920938463463374607431768211456}
\right].
\]

注册 13 点上的 gap 上界为：

\[
\frac{3}{42535295865117307932921825928971026432}.
\]

完整各点、各 FD、各候选证书及梯度交集均在主 JSON 中保存。原记录的 **2,792** 是冻结 consumer 的显式 helper 操作计数，已核严格整数、原上限及结果之间相等；它不被当成本独立算法的运算次数。

## 限定

该结果是原固定 own policy、固定外部 mu、原 h=1/4、beta=1/2、gamma=4/5 目标下的保存证据选择。参数 before/after 是候选记录，**没有实际应用参数更新，没有新 forward，没有下一轮授权，也没有整盒最优或 hard-max 梯度结论**。FORWARD_HANDOFF 的 future source、fresh baseline/candidate 和 owner 均仍 null；改变目标（例如 gamma=1）不能复用旧值作为新目标 actual。

检查器与原调用封套均保存。未另造完整 ZIP，未修改任一原始数据/源文件，未填写 root 最终准入。原 43ac HOLD 与 056de8 的这次真实成功分别保留。

