# B2 六个 A2 CLI 容量资格：独立静态审阅

结论：GO_STATIC_WITH_LIMITS。四个新运行源 capacity_common.py、capacity_run.py、qualify_capacity.py、wrapper_capacity.py 与资格协议、执行计划已完整读取；没有发现确定性源码阻断。未执行这些模块、Python 容量案例、CLI、Reader 或任何正式数据。本报告不重复审阅本人实现的 python_capacity_cases.py，其资格由 root 独立审定。

源根：
/home/alex/work/cell-fcf2-learn-a4-b2-capacity-qualification-static-20261223-v1/
QUALIFICATION_MANIFEST_B2.json 为 3634 B / 69b32b8c2afe9fb99c8636ebb6b81ba4e549fe2de2e752dc7fc3a4f9572cf144。
执行计划为 2232 B / b1ac3f58f31172f796a1a766dbfd3b0b556aa6481c8f7ade4b4c32415d52170e。完整输入身份另见 REVIEW_INPUTS_V1.json。

## 1. 来源与准入

wrapper 首先固定自己的 original_start / deadline；之后实际 guards、工具、资格闭包、新 B2 BUILD_RESULT、实际 binary 和旧/新来源检查均占用同一原 180 秒。GO 绑定新 source、runner、qualification manifest、执行计划、core manifest、成功 build result、实际新 binary 与原 V9 qualification，不用旧 ELF 代替候选。

capacity_common.lineage 逐成员核原175项和新178项、实际读取新旧 contract.rs，并要求唯一完整字面量替换 128→512。它另外核原58项引用清单、旧 V9 资格的30/133及实际旧二进制，再核新 build 给出的实际文件 bytes/SHA。core-b2 的77个文件在前后都按固定清单验证。固定 parent、候选和输出路径避免把来源相似误写成相同源。

旧 fixtures.py / verify.py / PROTOCOL.json 是原字节参考，不导入或运行旧 qualifier；我完整读取 fixtures，并窄读 verify.successful / rejected 的实际使用接口。人工 profile、编码器/normalizer 原件均明确 artificial_qualification、0 HAR 行，不伪装成正式训练或拟合。

## 2. 固定六个 CLI 的实际含义

前四个调用按固定次序：

1. 旧 V9，原旧 cap+1：必须在创建 invocation 目录及 BEGIN 前拒绝。
2. 新 B2，cap−1：初始 unit 扫描通过，实际 INVOCATION/BEGIN 留存；预先固定的 invalid profile 在 head/Reader 前拒绝。
3. 新 B2，cap：同样验证初始扫描的包含边界。
4. 新 B2，cap+1：初始 unit 扫描拒绝，invocation 目录仍不存在。

第2/3项的 BEGIN/INVOCATION 写入会使目录超过 cap，所以资格明确要求实际 RESULT 留存 terminal capacity error；没有把它们称为满额目录上的成功模型运行。verify.rejected 还要求无 CALL_BEGIN、实际非零退出及预期的原拒绝原因；额外检查头加载次数、Reader begin/confirm/unknown 均为零。

另一个独立新 unit 保留旧 cap+1 的原 padding，随后真正执行新 B2 train_batch16 和 owned_chunk1。这两次成功使用同一人工 tie head 的明确 Q/2 数值期望，核完整原 JSON、semantic/numeric/QK 身份、每个实际 CALL 原件与全部数值。owned 路径继续调用原 retained checker 核 CURRENT、payload、journal/witness/metrics、committed axis0 和普通消费者 action.read。

因此“6进程”专指六个 A2 CLI 子进程，不含外层 Python/h supervisor；其中5次用新 binary、1次用旧 binary作零 Reader 对照。成功的17个 Reader 全来自新 binary；native及正式数据均为0。旧30/133、旧20/gross2都不重跑、不并入新分母。单一 bias-only 人工输入不证明一般训练、方法收益或正式 HAR 学习。

## 3. 失败与未知项

每次 Popen 前已经 create-only 保存完整 input/BEGIN，unverified 先保留本次最多可能调用量；只有原进程正常终态及原件核验后才清除。未知或核验失败阻断下一次 invoke，不按预期拒绝假设清零。已核成功 confirmed 与当前 unverified/active 分列，最大可能 Reader 总量在首次失败时仍受17界约束。

超时路径先 SIGTERM 再有界 SIGKILL/等待；若过程未能确认结束，原 active/unverified 和日志仍留存。超时清理可以跨过成功预算，但只能形成失败，不能续期再调用。C.run 没有自身 subprocess timeout，最终仍依赖冻结 h 240秒进程树限制及其权威终态；不能仅凭内层 Python 字段断言外部所有进程都退出。

case 的预期拒绝也不是所有异常都算通过：必须出现具体原 guard 原因以及规定原件状态。旧 binary 探针即使异常失败，也不能借此声称512MiB新门已被验证。

## 4. 原180秒与最终外部门

同一 original_start 在 wrapper main 第一行取得；子资格只接受 deadline−started=180秒并原样传给每次 A2。Python6case、全部源/二进制反复校验、六CLI、保留原件核验与 RESULT 写出都在这一界内。child TERM gate 在其 RESULT 写出后采样；wrapper 再核 child时间序列并在自己全部核验后、同deadline前写 wrapper_result；另一次 actual_end 采样覆盖 wrapper_result 的留存。

必须保持计划中的五道外部门：原 h 权威exit0且未取消/超时、wrapper PASS、child RESULT PASS、child TERMINAL_DEADLINE_GATE PASS、CAPACITY_OBSERVED_INTERVAL_B2 PASS。

具体边界不能省略：wrapper_result 的 PASS 决定在其写入前形成；如果这次写入恰好跨过 deadline，原 wrapper 文件仍可能是 PASS，而随后 observed interval 为 FAIL、程序非零结束。源码有意保留这两个原件，不回写旧结果。这时必须拒绝后续正式准入。当前 storage_contract.qualified_a2 自身检查的是 wrapper/child门，外层 observed/h门按计划由 root 单独核定；不能只拿 wrapper PASS 构成正式研究输入。这个外部准入责任已在冻结计划/README写明，不能在交付总结中漏掉。

最后 observed interval 自身的写入、stdout及解释器收尾不递归自计量，bootstrap before main也明确排除。它们不被伪造为0；原 h240秒边界和原终态仍要保留。本资格是工程验证，不闭合历史总成本。

## 5. 逻辑容量与保留

helper 四份 padding 共1744830465 B；A2五份 padding 共1879048194 B，合计3623878659 B。统一有限资格主输出树上限4GiB，用于这些人工原件，不能替代正式每unit512MiB。padding只用 ftruncate、实际 st_size/blocks 和前后inode等属性核对，不读、不哈希、不截短、不删除、不在线压缩。实际 FSIZE 软限必须已允许536870913 B；不足就拒绝，源码不会提高软/硬限。

原131072目录项限制、单文件caps和科学1CPU/2GiB保持。512MiB±1两探针只资格初始扫描边界，未承诺新增记录后仍在预算内；不额外造13万文件测试。所有实际源/小原件完整保留；partial输出不能因总程序失败被误称未发生。

当前只完成静态审阅。root精确GO、实际新build/工具身份及正式共享target交接仍是执行前置；本报告没有启动或批准正式B2 study。
