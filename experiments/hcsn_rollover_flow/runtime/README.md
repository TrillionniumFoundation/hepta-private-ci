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
## 可反复写入的隐式单元

[可选的 Rust 槽](../../../codex-rs/hepta-neuron/src/hcsn_rollover/memory.rs)只接受与[隐式训练](../sequence/root.csv)完全相同的重接表。文件为 4,096 行各八个小端 f64，无附加头，SHA-256 固定在库内。由 `Calibration::quiet` 建立静息槽，`Slot::replace` 施加 700 次局部反馈、一次写入和 102 次保持，`Slot::read` 取第一个归一化报价、推进 34 至 38 次后取第二个。失败不提交部分状态。接收器 `receive` 接受两次归一化报价，返回对另一槽的连续驱动及对每次读数的偏导。

该接口仅开放[已证驱动范围](../overwrite/README.md)的存储操作，不接收过渡幅度。这个输入检查属于推理接口。求导对象为实数接收函数，训练循环没有对输入检查、地址或取整求导。一个槽存一个二态判断。调用方提供时钟和地址，不同槽可共享一个不可变表。复算使用单槽顺序操作，未运行并发服务。

从研究根目录执行。脚本在临时目录重建表、生成解码分数、编译同源 C++ 参照并核对输出。

```bash
OPENBLAS_NUM_THREADS=1 python -B -m runtime.memory "$R10" ../../codex-rs/target/release/examples/hcsn_rollover
```

示例 `--memory TABLE` 从标准输入顺序读最多 65,536 条记录，每条为小端 f64 写入命令与一字节无符号读数间隔，返回五个小端 f64，依次为二次观测、接收驱动及两个偏导。整个输入流共用一个槽。九类异常输入均拒绝且不输出部分结果。

[重放](memory.py)采用 $L=65,536$ 档，无外加噪声。依次把每个样本的每个类别强度写入同一个槽。再把第一站全部连续驱动按同样次序送到另一个槽。每站的 23,442 次写入包含 3,763 次低转高、3,764 次高转低，未直接清零状态。两站合计更新 39,335,674 步，逐次对比训练源码的标量 C++ 求值，最大报价差为零。Python 独立复核接收驱动和偏导。[3,847 个判决](memory.json)在两站均未改变。C++ 与 Rust 一致仅是本机抽查，使用者仍需满足误差与时序假设。每次写读占 837 至 841 次更新，不适合把这里的结果解释为已经优于数字存储。

## 使用相邻快读数加速同一槽的覆写

上面的默认接口不变。可显式调用 `Slot::replace_with(drive, Reset::Observer)` 或示例的 `--fast-memory`。一个保持步后，每次由相邻快状态与上一条命令估计慢状态，按[快速控制器](../reset/README.md)选目标与实际驱动。共 120 个清除步，写一次，再保持 102 步。外部仍按 34 至 38 步的间隔读两次，合计每次写读 258 至 262 步。前向模拟自然持有两个状态，控制器没有直接取慢状态作为输入。

[快速回放](fast.json)复用完全相同的两站命令来源与时序。参考 C++ 版本直接测慢状态，Rust 自行估计，两个读数的最大绝对差小于 $6.35\times10^{-13}$。两站合计 12,189,838 步，判决和正确数均与默认控制器一致。表绑定、输入拒收和偏导照常核验。这里测的是无外加噪声的硬件数值表现，额外误差条件由[观测器分析](../overwrite/OBSERVER.md)给出。

[耗时测量](timing.py)将 4,096 条固定合成写读作为一批，含 2,046 个发放输入。以相同字节串运行两个 release 模式，预热后 10 轮轮换先后，用 Python 墙钟计入启动进程、读表、请求、结果和基础解析。Linux CPU 上，默认与快速方案的中位时间分别为 255.33 与 117.23 毫秒，逐对比值的中位数 2.207，[每一轮](timing.csv)均较快。该比较不含模型训练、分类器、外部调度和网络传输。其他硬件、并行运行或其他编译选项的收益应实测。

```bash
OPENBLAS_NUM_THREADS=1 python -B -m runtime.memory "$R10" ../../codex-rs/target/release/examples/hcsn_rollover --fast
python -B -m runtime.timing ../../codex-rs/target/release/examples/hcsn_rollover
```

## 五字节传分数

[Onset 接口](../../../codex-rs/hepta-neuron/src/hcsn_rollover/memory/onset.rs)在同一份标定上创建独立的发送与接收端。`encode` 产生 5 字节，首字节高四位表示正路、低四位表示负路，码为对第一拍归一化报价乘 $-60$ 后取最近整数。余下四个字节为小端无符号整数，均匀覆盖纠错单元报价 $[-.04,.04]$。接收方 `decode` 只读这个包，另需共同配置同一标定和正尺度。调用方负责代际、顺序和包完整性。这个协议每站使用精确静息启动，不复用已经激活的槽。

示例 `--onset TABLE` 的标准输入先写入一个小端 f64 尺度，再以 1024 个小端 f64 为一组传入各站增量，最多 4096 组。示例内部逐站收发包。每组返回末端分数和单站最大驱动偏差两个小端 f64。[复核](../onset/native.py)覆盖表摘要错误、错误长度、非有限值、非法尺度和越域驱动共 12 组拒收，错误批次无输出。另有 23,442 条千站链，见[步骤和边界](../onset/README.md)。本次 `just test -p codex-hepta-neuron` 共 304 项通过。

```bash
python -B -m onset.native "$R10" ../../codex-rs/target/release/examples/hcsn_rollover
```

## 67 拍规划式复位

[原生规划器](../../../codex-rs/hepta-neuron/src/hcsn_rollover/memory/planned.rs)提供 `Reset::Planned` 和示例 `--planned-memory`。默认路径不变。先预读一拍，用相邻快读数及上次命令恢复当前慢状态，然后执行[已证明时长最短的反馈](../reset/OPTIMAL.md)。两条十拍的极端轨道只用于本地规划，真实槽连续演化。读数间隔最短时从调用到第二次报价合计 $1+67+103+34=205$ 拍。独立的 C++ 对照读取慢态并完整模拟每次候选轨道。

[两级逐槽回放](planned.json)在每一级分别写入 23,442 次，复用了[两层前馈任务](../solve/CONTROL.md)的输入，类别与各自来源一致。音视频、活动、数字分别正确 352、2,779、347 条。与[单槽累加的固定特征分类器](../charge/README.md)输入不同。九组无效输入被拒收。

[最初的 27 轮二分版](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b91b62f6ac12e16cf0de672dab5cee7719bca18c)与 C++ 直接求解同样的括区，最大报价差低于 $1.47\times10^{-14}$。[十轮交替计时](planned_timing.csv)用与上文相同的 4,096 条合成记录，原 120 拍和 67 拍方案耗时中位数分别为 121.29、114.97 毫秒。逐轮比值中位数 1.052，三轮变慢。短时钟方案的额外计算显著影响整体耗时。

**优化后的实现。** 两个极端一旦命令不再饱和，就直接保留其余参考位置。求根每步对前缀和尾项同时算斜率，前八次可用区间内牛顿提议，其余保留二分。读取到的函数绝对残差必须不超过 $10^{-13}$。硬截断的单侧导数只用于选择新候选点。训练版的连续可微构造见[平滑复位](../reset/SMOOTH_PLAN.md)。[新回放](newton.json)对照 42 轮二分、每轮 67 个完整隐式步的 C++ 实现。两级最大报价偏差小于 $5.60\times10^{-13}$，全部首选类保持。[新计时](newton_timing.csv)中旧 120 拍与 67 拍方案的中位数为 119.10 和 86.92 毫秒，逐对耗时比中位数 1.376，十轮九次更快。下列命令复核当前版本。含新测试的 Rust 包运行 307 项全部通过，未跳过。

```bash
python -B -m runtime.memory "$R10" ../../codex-rs/target/release/examples/hcsn_rollover --planned
python -B -m runtime.timing ../../codex-rs/target/release/examples/hcsn_rollover --planned
```
