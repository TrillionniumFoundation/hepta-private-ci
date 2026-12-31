# 497e 本机有限 G+ 控制实际独立来源审阅

## 结论与身份

结论：**ADMIT_EXACT_SAVED_LOCAL_FINITE_CONTROL_ACTUAL**。本次独立审阅没有发现必须修复的实际来源、完整性或声明范围问题。结论只覆盖固定 497e 源的本机 producer 与独立 fresh saved reader；不授予 564 节点图、共享 actor、参数梯度、神经训练、HIA/native、H 作业或云运行资格。

固定源清单为 3430 B / SHA256 `497e901fd84d8e88e6b33de6b37735aa7038870c77b8efe90df324f9cc3186e3`，Git blob `a91a57bdd2817781c867dbebed2ca2b51a801e3c`。先前完整 source-only peer 的 HANDOFF 为 `a2c7874061325bbfc50737c9390f85db0d183102`，其 actual=null 保持不动；本报告是另立的实际证据审阅。

实际根目录：
`/workspace/library-files/hepta_private_ci_29c216_restored/finite_local_497e`。

本审阅只执行标准库文件读取、完整 SHA/长度/EOF、JSON 类型与元数据关系检查。没有 import 候选模块，没有重新调用 G+、求根、策略枚举、数学 reader 或任何模型。源码全审与数学条件来自先前独立 source peer；本次实证数值依据是原始 producer 与 fresh reader 的实际结果。

## 1. 完整读取范围

本次对 144 个文件作了完整字节读取，共 3,705,874 B：

- 当前 source_final：25 文件 / 525,255 B，全部接回唯一冻结源清单。
- producer_v1：62 文件 / 2,602,677 B；其中 manifest 登记 payload 2,595,125 B，另有完整 manifest 与 receipt。
- reader_v1：43 文件 / 570,584 B；其中登记 payload 564,913 B，另有 manifest 与 receipt。
- 两次运行的 8 份原始 exec/poll 请求与返回、4 份完整 stdout/stderr、2 份 root review：14 文件。

两个输出 namespace 均恰等于各自 OUTPUT_MANIFEST.files 加 OUTPUT_MANIFEST.json、RECEIPT.json。所有原件逐项核对字节数、SHA256、EOF、读取前后 inode/size/mtime/ctime/nlink；最终再核全树文件及目录 token 稳定。105 个实际产物均完整读取，没有用目录条数或 descriptor 代替正文。

本次没有新的实际产物 ZIP 作为输入，故不宣称对不存在于本审阅范围的 actual ZIP 作过 CRC/EOCD 检查。此前 497e 冻结 source ZIP 的 25 成员 CRC/EOF 已在 source peer 单独核过。当前实际来源以两份全文件 manifest 与完整原文闭合。

## 2. 外部执行与本机身份

两条原请求均为固定 bash、cwd=/、非 PTY，使用完整精确命令：
`set -o pipefail` 后接 `timeout --signal=TERM --kill-after=5s 210s python3 -E -s -S -B -u`，stderr 重定向到专属文件，stdout 经 tee 到专属文件。各自只有一个原 exec_command 和一个同 session 的空 write_stdin poll。

|角色|原 exec chunk|终态 chunk|session|外部 exit|stdout|stderr|
|---|---|---|---:|---:|---:|---:|
|producer|5b5bc6|bb5426|87224|0|532 B|0 B|
|reader|ef1801|4a0312|76923|0|530 B|0 B|

每次全部原 response.output 拼接逐字等于 tee stdout，且 stdout 逐字等于对应 RECEIPT.json。唯一终态返回的 exit_code 是严格 JSON int 0。没有用工具一次等待时长冒充进程总运行时长。

PROCESS 记录的内部 elapsed_ns：
producer 1,577,885,768 ns；reader 1,799,780,559 ns。两者 status=COMPLETE、preservation_errors=[]、new_parent_actual_inherited=false。它们均远小于固定 180 秒绝对过程上界；本次成功不能证明任意调度/文件系统阻塞时必能完成。

本机自观察为 Python 3.12.16、解释器
`/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3`，
hostname=a01aba155389，同 boot_id=c28d4f8a-1df4-4034-9a90-8aec29f941d4。
producer 的 pid_namespace=pid:[4026533041]、start_ticks=134963；
reader 的 pid_namespace=pid:[4026532972]、start_ticks=141198。
两个 namespace 内 PID 均为 5，不能只凭 PID 区分进程；本次由完整 start_ticks/namespace/原 exec-poll 链区分 fresh reader。

完整 /proc/self/stat 原文以最后右括号后的 field 22 接回 start_ticks，原 boot_id 文本接回 identity。REQUEST、PROCESS、LOCAL_BEFORE/AFTER 与外部命令相互绑定。自观察不是独立调度器证明；本报告只采用已保存的 root_local_process 原始执行链，不把它改称 CI/H/云认证。

## 3. 源、root review 与资源关系

producer 和 reader 各保存全部 25 源原件。两套 source_originals 与当前 source_final 逐字相同；四份 SOURCE_BEFORE/AFTER 全文相同，25 个 pin 与当前完整源及精确 token 相同。源 MF 仍 actual=null、author_approved=false；本次没有覆写冻结清单。

两份 ROOT_REVIEW.original.json 逐字等于根签的 reviews/ 文件，REQUEST 的路径及 SHA 相符。approved 为严格 bool true。producer 的 producer_observation=null；reader review 明确绑定先前 producer 的完整 receipt、manifest、process、stdout/stderr、两个原工具请求与响应、operation_key 和完整本机 identity。

实际捕获的限制全部匹配合同：CPU soft/hard=90/120 秒、AS=256 MiB、FSIZE=4 MiB、NOFILE=64、单 CPU affinity=[0]、nice=15、Python -E/-s/-S/-B 标志均为 1。没有宣称工具层另有 512 MiB cgroup 限额。每份原产物均不超过 3 MiB，两个角色各不超过 128 文件/80 MiB：最大 producer 文件 752,632 B；最大 reader 文件 263,610 B。

reader 的完整 PRODUCER_READBACK.json 声明第二遍读，并逐项接回本次再次读取的 producer 全 62 文件 pin/token 与两个目录 token。reader 保存的 4 份 EXEC 原文、两份日志原文与外部同名原件完全相同。LOCAL_EXTERNAL_JOIN 的全两行及 stdout/stderr 计数也逐项相同。

## 4. 实际数学结果的准确范围

原 producer RESULT 明确 negative_status=CREATED_NOT_VERIFIED；producer 成功未被当成独立验证。fresh reader RESULT 为 passed=true，记录 8 个案例、81 个完整 own policies，16 个 specific、non-no-op 变异都被相应原因拒绝；root_constructions=0、producer_imports=0。这两项零计数同时由已全文审阅的 reader 源路径支持，但不是 OS 全模块追踪器的声明。

以下全部是原 reader RESULT 的原有数值，未在本 peer 中重新求解：

|案例|完整策略数|选中 policy index|选中 own initial / 最优 initial|原状态|
|---|---:|---:|---|---|
|two_stage_reset|32|31|两者为同一保存区间；gap upper=7/990352031428304219919299379200|TOLERANCE_MET|
|own_vs_optimal|4|3|精确 −141/640|TOLERANCE_MET|
|truncated_zero_nominal|2|1|两者为同一保存区间；gap upper=1/198070406285660843983859875840|TOLERANCE_MET|
|noop_discount|2|1|精确 −19/40|TOLERANCE_MET|
|branch_cost_inside|3|2|精确 −1/2|TOLERANCE_MET|
|terminal_reset|4|2|精确 −5/16|TOLERANCE_MET|
|beta_zero_full_graph|32|31|精确 −321/800|TOLERANCE_MET|
|exact_support_boundary|2|1|两者为同一保存区间；gap upper=1/198070406285660843983859875840|TOLERANCE_MET|

保存 RESULT 的区间端点全部以原有分子/分母字符串保留在完整原始证据中。表中“同一区间”不等于把区间宽度改成零。计数 81 是这八个有限完整策略空间的总数，不是训练次数。noop_discount 的改进是该有限目标中的折扣/控制结果，不能改称生成质量提升。

统计字段原文合计：89 张表、682 个表内节点、1,049 个动作记录、450 个 point rows、734 个前缀、1,314 个坐标关系、252 个保存根 pair。这里仅求和了保存的整数 inventory 字段；root/prefix/coordinate 库存可由原独立 reader 核实，底层 primitive operation counters 在原 reader 中只是范围检查，本报告不把它们升级成精确操作次数或性能证明。

16 个拒绝码依序为 ORIGINAL_OPERANDS、ZERO_MAPPING、PREFIX_INVENTORY、INTEGER、SELECTED_JOIN、Q96_GRID、PREFIX_COMPLETE_RELATIONS、OPTIMUM_VALUE、三项 INTERVAL_INPUT_JOIN、两项 EXACT_JOIN、POLICY_INVENTORY、两项 EXACT_JOIN。各 N01–N16 完整变异输入、路径、原输出和登记 pin 全部存在；不是只有拒绝摘要。

## 5. 独立检查范围与保留问题

本次独立 metadata 检查共 1,626 条，通过结果包含完整清单、完整源/输出 pin、精确类型、外部生命周期、root approval、日志和前后稳定关系。数量只是可复核覆盖索引，不能替代上文具体来源链或原数学证明。

我自己的首次 metadata helper 对 path-name set 直接 JSON 序列化，触发 TypeError 并停止。该失败请求/返回和原 helper 完整保留。修订只对字符串路径集合采用集合比较；JSON 数据仍使用 canonical JSON 保持 bool/int 区别。第二次 metadata-only 检查完成。没有重跑 producer、reader、候选数学，也未改实际源/结果来消除失败。

本报告不填写 root 最终准入、不改原 RESULT.actual_admission=null。根可据本报告与原 source peer 对这次 actual 单独签署准入。实际到此仅为：冻结 8 图上的精确有理数有限表控制，独立 saved verification 完成；没有证明无限图、全局神经优化、连续控制极限或 native 误差资格。
