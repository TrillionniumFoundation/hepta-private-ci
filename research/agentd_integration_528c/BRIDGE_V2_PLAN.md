# V2 原生事件回放约定

2026-12-29 UTC。合并基础 0e3508bdff2d0590f860d964dd996c461ddb6b00，取 #8837 的 33bba80b12c59252c0a544206e8dcd4419bf9bd6 下 tools/hcsn/editing_continuation_20261228/native_bridge 子树，唯一另改的文件是其中 rust/Cargo.lock，Git 对象 bdf5fbfde4f7357cafa1e6bae79ceb95560aa18f。对比原锁新增 18 行，包含 Neuron 新增依赖，不降级 proc-macro2。两次 just bazel-lock-update 均成功，主 MODULE.bazel.lock 未变。Cargo 的独立解析、编译和链接另经 locked、offline 验证。合并树固定后，Rust 4 项与 Python 5 项文件读写控制均首次通过。Linux x86-64，Rust 1.96.0，nextest 0.9.151。

在 V2 数值执行前冻结以下复核。使用 6f9c1d5 的 research/hcsn_continuation_20261228/editing/native_bridge/fixtures。原响应 native_qualification/stdout.json 的 SHA-256 为 082544957ad3707e6afe7b6a4581553c7a722be0cf70706bbffcfabb6a793ae7，CASES.json 为 3224d37b9ef94dabdcc7b0d9ca8827947038382ad471ba00f31208db53a17f71。原 tiny 和 0.1B 一律回放，不新增 body 事件。仅对保存的 hidden / ACT 及来源重做原生消费、投影和拒绝检查。

已冻结 307 个仓库文件，逐项摘要清单 SHA-256 为 5fdea7faf1142795ec2c809131424f33f7f9e220abf870fff550abb836dd9df1。独立 Rust 数值程序 SHA-256 为 313fb1423e09ce6a8dfb6fd6d5b4fb942f12ff05175d19b674ef2e40391878bb。含程序在内共 308 项绑定。执行端本地路径保留在私有机器。V2 outer.py 用计划 eac636fdf1fa5cfecbccadc5b73c2ab30774062ef5f08fb54679338d5c7633d3，仅一次子进程。禁止优化解释器和自动重试。先核验测试 JUnit 与来源，执行后复核来源、退出码、完整终态、45 项检查和 16 行有序输出。

除顶层 schema 由 v1 变为 v2 之外，比较排序键且无空白的 JSON 规范字节，检查名、次序、浮点值和完整输出均须相同。若有差异，保留该次原始结果，分别记录执行状态与差异索引，不据观察放宽标准。回放通过也只说明冻结输入上的一致性。不授予产品授权、真实用户收益或结算资格。
