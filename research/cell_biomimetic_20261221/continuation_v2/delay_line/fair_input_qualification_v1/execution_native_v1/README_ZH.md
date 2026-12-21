# 原 fair 输入的 ring delay 原生资格

单次运行 PASS：8 条唯一 seed 首序列，1,024 PUSH + 1,024 READ，RESET 为 0。992 次有效读出逐项精确，32 次历史不足正确；160 个原 family/capture 标签复用相同 native readout，未增加调用。8 是统计单位，4 个 family 共享输入、5 个 capture 共享前缀。

进程为 1a2998279ca-d253-48b7，原冻结源码未改，native returncode 和 wrapper returncode 均为 0。完整帧的另一次只读审计也通过：4,096 条 before/after 记录、全部 212,992 个 output 字节，未载入原库、未导入原 oracle/generator、native_calls=0。

实际 f0 累计 2,795,273 ns；含读入、oracle、guard、trace 的循环为 103,453,189 ns；整个资格进程计时为 469,706,281 ns，进程峰值 RSS 49,770,496 B。CPU 时间可包含进程内多线程；这些成本没有配对基线，不构成 HIA 速度优势。

EVIDENCE.tar.xz 的有序分片完整保存全部 200 个实际科学文件、8 份输入快照、完整原始帧、最终 checkpoint、冻结脚本、原 .so/object/build receipt、原科学源及恢复记录、父子进程与 stdout/stderr。ARTIFACT_MANIFEST.json 逐文件列出来源/字节数/SHA。ARCHIVE_VALIDATION.json 记录全部成员读回与分片重组核验，新增 native 调用为 0。

PUSH 后 lag0 是当前事件，lag4 对应原左极限目标 u[n−5]。原 MEM family 的 RESET 没有传给 delay ring。本结果只闭合原 8 条保存序列首行的有限 delay4 数值需求；未重新拟合 readout，未比较同容量全任务优势，未完成 durable owner/生产 adoption，未证明 RSI。
