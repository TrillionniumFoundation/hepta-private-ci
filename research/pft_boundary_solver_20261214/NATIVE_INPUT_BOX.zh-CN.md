# 原生 CellHead 显式输入盒输出域检查

本增量只分析一个已存在的原生 head 在 owner 显式声明的特征盒内是否触发 `OutputRangeViolation`。它不安装模型、不改变 encoder，不把盒覆盖真实服务输入域当成已知事实，不改变 `CellHeadV1.evaluate`。

## 已有接口核对

读取当前 `hepta-private-ci` 的 `shared_encoder.rs`：`SharedEncoderOwnerV1` 持有 encoder digest、generation 与实际 driver；每批调用验证请求/输出 digest、代次、全局 ±8Q 数值范围。它没有声明具体服务域覆盖或每坐标更窄上下界的现有接口。`SharedFeatureBatchV1` 提供这些 owner 绑定和实际 feature vector。

因此这里采用纯 checker 加独立显式声明类型，没有给已有 owner 擅自添加隐含能力。`CellHeadInputBoxV1::from_encoder_owner` 直接读取真实 owner 的 digest/generation，要求调用方明确给出 `domain_claim_digest` 和每坐标上下界。digest 只绑定声明身份；其真实含义与覆盖证据仍在 owner。不会自动创建默认 ±8Q 盒，也不会从少量已见样本推断全域覆盖。

## 数学结论

令 Q=2^24，原生允许输出词的绝对值上限 M=8Q。每行具有权重词 p_i 和 bias 词 b，输入词 a_i 位于闭整数区间 `[l_i,u_i]`。原生先完整计算

\[
 A=bQ+\sum_i p_i a_i,
 \qquad s=\operatorname{trunc}(A/Q),
\]

只在最后除以 Q 一次，负值向零截断。

因为输入域是各坐标区间的直积，累加器的极小与极大值恰为

\[
 A_{\min}=bQ+\sum_i\min(p_i l_i,p_i u_i),\qquad
 A_{\max}=bQ+\sum_i\max(p_i l_i,p_i u_i).
\]

每个极值由相应整数角点取得。函数 `trunc(A/Q)` 在整数 A 上单调，因此输出的精确极值就是 `trunc(A_min/Q)` 与 `trunc(A_max/Q)`。action/value 的完整盒域通过当且仅当

\[
 A_{\min}\ge -(M+1)Q+1,
 \qquad A_{\max}\le (M+1)Q-1.
\]

uncertainty 还必须非负，其完整条件是

\[
 A_{\min}\ge -Q+1,
 \qquad A_{\max}\le (M+1)Q-1.
\]

不能误用 `A_min>=0`：例如 `A=-Q+1` 的原生 uncertainty 输出为零，仍合法。也不能直接要求 `|A|<=MQ`：`A=MQ+Q-1` 的原生输出仍为 M。使用 ceil/floor 或对每个乘积先除 Q 都会改变这些边界。

若实际 encoder 的可达特征仅为盒的子集，通过是覆盖该子集的充分条件；失败只说明盒中存在违规角点，不证明该角点可由真实 encoder 产生。相反，一个真实 batch 落在盒外，也不能单由此判定 head 必然输出失败。

现有 head 和共享 encoder 的输入/参数上限保证任意累加器前缀绝对值不超过 `2^66+2^51`（4096×(8Q)^2+8Q²），远小于 i128，除 Q 后也小于 i64。实现仍使用 checked i128 乘加，防止未来扩大契约时静默沿用这个证明。

## API 与结果含义

- `CellHeadInputBoxV1` 是不可变、无默认值的 owner 声明；canonical digest 同时绑定 encoder、generation、domain claim、长度及全部上下界。
- `require_batch` 独立检查一份实际已编码 batch 的 owner/代次、宽度与盒内成员关系；它不调用 driver，不替代 head 自身的 Cell membership 检查。
- `check_cell_head_input_box_v1` 对每个 action、value、uncertainty 行返回精确最坏 accumulator 和原生输出词。结构/绑定错误返回 Err；数值域失败返回完整 `Ok(report)`，其 `output_domain_holds()` 为 false。消费者必须检查这个布尔结果。
- `output_domain_holds()` 只给出数值输出域结论。若 owner 没有证明覆盖，或当前 batch 没有通过既有 binding/Cell membership，不能把它解释为所有 `evaluate` 都成功。也没有动作质量、拒答概率或生产采用结论。

## 原生源码与实际测试

代码已整合为 [cell_head_box.rs](../../codex-rs/hepta-neuron/src/cell_head_box.rs)，相邻 [测试文件](../../codex-rs/hepta-neuron/src/cell_head_box_tests.rs) 通过真实 owner 和原生 consumer 对照。`lib.rs` 已声明私模块并显式导出：

```rust
pub use cell_head_box::CellHeadBoxErrorV1;
pub use cell_head_box::CellHeadBoxReportV1;
pub use cell_head_box::CellHeadBoxRowKindV1;
pub use cell_head_box::CellHeadBoxRowV1;
pub use cell_head_box::CellHeadInputBoxV1;
pub use cell_head_box::check_cell_head_input_box_v1;
```

九个聚焦 Rust 测试覆盖：ridge 输出 18 的具体反例、正负允许输出词的一词边界、负 uncertainty 截断为零、先完整求和再除、全部 action/value/uncertainty、24 个整数盒点对实际原生消费结果的穷举、构造拒绝与 digest 绑定、head/batch 身份错配，以及最大 4096 维累加器。

已通过 HeptaRuntime 在 ROG Linux 对固定提交 `39bc0180232acf033cd6ea1ca5d2d5093509c187` 实际执行 `just test -p codex-hepta-neuron cell_head_box`：**9 passed、0 failed、318 skipped**。nextest 测试段 0.010 s，含编译和 runner 为 4.084 s。随后 `just fix -p codex-hepta-neuron` 与按 `c43def49cfc0cd4bc1a6e681094d55411c7a9865` 比较的格式化均 exit 0，只有两个新 Rust 文件的格式变化。按仓库流程，没有在纯格式变化后再跑测试。完整源身份、日志和状态保存在 [validation/box](validation/box)。

独立 Python 边界枚举只验证整数不等式和原生截断的数学关系；它与上述实际 Rust 编译和消费测试分别记录。

## 独立精确枚举协议

[qualify_box_integer_bounds.py](validation/box/qualify_box_integer_bounds.py) 是标准库小验证程序。执行前固定内容如下：

1. 对 Q=1,2,3,4,7,16、M=0,1,2,8，枚举包含全部临界边界及外侧的整数累加器，核对 signed/uncertainty 不等式与 Fraction 的向零转换一致。
2. 对全部二坐标权重 `[-2,2]^2`、bias `[-2,2]`、固定非对称整数输入盒的每个格点，比较角点公式与全格点精确 Fraction 输出范围。
3. 在真实 Q=2^24、M=8Q 下单独核对 ±(M+1)Q 及 −Q 邻近的一词边界。
4. 输出原始分母、源码 SHA、耗时与通过状态；不报告训练或推理加速。

执行结果另写 create-only JSON，不覆盖同名历史结果。
