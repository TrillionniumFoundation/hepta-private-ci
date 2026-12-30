# Kaggle SDD 运输包装 v2 草案

原 v1 source SHA 为 `c8988c9b24c07b3c563b7f326e3f572561497d5e53b8e557fe8f92f4031c675c`，原文件未改。本草案仅供 runtime 审阅；未派发科学 request、未运行 native 或 prepare。

## 两处修正

1. 原科学 driver 的失败结果可能带 `validation=null`。v1 在已捕获资格失败后，摘要构造仍无保护地索引其 `checks` / `candidate_head_digest`，会在 try 外再次失败，缺少预定 summary 产物。v2 将提取改为纯函数，允许结果未生成、validation 为空和部分 runs；保留原 failure，不将缺失检查写为通过。外层 passed 也仅接受 dict 类型资格结果。
2. 每个 ABI probe 与资格调用共用自 outer start 起的 300 s 总预算，预留 30 s 打包时间。ABI 上限仍为 30 s，资格上限仍为 240 s，但每次都取与剩余执行窗口的较小值；窗口耗尽时进入已有失败记录/打包路径。它约束 subprocess 的计划超时，不保证任意文件系统停顿、进程启动或平台硬杀下必定回收产物。

RID 草案改为 `pft-native-sdd-same-binary-kaggle-cpu-20261214-27970-v2`。是否可以创建新科学身份仍由 runtime 在原 v1 正式对账后判定；此目录不提供绕过未决原身份的授权。

## 不变的科学输入

`EXPECTED_INPUTS`、binary SHA/bytes、原 Python driver、三份请求、期望值、prepare 回执及 STATS_PROTOCOL 均与 v1 相同。没有改数学门、误差预算、统计量、候选、编译器或原生源码。

验证仅覆盖纯 summary helper 的失败/成功路径和 mock monotonic clock 的剩余预算。没有调用 `main`、subprocess 或原 driver。首次结果保存为 `helper-tests.first.stdout.txt` / `helper-tests.first.stderr.txt`；其通过只代表这两处运输行为符合草案，不代表 Kaggle 已成功执行科学任务。
