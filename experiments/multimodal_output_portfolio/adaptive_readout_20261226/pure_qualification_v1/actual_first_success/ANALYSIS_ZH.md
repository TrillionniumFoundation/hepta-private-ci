# learned8 纯八项：首次实际结果独立只读复核

实际 normal `1a2b4f47f9c-d253-3702f` 成功退出 0，stdout 741 B、stderr 0 B，完整并持久保存。源码为已发布 442 的 `b8758836dab231abfa06e37bed7311afe63be901`。八案例、22 检查全部通过，20 次尝试对应 16 次正常返回和 4 次预期拒绝。

49 条 typed 返回已从原始 415,613 B 帧文件独立全量读取；逐记录指纹与执行时原指纹和正式读回报告全部相等。四类对象计数为 Owner 14、learned Tape 7、StateWords 19、legacy Tape 10；精确 Fraction 与最大 1,075 位整数均实际覆盖。49 recorded、49 durable、49 frames、9 groups，未确认范围为零。此次独立复核另对保存的 R03 F64 与原 Fraction 返回做 3,992 坐标误差重算，六组报告完全一致。没有调用 forward、VJP、reference.evaluate 或 qualifier；该复核不是新资格运行。

科学工作阶段 22.712010019 s；child 归档前 24.630048302 s；CPU 8.306382 s user + 1.327581 s system；最大 RSS 57,304 KiB。outer 总计 26.990824517 s。原预算和固定 ATOL=RTOL=2^-38 均保持。

science ZIP 2,088,586 B / f510f0f76ea4262b8fb4617421fd67ae0ad687a8705adb3b131186e572c86a1f，57 成员；outer ZIP 4,540,890 B / e09f39abec1896d462d25945235fc8e985728f070ce6b5088876733b0053301c，109 成员。两者整文件 SHA 经正常 h_file_info 独立再核；全部成员 SHA/CRC/EOF 检查由本次冻结 producer 完整完成。本次独立审计没有再下载两份 ZIP 全部字节，不能将上述继承检查表述为本机第二次逐 ZIP 成员扫描。

该实际通过只覆盖小型 readout 算子及其完整保全。它不证明 21 节点 NDU 链、实际费用标定、自然输出质量或泛化。后续 full NDU 资格保持单独源码、来源和执行门。
