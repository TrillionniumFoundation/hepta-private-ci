# Gamma 严格默认入口 R1：确定性兼容重放通过

## 实际结论

新 launcher 的正向科学路径已执行一次并通过。真实外层 exit 0、默认驱动 exit 0，RESULT/CLOSED 完整，FAILURE 不存在。此前 13 个合同 fixture 保留为独立结果；本次新增原科学驱动调用 1 次，不能记作科学调用 0。新随机样本、拟合和 provider 作业均为 0。

本次只重用原六条固定轨迹与固定权重，验证新入口对原面板的兼容性，没有据结果更换候选、门槛或预算，也不构成算法提升或新任务族资格。

## 完整产物等价

原 208 行 records 文件与新文件逐字相等。原、新 NPZ 均有精确 12 个 NPY 成员，无重复成员且 CRC 全通过；每个成员 8352 字节，12 个成员完整字节相同。ZIP 压缩容器的时间字段不作为等价要求。

原、新完整科学 RESULT 只排除 environment 与 elapsed_seconds 两个字段后，规范 JSON 字节完全相同；其余字段没有删减。这绑定原六轨迹、12 forecasts、6708 Fraction 坐标、九 gate 与全部中间科学结果。九 gate 均为严格 bool true，aggregate 一致。

最后的真实 CLI receipt 报告 original_driver_executed=true、candidate_namespace_loaded=true、accepted=true，并绑定 19513 字节科学结果，SHA256 为 3f2fbb467307cf5e3f7e704e1e1802d2bc41f67db0711e1c81512784c3b1650c。它没有使用 --check-saved 代替正向运行。

兼容 RESULT：2804 字节，SHA256 5eca8a837847baa76fa274ab174c34cc2ee409c1900894d5d1ccdfb38c6bba16。CLOSED：2843 字节，SHA256 b897c6e517a8f5dac20c4579fdc81a9a36e02a403b950dd0ff399be0ae8253d9。外层独立核验其 18 个成员；后续只读脚本再次比较原 records、NPY 成员与科学 RESULT，没有导入候选或再次执行模型。

## 来源和保管

科学源固定在 3592f31160b76e54cc8d7ef9636b06363aa2a346。launcher 仍为此前 13 项合同 fixture 的同一 6136 字节源码，SHA256 5b92bc7202d94da415d9dd626cadfa07638cd11c8375be370fdca36c32c810da。

原 11 输入、work 中 8 来源文件前后身份不变。实际 Python3.12.16、NumPy2.3.5、SciPy1.17.0 版本与旧报告一致。3307 个已冻结环境文件及四个完整包目录文件集合在执行前后相同；完整路径、请求和 inventory 保留在私密证据中。不能据版本字符串相同补造旧运行的逐库身份，也不称完整操作系统已被封闭验证。

未派发的 R0 保留。本次 R1 只增加每个输出普通文件的读/hash/fsync，随后同步 CLOSED、work/output 及父目录，并保留末尾墙钟/字节门。实际这些调用均返回成功；这不等于独立硬件断电试验。

## 实际资源与计时边界

| 读数 | 数值 | 范围 |
| --- | ---: | --- |
| 原驱动内部 elapsed | 5.148521378 秒 | 原源码计时，不含导入、部分检查和最终 RESULT 写出 |
| 默认驱动完整子进程墙钟 | 6.603613672 秒 | 启动前至退出并同步日志 |
| 子进程 user CPU | 6.267937 秒 | RUSAGE_CHILDREN 前后差值 |
| 子进程 system CPU | 0.197955 秒 | 同上 |
| 子进程峰值 RSS | 72816 KiB | 唯一默认驱动子进程 |
| wrapper 检查计时 | 8.672221151 秒 | 不含末尾 summary/manifest 写入 |
| 实际外层计时 | 9.061569238 秒 | 含外部启动/日志同步，不含随后 CLOSED 复核及外层终态文件写入 |

预算保持 CPU 60/65 秒、地址空间 1 GiB、子墙钟 75 秒、父墙钟 85 秒、外部 90 秒加 3 秒终止宽限；总输出 8 MiB、每日志 1 MiB。自动重试 0。不同计时截点不应混比，不能据此宣称算法加速。

## 能力边界

本结果关闭严格 launcher 正向执行原面板的兼容缺口；旧裸 qualify.py 的退出语义仍保留，后续消费者应采用严格入口。它不认证任意外部结果，不授予 owner、HIA、模型采用、默认 Agentd 或 RSI 权限。

原 Colab 投影任务继续使用其原身份且仍为 UNKNOWN；本次没有重投或占用它。公开包提供代码、科学原产物与去操作标识摘要。实际原请求、完整环境、外层回执及历史草案保存在私密证据。
