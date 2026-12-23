# 八上下文联合 law 与接受记录接口

`verify_batch(read_file, prefix, packets)` 使用已经独立绑定的八个 packet：每项包含 `index`、16 字节 `mask_f32`、四个完整 decoded target 三元组，以及四个 `target_sha256`。packet 必须保持原 manifest 顺序。helper 依次读取 `tree_00.json` 到 `tree_07.json`，每个 batch 新建且只共用一个 public-history 字典。

八个树返回的 73 原子按原顺序拼接，必须得到 584 原子、总整数质量 8192。helper 使用原 `json.dumps(..., sort_keys=True, separators=(',', ':')).encode('ascii')` 精确构造 `interval_input.json`；这个文件没有尾部换行。即使 JSON 语义相同，追加换行或改序也会触发原字节绑定失败。

原 interval 报告必须符合原 schema、输入 SHA、eta=1、192-bit producer grid、原子数、总质量、Q32 support minimum/maximum、端点和精确 width。width 不得超过原 `2^-100`；interval 必须留在 support 内。随后调用独立 `audit_interval.verify_record`，要求原 CE 区间包含独立有理数包围。八个上下文先合成分布再算 CE，不能平均各上下文 CE。

`summary.json` 的七个 exact expectation 和四个 modality quality，由八个 per-tree `/1024` 期望取均匀平均重算。原 call counters 与 8 initial、608 head、72 policy、64 advance 的固定树结构核对；`phase_rows` 允许 0 或 8，由外层 driver 再与实际 arm 绑定。真实调用次数、墙钟和 interval work counters 仍是保存记录，不是本读取器重新执行的工作。

返回对象含 `original_endpoints={'lower': Fraction, 'upper': Fraction}`。它是唯一保留 Fraction 的字段，供决策门计算使用；写 JSON 时应由 driver 转成原有理数 pair，不能转为 float 后再决定是否接受。其他 exact summary 指标与独立区间均保留整数／字符串表示。

`verify_improvement(old, new, saved_gate)` 的 `old`、`new` 均传入上面的 `original_endpoints`。helper 精确核对

\[
d=L_{new}-U_{old},\qquad m=2^{-32},\qquad accepted\iff d>m,
\]

以及保存的 `unquantized_ce_gain_lower=d-m`。恰等于门槛时必须拒绝。保留／拒绝后究竟采用哪个 checkpoint、四轮是否完整以及 eval 是否在之后，属于外层 driver 的责任。

第一次合成资格完成 16 项检查，原回执为 `BATCH_SYNTHETIC_FIRST_RUN.json`。测试只构造标准库假媒体和完整树，没有导入 producer、Torch 或读取自然数据。其中八上下文一半具有质量 1、一半具有质量 `3/8`，三种深度的手算质量为 192、156、676。期望联合质量 `11/16`、费用 `1069/4096`、净收益 `1747/4096`；联合 CE 使用独立 120 位 Decimal 指数／对数对照，并与八个 CE 的平均明确区分。它是读取器资格测试，不是新的模型质量实验。

原 centered partition 端点只检查合法范围和原结构；本 helper 不重新执行 producer 的 192-bit partition 算法。独立数值结论针对完整 CE 包围。head 来源、神经元状态轨迹和真正 target-free 执行顺序同样不能由这些汇总字节独立重放。
