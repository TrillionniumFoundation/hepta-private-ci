# 原 fair 输入上的 ring delay 资格：独立冻结 V1

## 目的和当前阶段

本切片把已通过固定 B3 资格的原 ring library，连接到原 fair-budget 保存的输入和标签。它只检验明确的有限 delay 任务；不比较所有任务，不声称同容量优势、HIA 速度胜出、持久 owner 完成、adoption 或 RSI。

当前阶段只准备代码、读取原文件并冻结 INPUT_PINS。**prepare_inputs.py 不加载或调用 native library。qualify.py 必须在 root 审阅冻结内容后，另行使用显式 --run-native 执行。** 原来的 2,185 次 native 资格和其所有源、结果字节保持不变。

## 固定抽样和调用计划

使用原 8 个 seed：2026122141..2026122148；只使用各 test_raw.npz 的 codes[0, :128]。原四个 family 共享这一份 codes，因此只执行 **8 条唯一输入序列**。

| 项目 | 固定计划 |
|---|---:|
| 独立数值 state 实例 | 8，每 seed 一个新 checkpoint |
| capacity / lag | 5 / 4 |
| 每 seed 输入事件 | 128 |
| PUSH / READ 总数 | 1,024 / 1,024 |
| native 调用总数 | 2,048 |
| RESET 调用 | 0 |
| 有历史 READ / 历史不足 READ | 992 / 32 |
| 原 family trace 文件 / 事件交叉核对 | 32 / 4,096 |
| 原 family×capture 标签核对 | 8×4×5=160 |

每个事件都 PUSH，包括原 MEM 的 nonwrite/distractor 事件。之后 READ(lag=4)。不把 family 的 MEM RESET 施加到 ring；原 delay 目标本来就不随 MEM RESET 清除历史。

完成第 n 次 PUSH 后，lag=0 是 u[n−1]，所以 lag=4 是 u[n−5]。输入 code 的原 scale=2048，Q24 值为 code×8192。此转换精确；前四次 READ 用 read_valid=0 表示历史不足，不能当成目标值零计入成功预测。

每 seed 使用 generation=7、epoch=1 的新数值 checkpoint，成功请求 sequence 为 1..256。没有额外 native RESET 来建立实例，也没有 durably owned cell identity 的声明。预期最终 revision=sequence=256、head=3、count=5。

## 原始数据边界

原科学目录：

    /home/qian-qi/hepta-cell-8250-fair-budget-20261221-v2/run

真实原数据位于 evidence_v1；原冻结代码位于 source。读取原文件，不使用恢复视图的 symlink 替代原数据。

恢复元数据：

    /home/qian-qi/hepta-cell-8250-fair-budget-20261221-v2/recovery_v1/products

原 capsule 在指标表完成后的 metadata 筛选阶段失败。恢复状态是 RECOVERY_AND_INDEPENDENT_AUDIT_PASS；原进程状态仍为 FAILED_OR_INCOMPLETE。新资格保留这个区别，不把旧原进程改称通过。

固定身份如下：

| 对象 | SHA256 |
|---|---|
| 原科学 SOURCE_FREEZE | 361b718992128f3d90cf4fdfca97b7faafe66bc6e8898fabc5d00855d72916bd |
| ORIGINAL_RAW_MANIFEST | 4ef2a526c35c3fa23fd2e7c54736d582e35ed269d7c3242716796c32c92a772a |
| RECOVERY_RESULT | 6548fcd498ef8df943a33818a74fd09be375d8eb7c1d54fd63d92e819d88eeca |
| 原 ring ARTIFACT_MANIFEST | 7c545909fc7976de2968876947c4d38673b878956a385149e6bce2745136af36 |
| 原 ring SOURCE_FREEZE | a2fb307df4e0164ac185d6486c09197b0d294e64027aad39ef08cd04ce012416 |
| 原 ring library | aaaf045d53b30fdf1d6f47f9b18aa25899395b5f9c00d6f41d7997b8b57121d0 |

inputs.py 从原已核验的 252 文件清单中，固定读取以下 200 个文件，逐一比较完整字节 SHA 和长度：

- 8 个 seed_*/test_raw.npz：记录全部 key、dtype、shape，使用 codes 第 0 行全部 128 项；原四族 write/reset 的第 0 行仅用于核对保存 CSV。
- 32 个 seed_*/FAMILY__memory_trace.csv：记录全部列名、128×8 形状、sequence_row=0 和事件行 0..127；核对 event/input_code/write/reset 与原 NPZ。其 first/latest 字段保留在原文件身份中，不用作 delay 目标，不据此分发操作。
- 160 个 seed_*/FAMILY__nN.npz：N 为 8、16、32、64、128。记录全部 NPZ key/dtype/shape，但质量输入只有 labels[0,2]；不使用其他已训练特征/预测值选择算子、参数或脚本。

每个原 label 的 float64 八字节、精确 numerator/denominator、source_code、对应输入位置、文件 SHA、key、row、column 都进入 INPUT_PINS。通过整数交叉乘法检查 label=code[n−5]/2048；native 后再检查 label=native_q24/2^24。没有 epsilon，也不把近似 float 相等当作同一量化值。

整个输入前缀和原 160 个目标在首次 native 之前已经固定。错误会使准备或资格失败，不会删掉失败 seed、改选行、重新生成数据、调整 gate 或更换参数。

## 原库和 helper 的复用

原 native run：

    /home/qian-qi/hepta-cell-8250-delay-v1

绑定其完整 artifact manifest、13 个原源文件、实际 BUILD_INPUT/BUILD_RESULT、object/library、旧 QUALIFICATION 和 EXECUTION。新脚本复用该原 source 目录的 Native guard/trace wrapper 和独立 chronological-list oracle；逐项核对实际导入模块的绝对路径。原 .so 不重编译，原边界测试不重跑。

新脚本另以原 codes 和保存 label 直接核对结果。每条唯一序列只执行一次，再将同一原生读值映射到四个 family 的五个 capture。每个 capture 记录真实 native_read_call；这 160 项核对不额外调用 native。

这些都是可信测试 host 内的数据/构建绑定，没有给 ring 增加生产权限或认证 owner。

## 输出和成本

资格输出保留：

- 8 个原始 test_raw.npz 字节快照，和全部 200 原文件的 SHA/key/shape/row 选择信息；
- 2,048 次调用的原 source/workspace/output、预期整帧、实际整帧、状态、guard/输入不变和 native_ns；
- 1,024 个逐事件 READ 结果、160 个原标签交叉核对、8 份最终 checkpoint；
- 输入 pin、运行 argv、冻结身份、执行 wall/CPU/RSS 和失败详情。

每次 f0 的数值帧为 source=84、workspace=72、output=104 字节。记录累计传入字节数和实际 2,048 次调用计时；不把它们当成整个系统的峰值内存或总成本。helper 每次还运行独立 oracle、创建 guard、写 trace。完整 wall/CPU/RSS 覆盖输入读取、元数据、验证、快照和日志，native_ns 只覆盖 f0 调用本身。完整 ring 校验和复制仍为 O(C)。

执行后重新核对原 200 文件、原源/构建/库以及新资格源码。失败时保存已有帧与 FAIL 报告，不能换源码覆盖为同一版本的 PASS。

## CLI 和审阅门

纯读取准备；不需要 native 执行：

    python -B prepare_inputs.py \
      --fair-run /home/qian-qi/hepta-cell-8250-fair-budget-20261221-v2/run \
      --recovery-products /home/qian-qi/hepta-cell-8250-fair-budget-20261221-v2/recovery_v1/products \
      --native-run /home/qian-qi/hepta-cell-8250-delay-v1 \
      --output /path/to/new/INPUT_PINS.json

INPUT_PINS 与本目录源码一起进入新的 SOURCE_FREEZE；root 审阅这份准确版本后才可执行：

    python -B qualify.py \
      --input-pins /path/to/frozen/INPUT_PINS.json \
      --expected-input-pins-sha256 EXACT_INPUT_PINS_SHA \
      --source-freeze /path/to/frozen/SOURCE_FREEZE.json \
      --expected-source-freeze-sha256 EXACT_SOURCE_FREEZE_SHA \
      --output /path/to/new/qualification \
      --run-native

--run-native 是显式调用开关，不是独立权限凭证。不能由脚本自身的准备成功替代 root 对冻结内容的审阅。

## 可以回答与不能外推

若通过，只说明已保存数据中每 seed 第 0 条序列的精确 lag 任务在原 native 库上满足规定合同。统计单位至多是八个 seed；四个 family 共享原输入，五个 capture 共享前缀，160 个目标不是 160 个独立样本。其余 255 行没有运行，不能把结论扩展为整批样本的实测通过。

该实验不生成新训练或独立泛化集，不对 PRED/MEM 总体任务性能重新排名。它不提供同容量、同计算、同 byte 或端到端速度的胜出结论，也不证明 RSI。
