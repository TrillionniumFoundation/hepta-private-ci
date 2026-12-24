# 共享匿名映射 v2：有界短读修复通过实际资格

唯一 H1a2a57c76d6-d253-16f4b 实际退出 0，输出完整持久、终态确认、stdout 57 B 与 stderr 0 B 均到 EOF。

- 36 个预定案例、62 项检查全部通过，包括原 24 分类例、3 整合例、8 个真实生产读取器 IO 对照和真实共享映射 pair。
- 8 个 IO 对照合计 4,364 次固定 mock read。它们覆盖合法短读、原 8 MiB 边界与越界、空 EOF、read 次数上界、read/close 首错、close 单独失败及 deadline。
- 真实 pair 为当前进程拥有的 2 MiB 与 4 KiB 两次 mmap；共享非执行权限、同一实际 backing device、不同 inode、两次 map_files 链接和关闭均通过。
- 三份完整原始 maps 均为 12,146 B、109 行，本次三份相同；全部 6 件原始输出按原字节保留。MANIFEST 的 84,390 B 统计不包含 manifest 自身。
- 152 项源码与运行时身份在运行前后相同。结果记录的 0.07735894992947578 秒截止于 RESULT 写入前，仅为本地资格窗口，不是模型推理速度。
- 本地机器实际 kernel release 为 `7.0.0-44-generic`；原 Colab 旧失败映射不能由本次本地 pair 追认。完整新 Colab profile 将绑定这版通过结果，完整 checkpoint 与实际文本仍须其独立运行结果。
- v1 的真实退出 1 与原件继续保留。本次未执行模型、网络下载或音频任务。
