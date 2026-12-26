# B1 两组准入：外层 wrapper 独立静态审查 V1

结论：GO_STATIC_WITH_LIMITS。未发现本轮两组有限准入执行前的确定阻断。此结论不是执行授权；仍需根代理写入并绑定实际 ROOT_EXECUTION_GO_V1.json。

## 审阅者角色与实际活动

本审阅者实现了两个 qualification_admission helper，故对 helper 的先前结论仅称实施者自查。此次独立审阅对象是 cell_research 编写的 qualify_admission_v1.py、实际输入/资源合同、79 项闭包、执行计划和 GO 模板，另结合已完整读过的 runtime_owner、runtime_measure、prospective_start、prospective_accounting。

本次完整读回 wrapper 12065 B / SHA 0122dcbc9c9e250356c25f7e9fc1827da3629075edd4231e9cadfb5e1492b8f4。没有 import、AST、资格、模型、Reader、native、curator 或正式数据读取。peer 的准备器 AST 回执仅作为其原件读取，没有重复执行。

## 身份闭包

SOURCE_MANIFEST_V1.json 为 18036 B / SHA 8d84297066786a493012d17c783cecc9ff2a79c314c406442bd486f0e08e8238。独立逐条对照已读 B1 manifest：79 个唯一路径 = 原 73 项的完整原 pin + B1 manifest + 两 helper + wrapper + runtime contract + inputs；原 73 项的 path/bytes/SHA 差异为 0。

这里的“逐条对照”是两份冻结清单的元数据核对，并不冒称此次重新打开了全部 73 个文件。实际新 wrapper/两 helper/合同/输入/计划/模板已全文读回；运行中的 full_guard 会在组执行前后实际验证完整 79 项。73 项是源码、协议、参考代码和既有资格资料，最大单项 28539 B，不含正式 T/V/E payload；full_guard 仅读原字节，不执行旧20/gross2或数值源码。

EXECUTION_INPUTS_V1.json：2134 B / 875443f5a346b2d1257744837fead79761132d9260714e29aa27ff6adb8a5e92。
RUNTIME_OWNER_CONTRACT_V1.json：438 B / 321099eb18d89c17f8da66679dfb327a1936b225eba0211663f4875de30d80b0。
EXECUTION_PLAN_V1.json：2774 B / 25a8b1c511fe66883ecacb227795e3c0605c611197a192c31a5e0c302168adf5。

## 原执行计划与真实 runtime

计划使用 /usr/bin/python3.14 -I -B，固定 cwd、绝对 wrapper/input/GO 路径和唯一 idempotency key。唯一占位是根批准后实际 GO 的 SHA；不得替换源码、输入或其余参数。资源是外层 90 秒、内部原始 60 秒、256 MiB、CPU 100%、nice 15、logical output 4 MiB，无自动重试。

本审阅另做了两个只读 file_info：Python 为 7477160 B / 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41；既有 h runner 为 40463 B / 65564ce756f3a341def2cf34b2c0d54ef3e75960923c6002c4c56db13564ebf1。两者与合同相同，没有启动新进程。

原 prospective_start.capture 在参数、源码、GO 和 runtime 准入前调用。随后原 runtime_owner.configure 绑定实际 h 的 request/started/owner-intent/child/launch/runner、boot/start ticks、父子关系、实际 argv/executable/namespace/cgroup。原前后 snapshot 要求精确 supervisor+controller 两 PID；不存在模拟真实身份的替代 path。原始 runtime 文件逐个保存，helper 收到的 origin/after 是实际样本。

## 两组真实调用与隔离

实际调用固定为 initial_shared 十次、assets 三次，两个正向和十一个预期拒绝。wrapper 核对完整结果、13 条逐调用记录和各个禁止的计数为 0。helper 保存每次完整输入、BEGIN、原返回/异常与后置检查，不会只输出汇总 PASS。

history/A2/curator 角色使用明确标记的人工 metadata，binary 角色是 inert 小字节。成功 assets 只检验真实角色/字节复制；错误 SHA、create-only 拒绝后没有消费者调用，没有重写旧输出或重试。两个 synthetic E pin 指向不存在的路径。执行链不调用 science_gate、curator、Reader、native、优化器或子进程。

legacy_mode 的动态范围限于 initial_shared → contract；当前 B1 模式下三个旧 prior key 的拒绝属于已读 science_gate 的静态覆盖。EXECUTION_PLAN 已明确该限制，没有把它冒充第三个动态生产函数测试。

## 失败、尾部和预算边界

内部截止时间只计算一次：原 origin.monotonic_ns + 60 秒。alarm 与组后、源码后、留存后检查都使用该原截止，不续期。失败保存原 prefix，并以非零退出停止。早于 output 创建的失败只会留下原 h stdout/stderr/终态；这不能被解释成成功或原件不存在。

成功必须同时有 groups RESULT、WRAPPER_RESULT、TERMINAL_GATE，且原 h 权威终态 exit 0、无取消或超时。即使在最后期限/输出检查失败前写过某个 PASS 文件，该文件也不能覆盖随后非零退出。需按计划保留所有原件并共同判定，不能只读 WRAPPER_RESULT。

4 MiB 是实际写完后的 logical-output 准入条件，不是物理磁盘空间预留。逐调用 evidence 使用同步写入；本片不证明整个目录树掉电原子性。原 snapshot 的 CPU/peak 只覆盖其明确观测区间；末端写入/标准输出不构成无限精确的自计量闭环。wrapper 的原 deadline 检查包含必要留存，但这项有限资格不能据此宣称正式 56 unit 科学研究或历史 raw-to-result 费用已经完整。

## 审查边界

两组仅验证新的 origin/history/asset 准入，不能替代正式 study 的来源与预算审查。历史合计仍为 null；原20/gross2不重跑。此审阅不修改任何生产源、helper、冻结计划、正式协议或 GO 模板，不为额外模型或 formal curator 授权。
