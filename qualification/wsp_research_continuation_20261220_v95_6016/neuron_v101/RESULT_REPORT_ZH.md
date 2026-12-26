# V101：正常内核映像 FD 与命名文件的完整内容配对

## 实际结论

本次独立 Colab CPU 诊断正常完成，唯一 execute 与 collect 均权威退出 0，原作业为 `COLLECTED`，资源释放已确认。完整 16 个声明工件和 2 个日志均已回收；18 件原始内容共 1,512,533 字节，逐件摘要与正式 collector 的原记录相同。科学输入、LP、Actor、新候选及模型评价调用均为 0。

在预先固定的范围内，`/proc/self/exe` 的一次配对成功，原 maps 顺序中前 16 个不同文件的 `map_files` 尝试成功 15 次。全部 16 个成功配对均完成实际内核 FD 与命名文件 FD 的全文件逐字比较、双 SHA-256、EOF 观察及前后元数据核对，内容完全相同且保存句柄稳定。成功的 15 个 `map_files` FD 与命名 FD 都报告设备 `0:49`，原 maps 元组则报告 `08:10`（十六进制，即 `8:16`）；对应 inode 相同。因而，**本次已有实际映像 FD 的内容证据，设备号差异并非仅由命名路径 stat 产生。**

这些事实来自同一次正常作业保存的 `RESULT.json`、`FD_RECORDS.jsonl` 和 `FINALIZATION.json`，摘要与独立复核结果列于 `PUBLIC_ACTUAL_SUMMARY.json`、`PUBLIC_EVIDENCE_INDEX.json`。完整私有原件保存在 `after_only_export/COLLECTED_ORIGINALS.private.zip`，不将原 maps 地址或账号控制数据放入公共结果。

## 保留的失败

原 Python 主映像的 map_files 请求使用了从 maps 原样取出的零补齐地址，返回 `FileNotFoundError` / errno 2。该失败占用一次已记账尝试，保留原记录，没有重试。Python 主映像的 `/proc/self/exe` 独立尝试已成功；这不把失败的 map_files 调用改写为成功。

本次没有 EPERM/EACCES，没有修改权限、能力、挂载或内核设置。遇到权限拒绝即停止后继探测的原规则保持；实际运行没有触发该分支。

后继规范将把原地址字段解析为整数，再用无零补齐十六进制构造正常 map_files 名称；这属于新版本的接口规范，不能回填本次失败。Linux v6.12 `fs/proc/base.c` 的 `dname_to_vma_addr` 显式拒绝额外前导零，`proc_map_files_readdir` 用 `%lx-%lx` 生成名字。该固定公开源码为格式规则提供来源，**不声明已证明当前云内核逐字等于该版本**。原部署自身的直接事实仍是保存的 ENOENT。来源：[Linux v6.12 原源码](https://github.com/torvalds/linux/blob/v6.12/fs/proc/base.c)、[Linux man-pages 的 map_files 说明](https://man7.org/linux/man-pages/man5/proc_pid_map_files.5.html)。

## 成本与闭合

最终完成回执记录 CPU 1.150077026 秒、子进程墙钟 1.607749949 秒。两个内容流合计读入 25,513,920 字节；EOF 预留与实际返回字节按修订 2 的原规则计量。独立 after-only 归档只读既有 18 件工件，CPU 0.009177521 秒、墙钟 0.016136126 秒，没有再次导入原科学 worker 或重新观察云映像。

归档压缩后为 72,501 字节，SHA-256 为 `24986ce33e42635810512bda755c06c244d381b1cf769d5c5ce0da10c3a47b84`。本地按固定版本取回两个区间，核全文件、ZIP 成员集合、CRC、每件大小及 SHA。已有单独取回的 RESULT 与 FD_RECORDS 又逐字对上归档中的原成员。

## 对下一步的约束

本次只涵盖 Python 主映像加前 16 个不同映像路径，**不足以声明整个实际运行库闭合**。旧 V98 的 device/inode 门及其科学前拒绝保持；V101 没有替旧版本补跑 LP，也没有把 router ready 当作 producer 资格。

新的显式映像身份合同必须覆盖全部实际文件映射：每个范围都通过正常内核入口取得 FD；按实际文件对象归组后完成实际 FD 与命名 FD 的全部内容比较；验证每个范围仍指向同一被持有对象、前后文件映射集合与元数据稳定，并保留所有完整内容摘要和原 maps 元组。任何权限拒绝、缺失、范围变化、内容差异或预算耗尽都应拒绝新合同。匿名映射、运行中内存补丁和恶意同 UID 对手不在此文件来源合同的证明范围，不能把完整文件映像校验说成任意进程内存的真实性证明。

Fresh64 的 G/E/V 源已经独立冻结，仍保留旧映像门，本次没有新熵或新世界。只有新的显式来源合同完成源码审阅、覆盖核对并由正常执行真实通过，才能进入其已冻结的生成阶段；这些映像证据本身不构成模型质量提升。
