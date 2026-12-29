# 迭代 J 安装恢复控制：独立限定源审

## 结论

**ADMIT_CONDITIONAL_SOURCE_ONLY_INSTALL_RECOVERY。** 完整读取恢复脚本、原安装脚本、恢复协议，并核对完整冻结清单、归档、原失败报告及正常服务原件后，未发现所审范围内必须修复的执行阻断。该结论允许根审后按新控制请求尝试恢复安装；不表示恢复已执行，也不表示迭代 J 科学实验通过。

审阅对象为 `iterative_J_install_recovery_v1`，源码清单 2,299 B / `702c3ff20ce25e574bd36a15abc600ae0c59bfcb2f9a9662730f92f54a186351`；唯一活跃脚本 `RECOVER_INSTALL.py` 16,633 B / `58aea89a2a720190cd4fec6d6bd2c425b7c10f7a6550ddfd68f83633152dc7e8`。完整源 ZIP 为 473,510 B / `3419918ae2005393877349008e5b8065a698a73ac4516f33a8c8e257ced1e0cf`，14 payload 加 MF，共 15 个成员。

本审只运行自有标准库元数据核对器：**847 项关系通过、2 个 Python AST/compile-only、0 候选导入、0 恢复器执行、0 科学函数、0 H、0 Git ref**。实际远端目标文件的当前 inode、字节和耐久性仍须由恢复控制按原门现场验证。

## 原失败与允许恢复的范围

旧安装 job `1a2bf1f3ba3-49c7-e45e` 的 START、STATUS、LOGS 完整原件绑定同一请求；STATUS 为 failed/exit 1，stdout 482 B、stderr 0，完整、持久、无服务超时、无截断或日志错误。stdout 与 410,774 B / `79bd253a399d76a3e08ae556a7084d89b9bcf6107c6e3f2efa3ce0db168cd063` 的完整失败报告一致：工作截止异常、779 件完成、341 AST、0 科学导入或调用。它不是候选质量失败，也不能从栈单独断言所有耗时的唯一来源。

原科学 MF 仍为 `b60f618621feca5e2917fe5b393478d5a3de390426948ea01a06db9d19bb2553`。783 件全排序的最后四件恰为：

1. `source/tl_report_shape.py`
2. `templates/BINDING.template.json`
3. `templates/NORMAL_REQUEST.template.json`
4. `templates/ROOT_REVIEW.template.json`

恢复 packet 的 MF 和四份 base64 原字均与该冻结源逐字匹配。旧报告的 complete_files 恰等于前 779 件，所有 pin 和九项 stat 字段类型均匹配其保存合同。仅后四件可处于“缺失”或“已写完整但未 ACK”状态；任何已确认件缺失、半写件、额外文件、非同字文件或未声明目录均拒绝。

## 文件与耐久性审查

读取要求绝对路径、整条路径无 symlink、regular/single-link、有界长度，完整读取 EOF，并比较文件描述符前后及路径的 dev/ino/mode/nlink/uid/gid/size/mtime/ctime。目标和父源均做完整命名空间扫描；源文件只按冻结 SHA/长度准入。

原安装函数在把文件加入 complete_files 之前，已经完成文件 fsync、直接父目录 fsync、全字读回及 stat 采样。因此恢复器不重复写入 779 件，也不重复对它们逐件同步祖先，不会凭“已记录”跳过原字/stat 检查。

四件中已存在且完整同字的未 ACK 文件只作 fsync，并要求前后 inode/stat 保持；真正缺失者用 O_EXCL 创建，完整写入、文件 fsync、全字读回后，受影响目录由深至浅同步。不存在覆盖、删除、重新编号或新 key 自动重试旧科学的路径。

成功必须同时满足：全 783 件/342 AST；恢复前全部现存文件原字/stat 不变；新增文件与创建后采样不变；父源 733 件完整前后清单相同；旧 INSTALL_RESULT.json 原字/stat 不变；原科学根仍仅含 source_package 和旧失败报告。恢复控制结果写在独立并列目录中。

## 请求、预算与失败出口

正式 NORMAL 的 `stdin` 与 278,068 B packet 完全相同，`-c` 与完整脚本完全相同；新 key/root 独立，host/cwd/executable 明确。normal 420 秒、AS 256 MiB、CPU 100%、nice 15；内部 CPU soft/hard 240/300 秒，work/close/absolute 为 300/60/360 秒。

工作 alarm 先锁定并武装唯一 `min(entry+360, alarm_time+60)` 的硬退出截止，再抛工作异常；后续 closing 不延长。结果保存、stdout flush、最终 os._exit 均仍受同一 timer 约束。SIGXCPU 和硬期限只保证此前 durable 前缀，文稿没有声称硬中断也一定形成完整恢复结果。结果保存异常会复位 passed 并给非零退出；不以完成文件数替代成功合取。

## 附：根的当前环境观察器

另全文静读 `root_iterative_J_execution_v1/OBSERVE_CURRENT_ENVIRONMENT.py`，对照原 `iw_sources`、`iw_contract` 与 `sw_environment` 的完整实现。此附项仅为源码意见，不执行该观察器。

它使用固定 b60f 源，按原 2042 B numeric-environment 描述核实际 Python/NumPy 文件；随后调用原 cached_environment 验 V4 preparation 完整归档、V5 F / V6 R 双来源及原唯一 13 项缓存变更，完整当前 inventory 在前后必须相同。没有 encoder、projection、候选、native 或 target 调用。保全回调保留 tuple/list/dict 的类型与顺序、有限 float 的 hex 和完整 bytes 原件，并给完整文件 fsync/父目录同步/读回后的 ACK。

其 420+60、绝对 480 秒、AS 16 GiB、CPU 240/300、单文件 32 MiB/总 128 MiB 的门均在源码中；资源数值是当前观察，不是预约或未来成功保证。必须由原准备 venv 的 Python 3.12 执行，否则原函数会拒绝。`environment_mutated=false` 的范围应按已有环境文件未修改理解：原 cached_environment 确实设置本进程的线程数、离线环境变量和 Torch deterministic 配置，不能把此字段扩大为“本进程没有任何设置变化”。这是报告范围说明，未发现须阻止该 metadata-only 观察的确定问题。

完整读取清单及 SHA 见 `READ_SCOPE.json`；逐项可复查证据见 `METADATA_CHECKS.json`。恢复实际、环境观察实际及迭代 J 实际均未由本审产生。
