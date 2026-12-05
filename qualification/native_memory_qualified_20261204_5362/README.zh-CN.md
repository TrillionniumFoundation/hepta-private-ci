# Native → Memory / Replay：已完成的有界资格

本目录记录新的 recovery-v2 实现及其实际执行结果。旧临时目录丢失前的未测草稿、旧 hash 和旧独审没有被继承。

**四个新 Memory 用例与一个实际 Agentd/App Server 集成用例均通过，最终 scoped fix/fmt 后全部源码字节保持不变。** 这是显式 Native observation 保存与当前 Replay 读取的资格，不是整个 workspace、完整 teacher 轨迹训练、ModelUpdate、模型采用或 PoUW 的资格。

请先读 [实际结果与边界](RESULT.zh-CN.md)，再核对 [精确源码与测试清单](QUALIFIED_SOURCE_AND_TESTS.json)、[完整 native 到发布映射](SOURCE_PUBLICATION_MAPPING.json) 和 [归档分片清单](native-evidence/PARTS.json)。归档含 59 项，SHA-256 为 `fbc2e0e26b435e19c739636306f4249aaa3133dd56c670ad83d8a38f1f0ecb97`，保留原命令、日志、JUnit、完整 source identity、独立 CLI 构建来源和 controller；没有用事后文件冒充原生输入。

[执行前设计](DESIGN_BEFORE_NATIVE.zh-CN.md)、[执行前独审](INDEPENDENT_SOURCE_REVIEW.zh-CN.md)、[格式差异独审](INDEPENDENT_FORMAT_REVIEW.zh-CN.md) 和 [CLI 前置核查](CLI_FIXTURE_AND_FORMAT_PREFLIGHT.zh-CN.md) 保留了当时“尚未运行”的历史状态；执行结果以本目录 RESULT 与原 receipts 为准。
