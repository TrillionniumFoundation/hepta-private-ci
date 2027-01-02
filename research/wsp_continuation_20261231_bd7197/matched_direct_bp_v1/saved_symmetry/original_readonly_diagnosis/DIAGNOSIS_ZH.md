# 原 symmetry private60 上传读回失败：独立只读诊断

## 结论与范围

本报告对应原请求 `wsp-bd719729-fixed-field-saved-symmetry-v1`，原账户别名 tomas，原 adapter job `ea2dc72a-8908-4a6a-a90e-22f11b04d732`。没有新科学执行、重投、换账户、修改配置、改变 ownership、调整配额或修改状态库。

完整 40 条原 phase receipts 的链、逐行 canonical JSON、记录 SHA、前驱 SHA、序号、原身份和调用闭合已独立核对。原调用在四次 archive_put 返回之后，于整包 archive_readback_verify 抛出 builtins.OSError；archive_upload 继承同一类型异常。已绑定原 adapter 的控制流在此跳过后续 science_wrapper_execute。这个结论同时依赖原完整闭合日志与实际原源码，不来自“没有看到科学事件”这一单独事实。

原 router 保持 RECONCILIATION_REQUIRED，adapter 保持 unknown。以上源级历史执行路径判断不替代云端停止、终态、释放或重投资格。这里没有 symmetry 数学审计结果。

## 三种证据必须分开

| 证据 | 实际内容 | 能支持的结论 |
| --- | --- | --- |
| 原执行阶段日志 | 40 条；19 个 ENTER 均有 RETURN/RAISE；4 个 PUT RETURN；第 28、29 条为 readback/upload OSError | 此原调用在整包读回阶段失败，科学 wrapper 未被该调用进入 |
| 后续正常 stage-inspect | 4 个原路径各一次 ABSENT_THIS_READ；非原子快照；本地状态 unknown；所有 resume/release/scientific 权限 false | 只证明每个对象在该次读取时未找到；不证明历史从未写入，也不证明云进程已停止 |
| 本次输入副本保管 | 远端原本地包 file_info：800507 B；已取回前 458752 B；第 8 块 SSH peer 拒绝会话 | 只有前缀字节的固定 version/逐块 SHA 保管；不能称本地整包复原、云端整包验证或完整输入 custody |

原阶段四次 PUT RETURN 与后来的四个 ABSENT_THIS_READ 不互相替代。后者不能抹去前者，也不能确定期间是否有文件系统重置、清理或其他原因；目前无相应原件证明具体原因。

## 实际失败路径及文件位置

原 adapter `hepta_colab.py` 为 66082 B，SHA256 `491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756`。其 run() 先调用 _stage_private，再调用 science_wrapper_execute；_stage_private 的 archive_upload 抛错后由外层异常分支处理并 refresh。

上传使用 262144 字节分块。800507 字节对应四块，原 receipts 记录四次 PUT 均返回。随后 verify_readback 调用 read_bytes，成功返回之后才会比较整包长度和 SHA，并记录 private_archive_whole_bytes_verified。本次 OSError 出现在 readback 调用内，不能改写为已判定 SHA 不一致。

原 read_bytes 的路径为：创建 `hepta-colab-read-*` 临时目录，将远端内容下载到 `content.bin`，检查文件大小，再读文件。官方 Contents.download 源码执行读取、解码、打开本地文件和写入。临时目录真实随机名、当时 errno、异常消息和 traceback 均未保存在原 phase 日志中；因此不能准确断言是远端 GET、本地临时目录创建、文件写入、stat、读取还是清理失败。当前磁盘余量不能证明当时 ENOSPC，更不能把 OSError 一概归结为磁盘已满。

已知原路径为原 adapter job 的 `.private-inputs-v1/inputs.zip`，以及 ROG 原 jobs 目录下 `.private-inputs.zip`。完整私包保留准确路径，公开报告不列会话凭据、token 或控制能力值。

原 `refresh_error_observed` 后续为 FileNotFoundError；这与未进入科学 wrapper 的源级路径一致，但它本身不是科学未执行或已停止的独立证明。原 iopub 仅记录 preparation claim，scientific_child_started=false。

## diagnose-inputs 的实际边界

Root 原 diagnose-inputs 作业真实退出 2，输出 INPUT_DIAGNOSTIC_ORIGINAL_ROW_SCOPE_INVALID。当前 hepta-compute wrapper 把该 verb 路由到旧 v10 诊断入口；其 _diagnostic_row 明确限制 Kaggle/指定账户的原行。本任务为 Colab/tomas，不在该范围。这个错误是诊断入口的作用域拒绝，不是 symmetry 输入内容失败。未修改该门或伪造原行来通过。

## 已核对的正常后续接口

1. `manage stage-inspect` 已由 Root 按原 key/job 运行。原 2462 B stdout SHA256 为 `ead112007cc802d65b568d27d93ad96b90be1f1f6e6a2497cf4a8f9a0b7abde2`；本审查从不可变 Git 原字取得并核 hash。Root 报告其 H 外层 exit0、完整持久、stderr0。此报告没有把 Root 的终态转写成自己执行过该请求。
2. `hepta-colab-account tomas --provision-key <原 key> run cancel --job-id <原 job>` 是已完整核对的正常取消意图接口。它先持久化原取消意图，再验证同一 profile/account、观察原状态，必要时读写原 identity 的 cancel.request.json，最后刷新状态。它不重新提交科学任务。
3. 取消意图并不等于硬停止。当前 runner 对象缺失，写入 marker 或 refresh 仍可能失败并保留 unknown。必须由正常终态回执证明 cloud_execution_stopped=true 及 cloud_process_group_alive=false，才可声称终态。
4. 普通 release 会拒绝 ACTIVE/UNKNOWN job。close-unstarted 要求 submit_attempts=0，而原记录为 1。不能把“科学 wrapper 未进入”偷换成“适配器未 claim”。
5. 已安装 stage-retire-absent 与 stage-continue-complete 的原失败验证器不接受当前 adapter 的精确 ABI，且其前缀只接受首个 PUT 抛错；本次是四个 PUT 返回后的 readback 抛错。不能忽略 ABI、删前缀检查、手改 SQL、改 profile 或扩大旧门来释放/续跑。CPU600 专门关闭协议也不能冒充本 private60 合同。

因此本包提供一份 Root-only 正常取消意图候选请求及源审，明确 execution admission=false、停止保证=false、释放资格=false。Root 可决定是否记录该取消意图；本包没有派发该请求，也没有给出肯定终结/释放结论。

## 最小修复判断

目前没有足够信息确定导致 OSError 的具体底层修复。已证实的观测缺口是：原 readback 仅记录异常类，没有精确操作阶段与 errno。若后续为新版本增加诊断，最小范围应是只记录有界、脱敏的 readback 子阶段和整数 errno，保留原异常传播、整包 SHA 门、单次调用及资源界；不得把新增观测冒充原历史异常内容，也不得借此重放原科学 identity。此处仅建议，未修改任何已安装源。

若需要新的正式退休合同，应由现有工具维护流程独立审查与发布，并保留本案旧 UNKNOWN 历史。本次审查不以修改验证器制造批准。

## 保管与缺口

私有归档保留原 40 条 phase 日志、原 iopub、原工具对象、官方 adapter/normal-control 源、独立链审、原输入包前缀与每块返回、失败读取、正常 stage-inspect 原 stdout，以及本次公开报告和候选请求。工具原返回对象是应用返回对象，不称网络 wire bytes。

第 8 块读取返回 `Session open refused by peer`。本次本地写入器随后因缺少 data_base64 退出 1，未将错误当成文件数据；此失败原件保留。已成功七块不重读，未发第 9 至第 13 块，没有重建缺失输入或解码任何科学数组。

原数据/科学代码未导入，未调用 SDK/actor/score/forward/优化器/RNG。局部进程只用于文本、JSON、SHA、字节保管与 ZIP 封装。总诊断耗时未闭合，不将各读取或局部执行时间相加充当完整端到端成本。
