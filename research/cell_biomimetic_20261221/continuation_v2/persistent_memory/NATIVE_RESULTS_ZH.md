# HIA 持久寄存器的实际数值结果

2026-12-21，冻结九份输入经既有 B3 原生编译器构建，真实 x86-64 共享库执行通过。源码先后登记于 `71bed53`、`6c12511`、`bc437e1`；执行地点为 ROG，执行 job 为 `1a299137778-d253-40b8`。Colab 的独立组合界核验任务处于未决状态，不参与本结论。

| 验证项 | 实际结果 |
| --- | --- |
| 固定边界案例 | 43 |
| 轨迹转移 | 130 |
| HIA 原生调用总数 | 173 |
| 预定拒绝 | 34，全部保持输出哨兵零写 |
| 首 cue 保持 | WRITE 后第 1、2、3、5、9、17、33、65、129 次接纳转移逐坐标相同 |
| 冻结生成 HIA 源码 SHA256 | `9df23a852ad0cb081a8cadf2715e98cdee6f6932c098ec00e8412e5288694517` |
| 实际共享库 SHA256 | `22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8` |
| 原始归档 SHA256 | `ed670c13175c8075d1f585815532327f25840a733052b37a748aedd4776e6d38` |

`HIA_MEM_NATIVE_EVIDENCE.tar.xz` 保留 41 份原始文件及成员清单：固定编译器身份、源码快照、生成物、原始调用轨迹和执行日志。主机外复核了全部成员长度/摘要，且九份构建输入与当前源码逐字一致；结果见 `execution_native_v1/ARCHIVE_VALIDATION.json`。`BUILD_RESULT.json`、`QUALIFICATION.json` 和 `EXECUTION.json` 为归档原件的直接导出。

首次传输因脚本把 Git blob 的 NUL 分隔符写成字面反斜杠零，在第一个源码断言处退出，尚未落盘输入、构建或调用 HIA。原错误保留为 `TRANSPORT_FAILED_BEFORE_BUILD.json`；修正传输后使用新的目录执行，没有覆盖失败尝试。

这些结果验收冻结 ABI 的有限边界与精确保持机制。WRITE/RESET 由明确命令指定；长期任务效用、学习写入门、Rust owner、生产 Agentd 或 RSI 各需要相应独立证据。SQLite owner 的真实冷启动和 pending 结果另见 `OWNER_RESULTS_ZH.md` 与 owner 原始归档。
