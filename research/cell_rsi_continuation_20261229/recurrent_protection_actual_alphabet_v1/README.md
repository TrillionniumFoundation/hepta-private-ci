# Actual finite-alphabet HCSN, fixed CPU experiment v1

本包执行一个预登记的单层 d=2 HCSN 实验：固定符号 a/b、完整初始 b/readiness、F32 存储后的下游 head 编辑，以及 F64 实际前向。四个场景为 a64、b64、ab、ba；不搜索参数或训练。

- [PROTOCOL.json](PROTOCOL.json)：固定参数、词序、阈值和实际调用预算。
- [runner.py](runner.py)：直接调用原 affine_coefficients 组装 A_u/C_u，比较真实状态、hidden、head，并构造共同数值空间。
- [SOURCE_FREEZE_V1.json](SOURCE_FREEZE_V1.json)：5 个冻结源文件及精确 SHA。
- [pinned_upstream/model.py](pinned_upstream/model.py) 与 [config.py](pinned_upstream/config.py)：固定 7fe 来源的字节原件。
- [STATIC_PREPARATION.json](STATIC_PREPARATION.json)：运行前只做 AST/JSON/依赖 SHA 检查的历史记录。
- [RESULTS_ZH.md](RESULTS_ZH.md)：唯一实际执行、原始结果身份、解析机制及适用范围。

唯一 ROG 执行通过 15 项具名检查，实际完成 8 次 forward、264 个 token 步。a64/b64 和 ab 在预声明容差内保留，而 ba 最后一步 head 偏移为 -0.0016776405739327982；共同特征空间拒绝该候选。

`runner.py --output FRESH_DIRECTORY` 会拒绝覆盖已有目录，保存结果及可用的完整 NPZ 轨迹。冻结协议与原始结果不随本 README 的补充改写。数值秩、固定源实数解析秩、有限 64 步浮点观察、F32 存储后 F64 执行在结果文稿中分别解释；没有无限浮点、生产安装或 RSI 收益声明。
