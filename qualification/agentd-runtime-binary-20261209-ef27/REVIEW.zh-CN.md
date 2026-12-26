# Agentd 原生测试所需的 CLI 构建依赖

基于 ec8844c4a4e7ad89dd8b26ecf22407c174db07db。Agentd 的 native terminal capture 三个集成测试使用真实 codex 可执行文件；原测试记录实际在启动前因缺少该文件失败。Bazel 已列出额外 binary，Cargo 的跨包运行时构建清单遗漏 Agentd。

本候选将 codex-hepta-agentd 加入 codex 的消费者，并让实际 CI 测试环境用经过 owner、target、源路径与完整 SHA 校验的构建产物覆盖 HEPTA_COGNITIVE_TEST_CODEX_EXE。原 Cargo test 包选择不扩大，CLI owner 自己的测试不被选择。just test 本身仍不自动执行这个 CI 构建前置。

复用现有 RuntimeBinaryTests 并增加 Agentd 入口的完整 dispatch 回归：从 Git 变更选择 Agentd，构建 codex-cli 唯一 codex target，将产物路径交给原 just test，并覆盖继承的旧路径。10 项全部通过；这些 Python 回归使用原 fixture 的 mock Cargo，因此不能称为原生 CLI 构建通过。实际 CLI 构建与三个原失败目标由独立、原 22 文件不变的 B1a 前置方案执行，结果须单独报告。

修改范围为两个 Python 源文件；不修改 Rust 产品、模型、资格门槛或原红色结果。格式化前的真实源码及测试原件单独保留。
