# 四批正常 owner 回执合同 v2：接口已检查，科学执行待准入

## 已完成与未完成

本次新增 owner_receipts.py，并将 worker、监督器和入口模板连接到正常 CPU600 owner 的原始 input/resource 回执。15 个标准库接口样例已单次通过，完整结果身份见 QUALIFICATION_RESULT.json。这些样例中的资源回执字段是合成输入；只有文件读取、符号链接/硬链接拒绝和本地资格进程资源是真实观测。没有执行 same-PID exec 整条云链，未创建 provider 请求，也没有执行四批中的任何 Gram、模型或原 q40 资格。

原 20 个数学/codec 文件保持逐字节一致；SOURCE_MANIFEST.json 固定全部 23 个科学文件。frozen-sources.zip 仅含这 23 个文件和该 manifest，没有 B、checkpoint、标签或其他私有输入。实际科学运行仍需原两 B 及事前固定的私有合同。

## 不形成自引用的冻结顺序

1. 从独立正常 metadata-only 请求的最终采集结果固定 Python patch 与完整、规范化且无重名的 distribution→version 集合。该结果不保证下一 allocation 环境相同，科学进程会再次逐项核对；不匹配即拒绝。
2. 将准备态协议改为 pft.real-physical-prior-normal-owner-contract.v2 / FROZEN_OWNER_RECEIPTS_REQUIRED，填入实际取得的 expected_runtime，固定原请求身份、23 源、原 B/global/batch 输入与原工作预算。协议不含自己的 SHA、manifest SHA 或未来 allocation 的真值布尔。
3. 固定协议字节后生成正常的五文件 private manifest。第五文件是这份已冻结协议，因此其 SHA 可以写入 manifest；再把 protocol SHA、manifest SHA 和源码 ZIP 身份写进入口模板。
4. 外部正常 plan 固定最终 entry/source SHA、manifest、request/profile 和 artifact 集合。实际 owner 在运行后提供 job/payload/endpoint/kernel/session、router/task、input、resource 身份；这些值只从实际 owner 输入观察，不由研究代码签发许可。

准备态四协议的 expected_runtime 仍为 null；入口模板的两个外部 SHA 常量仍为 None，均不能启动科学执行。

## 进程与回执链

入口在正常工作目录读取 owner 的 before=input verified true、after=null，以及资源 receipt；核对当前 PID、rlimits、CPU affinity、nice、Python、entry 字节和完整五输入。它在新私有 science 目录保存固定 before link，然后 same-PID exec 监督器。

监督器使用 ROOT/argv[1] 解析协议，不改变 cwd；worker 核资源 receipt 的 PID 是自己的父进程，结合 /proc starttime 防止只比 PID。worker 本身保持既定 AS512MiB、CPU550/560、wall575 和单核限制。正常 parent 的 process profile 仍是 600 秒/AS16GiB 合同，二者都不声明 cgroup aggregate 额度。

原监督器的 PDEATHSIG、受控进程组清理、唯一 reap、超时与前后源哈希检查保留。内部结果即使成功也只是 COMPLETED_SOURCE_BATCH_PENDING_EXTERNAL_RECEIPT。

## 最终采集与独立完成判定

正常 collect 的 artifact 集合必须包括 before link、worker RESULT/cache、PROCESS_START/STATUS 与有限 ledger，并取得外部 owner 收尾后的 input attestation、resource receipt和正常任务 terminal。核对 after 只发生允许的 null→true 转移、原输入与 source/resource 字节不变；再独立核对正常 payload/router contract 和终态。compare_after_input_receipt 单独返回 scientific_completion_admitted=false。正常外层任务没有可确认终态时保留 UNKNOWN，不用内部 exit0 冒充完成。

每批依然是正常 profile private-ml-cpu600-as16g-art96m-v1，五个平坦输入（≤16 项）、单文件≤4MiB、合计≤8MiB、外层 artifact≤96MiB。动态 metadata 加入后的协议/manifest/entry 必须重新逐字节计数和冻结。原准备态计数不能冒充最终新包的大小。

## 原目标与工作量不变

两父各拆 512/256 行，保留全部 105 个坐标块对。512 批 source records=1680、完整 Work=114183056；256 批 records=840、Work=57092680。四批共有 5040 记录，原 Gram 乘加 336774144，含 source-majorant/merge/transport 等已有计数的总 Work=342551472。它们是四个独立有限合同，不能套用单批 200M 门宣称四批总计通过。版本绑定、哈希和 I/O 成本另记。

physical_distributed_workers=0 表示尚无多运营商分布式执行；不抹去已经存在的本地资格子进程。原两 UNKNOWN 科学请求不被重放，ROG 备用准备也不与新的云端批次并行派发。
