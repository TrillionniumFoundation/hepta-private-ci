# 固定公开程序重放：独立只读审查

**结论：当前 helper 可以作为固定已发表程序的重放入口；不能称为完全没有接触 F 输入的实验。** 本审查没有运行 fetch/replay、测试或 h，也没有读取 raw 测试样本、修改 helper 或冻结 reader。

审阅 helper SHA：`c6cda8ae250ba217cbf9ed6218be7b0681dfafe6ccf306cdde605e010ba76392`。上游 checkout 为 `297c24db4b63c09a78d3552ac5f90865eaf95c9a`，tracked diff 为空。已直接读取原程序并验证 6,851 B、SHA `b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320`。

## 来源与调用

HF revision 固定为 `4c27541829737b8a4c438634d12792043409706d`；上游先检查 SHA256SUMS 自身的固定 SHA，再逐文件验证。RAW 来自固定 SCAN commit `c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f` 并逐一检查 SHA，缺损文件阻止后续 replay。load_instance 核对 base/forward，scan_experience 复核既定 primitive 与 64 条 old evidence，helper 再核对 session 的 experience 摘要。

replay_session 在运行前核对 program/base/已发表 child，按原 session limits 应用 deltas；helper 要求 child 完全同 SHA 且变化 257 参数。它没有调用 example.run、test_rows 或冻结 read_final。实际原程序只使用 NumPy、layout、experience 和 student forward，没有新 LLM、优化器或独立文件/网络读取。runner 为 2 线程、4 GiB 地址空间、默认 300 秒 wall limit；这不等于允许任意新生成代码无隔离运行。

## F 输入及指标边界

RAW 下载包含官方 test 文件的字节校验，不能称 F 文件字节完全未读。固定程序还对**全部 jump-free grammar**做无标签 forward，以模型自身 identity margin 的最小值构造 `b=0.9*m_floor`，直接决定 head bias。按上游 split 定义，这覆盖 public old-F 命令：其输入和模型自身预测参与了偏置构造，是无标签输入层面的 transductive 使用。

jump 组合 `cs[::8]` 及替换命令也做 forward，可能覆盖 public new-F；但此版本的 asymmetry、a_hi/m_lo 仅作日志，没有进入最终 b 公式。本审查不计算重叠数量，也不打开 F 切分。

因此 `frozen_F_reader_invoked=false` 与 `final_comparison_metrics_computed=false` 两个窄声明正确，不等于零 F 输入/forward。主代理已改窄 docstring。64 个 C 候选完整验收、选择冻结和参数身份校验完成前仍不得调用 frozen F reader；这个 helper 不授予该许可。

## 运行与回执注意事项

- replay_session 的固定 work 目录是 create-only；若在目录创建后中断，即使没有最终 receipt，直接重跑相同路径仍会失败。应先核对并保留已有产物。已报告的 RAW ENOSPC 发生在 replay 前，不是 HTTP 来源错误或程序数学失败。
- script_sha256 在 helper 末尾读取；若运行中编辑文件，它可能描述结束时文件而非启动代码。建议入口保存摘要并在写 receipt 前核对未变。program/child 的独立固定 SHA 检查仍成立。
- deltas 位于 `runs/r21_public_replay/replay/run/out/deltas.npz`，与 frozen reader 的目录模式相容，reader 仍会重建并核对 child SHA；不必另存完整 child NPZ。
- receipt 可额外显式列 HF revision、SHA256SUMS SHA、SCAN commit、program/expected-child SHA；当前固定源码和逐文件校验已绑定这些来源。

这是静态身份与代码审查，不是成功重放、F 评价或新泛化证据。
