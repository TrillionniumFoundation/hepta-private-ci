## 问题

Agentd 的三个 native terminal capture 集成测试需要运行真实 codex binary。Bazel 已声明这个跨包运行时依赖，但 Cargo CI 的显式运行时构建清单遗漏了 Agentd；已保留的一次原生完整包结果因此在这三个测试的启动阶段失败。

## 改动

将 codex-hepta-agentd 声明为 codex 的运行时消费者，并把经过原构建 helper 校验的 codex 路径同时传给 CARGO_BIN_EXE_codex 与优先级更高的 HEPTA_COGNITIVE_TEST_CODEX_EXE。CI 仍只运行被选择的 Agentd 测试，CLI owner 的测试不被扩大选中。just test 入口自身不新增隐式构建。

## 验证

RuntimeBinaryTests 共 10 项通过，包括 Agentd 的真实 CI dispatch 流程回归：选择包、请求唯一正确 binary、传递实际 fixture 产物路径、覆盖继承的旧 override。该 Python fixture 模拟 Cargo，因此不声称这是原生 CLI 构建。just fmt 已退出 0；仅测试方法声明发生格式换行，格式前后 AST 相同，格式后未重跑行为测试。

候选最初在 ec8844c4a4e7ad89dd8b26ecf22407c174db07db 树验证；已逐字节确认修改的两个文件、CI caller、nextest wrapper、Python 配置/锁、justfile、Agentd 实际 binary resolver 在当前 main 7b19b2269f57776d464d0f5364dd601a2765ba2b 均相同。此 PR 直接基于 main，只提交本修复及原件，不合入 ec884 分支上的其他开发。

同一 B1a 原 22 个源码不变的实际 CLI build 与三个原失败 targets 正在独立验证。原 412 pass / 3 setup failures 的完整包结果保留，后续结果独立追加，不改写原记录。
