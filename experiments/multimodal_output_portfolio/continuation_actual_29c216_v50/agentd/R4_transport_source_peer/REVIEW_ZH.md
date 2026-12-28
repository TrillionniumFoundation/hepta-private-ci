# Agentd R4 八原件运输独立源审

**结论：ADMIT_CONDITIONAL_SOURCE_ONLY。** 完整读取冻结 `READ_SOURCE.py`、正式 stdin 请求、协议与封包，未发现本固定只读运输范围内的确定执行阻断。此结论不是当前 Agentd 源闭包、R5 候选或任何测试已经通过。

## 身份与验证范围

源码 13,566 B / `b9c06b652676f660da0e3755ddcbeec41b0bfda1a6687481d2956a2929432d11`；MF 689 B / `dc86fcbf9fb4b0ec7b7e6d6f82a3fe3f78372b2d5350461ef8d3b00b23fb281e`；完整源 ZIP 10,954 B / `c2f41256afefb3f290713395147ff93baeeedc5dfdfdb6c702b67ab6e701c5ae`。

4 payload / 5 ZIP 成员全字、SHA、CRC、EOF 已核；单个 Python 只 AST/compile、零 warning；正式请求 `stdin` 与源码逐字相等，`-I -B -u -`、Desktop host/cwd/key 和 normal 150 s / 768 MiB 均吻合。未执行被审脚本、H、Cargo、测试、子进程或 Git ref 操作。

四个已知 pin 中，PACKAGE_MANIFEST、run_build、run_command 与已恢复发布原件分别逐字核同。960,606 B Agentd stderr 的 SHA 与根保存的真实 file_info 原封套一致；本轮未取得其完整正文，不把 metadata 对照写成独立全文读回。其余四件没有预填 SHA，属于待取得的观察原件。

## 八件来源与成功条件

`INPUTS` 固定八项及唯一 BASE，未接受 caller 任意路径。四个已知文件在完整复制后核既定长度和 SHA；所有文件核实际字节、EOF、前后 fd/path stat，记录原 mode 等字段。全局初始 stat 先于任何复制，八件结束后又核全部源描述符。软链父目录、最终软链、非普通文件、增减字节或观察到的 descriptor 漂移都会拒绝。

四个未知 pin 的 `root_reviewed` 保持 null；运输并未对未知 closure 内容作语义批准。复制取得后，根仍须把两个研究 closure 对回 PACKAGE_MANIFEST，并把实际 FINAL_SOURCE_CLOSURE 与 R4 RESULT 及保留差分对账。本运输不创建 derived Git baseline，不运行收到的代码，不把原测试失败改写为成功。

## 配额和截止

逐件上限 32 MiB，八件源合计 64 MiB，复制前先检查总量。读写以最多 256 KiB 分块；工作 90 s，关闭最多 30 s，内部绝对截止为 `START+120`，normal 150 s；CPU 100/110 s，AS 512 MiB。`START` 在标准库导入后建立，启动与导入另受外部 normal 上限。

工作到期先永久标记 expired、武装同一 `min(START+120, now+30)` 截止，再抛专用 BaseException；进入 closing 不续发新 allowance。关闭 alarm 直接 `_exit(124)`，最终 timer 保持到 stdout flush 和正常 `_exit`。CPU soft limit 没有另设恢复 handler，CPU 或硬截止终止只保证此前已经 durable 的前缀，不保证最终 receipt/ZIP 一定生成；这不是成功路径。

## 耐久性与完整封档

独立新输出目录 create-only，父目录关系同步；不改源权限或正文。每个复制文件 flush/fsync，直接父目录 fsync，并全字回读。复制中的失败保留实际部分字节；closing 再同步已创建文件，不能把短文件标成完整源。

成功 ZIP 恰为八原件、READ_PLAN、OBSERVATION 共十个成员。每项封档前扫描完整 SHA/stat，封档写入时再次 EOF/hash/stat 检查；ZIP 完成后 fsync 文件与输出目录，再逐成员 CRC/EOF/SHA，并在完整读回前后比较 whole ZIP 的字节与 stat。成功的最终 RESULT/RECEIPT 单独保存；归档内 OBSERVATION 的 `passed=false` 是封档前真实状态，不能单独当最终失败或 PASS。

最终 PASS 合取八件完整、无 primary error、无 closing error、存在完整 ZIP 且未工作过期。任何缺件、错误或截止均不升级。证据的实际运行、八件来源语义及 R5 应用仍由根后续核实。
