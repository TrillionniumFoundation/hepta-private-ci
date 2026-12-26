# 固定模型硬件成本：A/C 首次可执行协议 v2

状态：源码准备；没有编译本 harness，没有模型 forward、codec 执行或硬件计时。
完整源码及本协议发布后，才运行2项新 admission tests、新 release example 和首次资格。
旧350测试、旧72/1024请求不重跑。Prepared400的新6/56资格是另一独立实验。

## 范围和事前变体

0.0005/unit 是预定抽象收费。Hepta Emit 的 work3 包含完整400坐标初始化，Direct 的 work4
包含 hidden layer；它们不能直接充当硬件公平性或加速证据。本次不改权重、路线、原价格或选择。
没有训练、NDU/CE计算、标签/目标读取、517 confirmation 或自然媒体解码。

v2将旧成本草案A/C落实为代码。C事前拆成12个固定 model/mode panel，各自仍有2次完整warmup
和20次完整测量；A仍由单Rust进程交错2560case。不能按首次时间缩短次数或自行改变分块。
B内部observer暂不实现；总时间之差不能冒充encoder、carry16、actor或head的独立测量。

## 固定输入与来源

使用原seed17 cold/warm joint step240的HCSNO002/HCSNC002和两段完整Adam链、原Direct240、
以及显式零Adam重启240后的Direct480。所有NPZ/envelope保留原字节；不重建丢失的旧moments。
Direct480和warm Hepta都有原Direct240的lineage；相同更新数不等于相同训练FLOPs或硬件成本。
NumPy loader核验checkpoint/summary/source及mean，并逐字重组Hepta envelope与原二进制比较。

256观察来自原native replay包，只含checkerboard可见像素、source digest和原common uniforms。
原digits_inputs.npz没有进入本包、没有被打开。Direct历史law只提取outputs/probability/encoded/
features/image_u8/indices原NPY成员；不反序列化label/target/reward/moment/CE数组。
静态请求只机械替换mode及两个零draw，观察和token字不变；没有模型调用。

标准库包装首次得到1357个成员，manifest SHA：
`1e3379f3d5cc435445c3961c97034d0e40c8dd507040f09e6b8bcbbb9dbb941e`。
完整成员、旧原件、依赖和源码ancestry由INPUT_MANIFEST、SOURCE_PROVENANCE、ENVIRONMENT_LOCK绑定。

## A：Rust既有完整API

2模型×256观察×[Emit,A,AA,sampled,greedy]=2560case。静态调用infer_static，动态调用infer_controlled。
不复制QVI公式，不改变完整400返回、validation/hash/state clone/trace和预算，也不删任何计算。
模型和请求加载在计时外。call区间覆盖既有public API全部计算和分配，输入/结果经过black_box。
随后在call区间外序列化完整输出并核对首次资格SHA，另计drop，保留实际路线/调用次数账本。
call+drop是两个有验证间隙的区间之和；iteration还含验证/调度开销，两者不能混称。
外层JSON写入、flush、磁盘读取和归档不计入这些模型区间，但其真实外层wall另留存。

新example使用原Cargo release配置：Rust1.96、thin LTO、4 codegen units、无fast-math/额外RUSTFLAGS。
首资格输出完整400、encoded5、readout8、logits42、law10、pixels64、全部决策和费用。
这是新harness自身的首次2560矩阵，不是重复执行旧1024 binary，也不直接套用旧成功结论。

## C：同宿主、同Python栈、batch1

固定panel顺序为Direct240、Direct480、cold/warm Emit、cold/warm A、cold/warm AA、
cold/warm sampled、cold/warm greedy，共12，每panel256观察。
Hepta调用原冻结inference。Direct wrapper使用原forward/probabilities，包括相同mean-centering、
图像合成、uint8量化和原uniform采token；loader先验Hepta/Direct mean逐字相同。

每次实际PNG编码至BytesIO、实际解码回验64像素，并格式化单token UTF-8/ASCII。
分别计model/encode/decode/token-format/drop，并计完整内存管线区间；后者包含codec自身身份与回验开销。
实际每次重新编码；只有外层存件对相同bytes按内容SHA去重，没有codec缓存或跳过。

首次C资格对Hepta安装临时只读spy捕获initial/step/actor/head和状态，对照A完整结果。
连续量容差1e-10；像素/token/路线/费用/身份精确；保留每个CDF margin和两边差值。
Direct对照原保留输出数组，batch1/新环境差异也必须通过上述标准。
全部spy在测量前恢复。任一资格失败都保留原件并停止计时，不放宽阈值或换观察。

## 固定次数与资源

标准库Random(202612256)在首次forward前生成并封存全部顺序。A每次覆盖2560case；C每次覆盖256观察。
首次资格调用A2560+C3072=5632；测量程序调用A56320+C67584=123904，包含11264warmup和112640正式测量。
C资格加测量共70656次实际PNG encode/decode及token-format。不能丢弃慢样本、剔除outlier或取最佳一轮。

使用同一已授权native CPU宿主，固定affinity0、nice15、OMP/OPENBLAS/MKL/NUMEXPR均1。
它明确是native-host study，不能标成Colab。旧训练的Colab来源保持原记录。
每child成功启动后的wait上限570s；内部565s仅约束完成加载后的循环，不承诺距外层截止尚余5秒。
加载和收尾也受外层570s限制；逐child保留stdout/stderr、真实CPU/wall及所有prefix。
任何超时都停止，partial不称完整结果。不同计时进程不并发，也不与native编译/资格并发。
环境/CPU不符合锁则保留拒绝；不能静默迁移、换数值包或改上限。
测量输出与首次资格不一致时，先持久保存当前实际结果及期望/实际SHA，再终止。
Rust保存完整record；Python保留完整数值数组、结构、当前PNG/token及解码数组。失败不触发重试。

## 唯一执行顺序

1. 发布全部源码、原件与依赖身份及本协议，生成不可变publication receipt。
2. 独立checkout由旧完整native快照加新example overlay组成，核对全部source/dependency清单。
3. `just test --locked --offline -p codex-hepta-neuron --example hcsn_qvi_cost_api -E 'test(cost_harness_)'`，只跑2个新测试。
4. `cargo build --locked --offline --release -p codex-hepta-neuron --example hcsn_qvi_cost_api`，固定binary SHA。
5. 四线程变量1、PYTHONDONTWRITEBYTECODE=1，调用run_cost_harness.py的qualify阶段。
6. 唯一完整资格seal通过后，同source/binary运行measure阶段，指向原资格目录。
7. summarize_cost.py只读原件生成描述统计。之后scoped fix/fmt，不重跑测试/资格/计时，最终源另存独审。

CLI必需package、manifest-sha256、source-manifest、publication、binary、build-receipt、output；
measure额外qualification。每个output新建，旧failure/prefix不覆盖。publication绑定40字commit和source SHA；
build receipt绑定同source、release binary及2项测试结果。这是可审计记录，不是可信执行环境证明。

## 解释边界

A比较同Rust接口路线；C比较同Python栈的具体模型/接口。不能用Rust/NumPy比值声称架构加速。
C顺序分块不能排除机器漂移；单affinity不表示独占核心，有限分位数不是人口时延保证。
不同接口的检查、trace和返回状态不同，不声称相同功能成本、参数量或最佳实现理论速度。
原费用/选择不变；将实测成本接入NDU需要另行事前冻结研究。
本次没有HIA ELF调用，不能把既有小整数/位序核FFI时延称为Hepta或全模型硬件收益。
未分离测得的encoder/full400-init/carry16/actor/head成本仍明确列为后续observer缺口。
