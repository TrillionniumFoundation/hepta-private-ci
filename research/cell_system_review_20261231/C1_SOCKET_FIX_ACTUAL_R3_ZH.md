# Canonical test parent 与 macOS socket 修复：实际资格

日期：2026-12-31（America/New_York）。

修复五处 fixture 的 canonical parent 后，原 12 项执行实际 11 PASS、1 FAIL。剩余失败来自 macOS 的 control socket 路径长度。第六处改动只在 macOS 使用原项目已有的短 `/tmp` 临时父目录模式；保留 TempDir 生命周期、canonicalize、0700 权限、完整 Agent 身份和原断言，其他平台保持原临时目录实现。

新的 R3 从完整固定源及六个候选文件复制出独立工作区，使用空构建目录，并继承原 TMPDIR。`just fmt` exit 0、没有更改六个文件；唯一指定用例 `objective_input_replay_keeps_real_provenance_and_current_explicit_permission` 实际 PASS 一次，选中失败/跳过 0，315 项是未选中用例。test exit 0，原 HeptaRuntime outer exit 0 且完整输出已保管。nextest 为 0.815 秒，含新构建的 test 为 482.739376 秒，整个 wrapper 为 493.537325 秒。

根直接读回原 JUnit、test receipt 和外层终态，并核全部六个受测源 SHA 与冻结候选相同。原 10,807 文件源库存前后相同。六个修改文件在发布前也与完整 main 的对应父字节精确吻合；它们是测试 fixture 修复，不改生产路径或降低 owner 校验。

原 12 项的 11/1、旧 R2 cache preflight 的 0 测试及本 R3 的 1 PASS 分别保留，不写成一次“12/12”。该后续消除了已定位的 socket 失败原因，尚未把整个当前 main 全仓重跑。细节见 [RESULT.json](c1_socket_actual_r3/RESULT.json)。
