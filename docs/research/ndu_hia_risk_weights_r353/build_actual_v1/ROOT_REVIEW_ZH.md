# R353 HIA risk_weight7：实际构建验收

唯一构建 H job 1a2c4cda29e-49c7-1c3cf 成功退出，stdout 509 B、stderr 0 B，双 EOF、完整持久终态、无日志截断。完整 82 件指定文件共 2,355,441 B 已由固定版本 102 个 binary pages 逐字重建，所有整文件 SHA 和传输前后 metadata 相同。187 次 metadata 调用含 23 个 INVALID_ARGUMENT 原错误及其同一只读请求复取，均在预定 192 次帽内；没有重新执行构建。

64 个实际部署源与冻结原文一致，12 件必要构建原件全部核实。Core、直接机器码、object、ELF、BUILD_RECEIPT 与 BUILD_STATE 相互绑定；实际 129 工具链身份、31 旧运行时身份、64 源及辅助输入前后相同。运行时加载映射的 before/after 原记录保留，新增 31 个实际加载文件不被表述为完全相同的映射。

新 ELF 为 30,120 B / 036fff1e7ac6f86384515711117261f600b2c98fdc4c3c911d8c14cb9cd39b4b，9 项 decimal metadata 来自原物理产物并与独立文件传输核对。API 实际为 3 assemble、5 verify、2 emit、1 compile；两条 ld 命令均成功、完整双流保留。构建耗时 0.6096747249976033 秒，0 native call、0 candidate image load、0 fallback、0 old menu replay、0 retry。

本验收只允许把这个真实新镜像绑定到单独 Stage 2 固定资格请求。它不声称本机数值已通过，也不把 source verifier、ABI 静态盘点或有限菜单提升为全语言 machine refinement 证明。
