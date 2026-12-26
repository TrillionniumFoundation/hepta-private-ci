# HIA 接口与验证环境补核

日期：2026-12-19。所有原始返回保存在 `HIA_CAPABILITY_REFRESH_20261219.json`。本次调用仅为发现与读取；没有调用 candidate、emit、evaluate、adopt 或 process_start。

## 完成读取的直接后端

catalog SHA256 为 `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`，后端 profile 为 `hepta.hia.program.direct-linux-x86_64.v1`。完整 backend artifact 已读完，next_cursor 为 null。

该 profile 的外部ABI仍为整数/布尔标量输入，最多一个标量或unit结果；目标为 x86_64-unknown-linux-gnu。完整列出的操作码包括整数、布尔、借用、缓冲区和链结构，没有浮点、exp、log、CDF或GPU指令。self_hosted=false，universal_backend_refinement_proved=false。这些结论仅适用于这次实际读到的直接后端，不能外推全部HIA源码或其他后端。

因此，新的HCSN浮点批量算子尚不能直接作为该profile的现成外部ABI使用。可行工程方向包括有明确误差与范围的定点核，以及经过另外资格的浮点/向量接口。内部q坐标减少反解往返及概率误差传播界能帮助设计数值预算，但数学变换没有自动增加后端指令或执行授权。

## 一个未闭合的语言资源读取

读取本次发现的 v8 language artifact 时，接口返回 `HIA_OPERATION_UNKNOWN`，指向 x230 上原 job `1a283d9c503-774e-1d3b`，并要求观察原请求而不创建替代执行。随后对该原 job 读取状态，远端报告其私有 job 目录不存在。

本报告保留该 unknown 与缺失目录观察；没有把它解释为成功、无执行、零成本或当前任务已获得完整语言资源。已经完整读取的 backend artifact 可以支撑上一节的profile结论，这个未完成语言页不能支撑更广的语言能力结论。

## 计算入口与本地通用检查

同次 host_list 实际列出 ai395、desktop、mac、main、pocket4、rog、x230；未直接列出 Colab/Kaggle 别名。别名清单不等于整个外部notebook资源目录，也没有被当成这些资源不存在的证明。原Colab T4任务结果继续按已恢复的原证据使用。

仓库 AGENTS.md 要求运行 `just fmt`。本地实际尝试退出127，原因是 just 不存在；cargo --version 同样退出127。本轮没有修改Rust源码，研究的Python资格与独立数组审核已经按各自协议执行，但不能把它们记为完整Rust格式化或全仓CI已通过。

该补核记录能力与证据范围，不修改运行时策略、权限、受保护分支或生产采用状态。
