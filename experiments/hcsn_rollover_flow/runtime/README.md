# Rust 共享编码器回放

[库内驱动](../../../codex-rs/hepta-neuron/src/hcsn_rollover.rs)接受两种冻结窗口。[示例](../../../codex-rs/hepta-neuron/examples/hcsn_rollover.rs)以相同代际实例化原有的 `MultimodalStemProjectionV1`、`SharedEncoderOwnerV1` 和两个消费者。每条样本只编码一次，两个消费者拿到同一个切片。示例中模态投影是恒等阵，已缺失的槽位由 stem 补零并提供缺失掩码。网络看到零填充，缺失信息不作为可训练输入。每条窗口重置两个层的快慢变量和滞后输入。该驱动可由调用方选择，未注册为默认后端。

- 模型文件以 `HXRFL001`、1 字节任务号和 7 个零字节开始。音视频为 0，运动为 1。后接 4096×8 个三次 Hermite 系数、第一层与第二层矩阵，均为行优先小端 f64。每层 24 维，输入行依次为当前、上一拍和常数 1。区间宽度 1/256，定义域为对数余量 [−8,8)，风险系数 1.5。模型需从可信来源独立取得文件 SHA-256，参数范围检查只能约束数值。
- 独立读出以 `HXRHD001` 和相同格式任务头开始，再附加 32 字节编码器摘要、73×类别数个 f64。读出绑定打开时的代际和编码器摘要。模型与读出分别钉住摘要。特征和输入为 Q24，内部递推为 f64。
- 示例输入每条先写在场位掩码，其后是逐模态时间优先的小端 i64。音视频为 2×12×10，运动为 1×8×12。缺失槽必须全零。每条输出 72 个小端 i64 和 4 或 6 个小端 f64。
- [测试](../../../codex-rs/hepta-neuron/tests/hcsn_rollover.rs)包括首拍脉冲响应、无效请求与失败后状态、错代际、错摘要、内容与尺寸异常。定点特征的逐项对照来自独立 NumPy 批量计算。这里固定 [adaptive](../adaptive/) 的旧验证选择，和 [joint](../joint/) 的统计融合是不同模型。

从 `codex-rs` 执行以下命令。R10 为含 `model/clips.u8` 与 `transfer/har.npz` 的本地输入目录。

```sh
just test -p codex-hepta-neuron
cargo build --release --locked -p codex-hepta-neuron --example hcsn_rollover
cd ../experiments/hcsn_rollover_flow
OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 python -B -m runtime.replay "$R10"
```

[回放结果](replay.json)共 4,567 个窗口，含 540 对音视频的全输入、只听和只看三个版本，另有 2,947 个动作窗口。328,824 个 Q24 特征逐项相等，相对未量化网络最大评分偏差 4.08×10⁻⁷，全部分类保持。分别答对 306、303、134、2,730 条。只看时仍用全模态模型，零填充造成明显退化。各组还单独修改第一类偏置 1/32，确认旧摘要及重算摘要后错绑模型均拒收，特征不变、分数只变指定项，复原文件后全量输出逐字节恢复。实验进程重新加载文件，未更改线上模型，也未测试在线并发热更。
## 有内生反馈的独立双读接收器

同一个 crate 还导出[报价与双读映射](../../../codex-rs/hepta-neuron/src/hcsn_rollover/relay.rs)。本组件在 $\kappa=.001$ 的固定标定上接收两个单位基载报价，返回连续写入幅度和分别对两个报价的导数。[不变区证明](../moving/TRANSPORT.md)要求指定时刻、初态及容许误差。Rust 函数只负责数值计算，不能独自推断发放相位，也不从接收器代数推断发送端动力学的可靠性。上节的旧冻结分类模型与该接收器分别调用。

从研究根目录执行 `python -B -m runtime.relay ../../codex-rs/target/release/examples/hcsn_rollover`。示例的 `--relay` 模式每行四个小端 f64，依次是两个余量和两个相对读数误差。返回两个实际报价，随后依次给八次幂与十二次幂的幅度和两个偏导。[独立回放](relay.json)包括 24,582 对数值轨迹观测、4,096 对阈值附近的状态和一对静息读数。两路附加相对读噪均不超过 .05%。对 Python 参考，幅度最大绝对误差低于 $3\times10^{-14}$，偏导最大误差低于 $1.5\times10^{-12}$。异常长度与非有限值输入拒收，不返回半份结果。
