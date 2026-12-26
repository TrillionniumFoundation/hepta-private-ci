# 从公开输入重算 Rust Cell，并比对 HIA 路由

[固定输入](rust_inputs.json) · [训练投影](rust_frame.py) · [独立求解与推断](rust_transfer.rs) · [三端回执](rust_replay.json) · [预期](rust_expected.json) · [核对](rust_comparison.json) · [测试](test_rust_frame.py)

**三个执行端各自从训练数据求出全部 120 个头，与原 Python 量化权重相同。** 20 组统计、两头原始分数、所选分数、接口和动作的有序摘要均相同。所选路径的 430,080 个位置逐批对应已保存的 [HIA 二分类结果](BRIDGE_NATIVE.md)。本次没有把 Python 求得的权重传给 Rust。

### 哪些组件真正执行

从 [5f99582](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/5f995823f87f0f07b0587ab6e0e8b4d28a8f995e/codex-rs) 固定 177 个文件共 2,327,303 字节，其中 171 个 .rs。另按 Git 对象校验 clippy.toml 和 rustfmt.toml。三个库 hepta-types、hepta-infer-core、hepta-neuron 的源文件和各自 Cargo.toml 未改。把顶层成员投影到这三个库，保留所用依赖声明和工作区 lint，使用已安装的 Rust 1.96.0。Cargo 离线解析后逐项核对 24 个第三方版本及校验值与原锁文件一致，再用冻结解析构建。新程序仅作为临时独立示例加入。这里没有执行整个产品工作区的 just 验收。

训练数据按公开样本标识排序赋予相等关系一致的序号，在同一训练包内相同序号代表相同样本。跨面板有复用，33,498 个训练位置对应 24,147 个不同样本。每个比较分别检查训练与该比较的留出互斥。用 23 个二元特征和偏置，回复目标为零，工具目标为 ±1。20 组各计算全量、前 128 行的 HeadStatisticsV1，核验 64+64 与一次统计相同，20 次重复合并全部拒绝。每个比较合并四组旧训练，另验新 128 行可无重叠合并。统计包括偏置，按动作优先存储右侧，所有 Q48 数除以 2⁴⁸ 的余数必须为零。

令 G、h 为旧样本的 Gram 矩阵和工具列右侧，B、b 为 128 行新样本统计。先求 (G + 4I)w₀ = h，再令 A = 4I + G/16，解 (A+B)w₁ = Aw₀ + b。Gram 矩阵为半正定，两个方程都严格正定。Rust 自写 Cholesky 使用 float64 先解再就近舍入到偶数，Python 复用早先已冻结的解。所有 Q24 参数一致。与舍入边界的最小观测距离约 0.00020957 个整数刻度，跨设备复现没有给出所有平台的浮点误差证明。

每个位置只通过 SharedEncoderOwnerV1 一次。驱动为公开投影的恒等映射，编码结果由原版 CellHeadV1 共享，分别执行旧头和编辑头。未训练编码器。两个动作的首项为零，第二项为拟合分数，价值与不确定性保持零。由已知接口选路，平分时回复。报告覆盖 41,080 个不同测试位置，跨比较共 430,080 个位置和 860,160 次头求值。HIA 只输出选路与判定，原始分数仅由 Rust 和 Python 互核。此次为了对照两个头都执行，生产速度不能从该时间推出。

对任意二元向量，仿射得分下界等于偏置加所有负项，上界等于偏置加所有正项。每个端点均能用相应的开关向量取到。120 个头在完整二元域上绝对值最大 99,684,022，实测最大 32,990,362，均低于 8×2²⁴。序号与统计的完整性依赖公开输入构造，不能验证真实身份或各执行端的组织独立性。

### 构建结果与失败记录

[第一轮](rust_first.json)在 0、1、3 端各通过 508 个默认库测试，一项默认忽略。首轮工作区投影漏带两个 lint 与格式配置，严格 Clippy 失败。2 端缺少锁定 libc。[第二轮](rust_second.json)恢复两份配置并按本机平台解析依赖。0、3 端各通过原有 508 个库测试和另外显式调用的一项有界文件历史测试。格式通过，严格 Clippy 均报告 sequence_feature_v3.rs 的 len_without_is_empty。1 端库测试复测在 175 秒超时，2 端仍缺 libc。该超时保留为缺结果。后来 0、1、3 端的独立训练示例均完成，示例自身 Clippy 与格式均通过。示例按 --no-deps 检查，不会抵消原库诊断。计时包含构建，未作为推断速度。没有修改产品、发布二进制、使用用户轨迹、部署或结算。

### 复现

RBASE 为固定提交的 codex-rs，TAU、TELE 为 [原航空零售](sources.json) 和 [普通电信](tele_sources.json) 的固定公开记录目录。需要现成的锁定依赖和 Rust 工具链。输出路径须未使用。生成的脚本只含固定库、清单、公开投影及运行驱动。驱动在临时目录构建，返回 JSON 并清理目录。两次生成的包及脚本字节均相同。

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 rust_frame.py "$TAU" "$TELE" packet.dat expected.json
cmp expected.json rust_expected.json
python3 rust_bundle.py "$RBASE" replay.py rust_transfer.rs packet.dat
python3 -B replay.py > local.json
python3 -c 'import json, rust_compare as r; print(r.verify_worker(json.load(open("local.json")), json.load(open("expected.json"))["expected"]))'
python3 rust_compare.py rust_replay.json rust_expected.json bridge_native.json | cmp - rust_comparison.json
python3 -m unittest test_rust_frame
~~~

[构造器](rust_bundle.py) · [执行驱动](rust_device.py) · [缩减后锁文件](rust_reduced.lock) · [回执比较](rust_compare.py)。本研究使用同一控制方的设备。摘要一致支持数值可复现，未证明链上共识、私密训练或面向独立用户的净收益。