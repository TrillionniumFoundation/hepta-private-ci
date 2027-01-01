# Gamma-phase 与 Beta 连续先验：固定结果只读审查

## 结论与审查身份

本审查固定 Git 提交 **3592f31160b76e54cc8d7ef9636b06363aa2a346**，只读取已发表的源码与原始结果。Gamma-phase 已有实际数值产物；仓库也已有经过项目测试的固定速率 Phase Cell adapter。因此，早期固定版本“尚无四相 adapter”的判断只描述历史状态，不能继续作为当前缺口。

本次标准库检查首次执行退出码 **0**，**161 项字节、结构和交叉一致性检查通过**。它没有导入 NumPy、SciPy、原候选或原 oracle，没有生成观察、重算滤波、重跑科学资格或启动 provider。机器结果见 [SAVED_READONLY_RESULT.json](SAVED_READONLY_RESULT.json)，检查器见 [verify_gamma_saved.py](verify_gamma_saved.py)。结果 SHA256 为 **441daf2b39fb6f26e9d75960a5cb9eb6d81910fb4272a0e80903d45e483bc006**。

| 项目 | 数学模型与实现 | 当前证据边界 |
|---|---|---|
| 固定速率 Phase Rust Cell | 四相连续时间循环；已知速率；完整四相状态 | 原项目测试 503 通过、0 失败、1 个原有 E64 测试忽略；同进程真实文件 owner 关闭重开 |
| Gamma-phase Python | 四相循环；未知、段内固定速率；Gamma 先验 | 原保存数值资格通过；有限跳数截断并显式保留遗漏证据区间 |
| Beta 连续先验参考及 Gaussian 表示 | 二值离散隐态；未知固定观察可靠度 p 和翻转概率 h | 是另一项参数不确定性问题；不能转移 Gamma 的资格 |

原来源：[Gamma 源码与产物目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3592f31160b76e54cc8d7ef9636b06363aa2a346/tools/hcsn/gamma_phase_belief_20270101)、[Phase Rust 集成报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3592f31160b76e54cc8d7ef9636b06363aa2a346/research/hcsn/20270101_phase_type_stem/RUST_INTEGRATION_RESULT_ZH.md)。

## 1. 本次实际核验范围

固定提交的 20 个文件均按原 Git blob 身份核对；二进制 NPZ 使用 base64 原字节，没有经过 UTF-8 替换。检查器核对：

- 发布 artifact 清单 15 项 byte count/SHA256，以及冻结清单的 6 项源码 SHA256。
- Gamma emission 与研究目录原 authored artifact 逐字节相等。
- 全部 208 条 JSONL：108 条小截断逐步记录、9 条小截断最终记录、72 条主面板逐步记录、6 条积分诊断、12 条主预测记录、1 条输入边界记录。
- 保存的九项门均为 true；9 个小截断运行的失败列表为空。
- 六组最终 lower/upper 状态，共十二个 NPY；均为 little-endian F64、C 顺序、形状 (257, 4)。12,336 个数值全部有限、非负，逐项 lower≤upper。
- NPZ 成员读取的 CRC、完整数组数据及 metadata 重组后的原 state SHA256。
- 六条 stdout 完成记录、最终 gates/elapsed 与结果一致，原 stderr 为空。

**6,708 是原资格报告的坐标比较数，本次没有重新执行这 6,708 次 oracle 比较。** 它对应三个小截断尺寸 4、12、24，各三个固定序列、每序列十二步加一次 forecast、每状态四相坐标。JSONL 保存摘要、失败列表与 state hash；NPZ 仅保存六个主面板最终状态，不能据此声称重新独立验证了所有中间 Fraction 坐标。

本次也没有独立观察原 provider 进程。保存字节与结构核验不是全时间域 ODE 重证明，也不替代原执行回执。

## 2. Gamma 的充分状态必须包含跳数

模型沿 \(0\to1\to2\to3\to0\) 循环；相位 0、1 对应正符号，2、3 对应负符号。段内速率 \(r\) 固定，先验为 \(\mathrm{Gamma}(\alpha=2,\beta=2)\)，其中 \(\beta\) 为以秒计的 rate 参数。初始相位均匀并与速率独立；观察时刻是外生给定时刻，三种传感器的 emission 由原 F32 artifact 固定。

令 \(n=N(t)\) 为累计隐藏跳数。条件于 \(n\)、当前相位与已见观察，

\[
r\mid n,i,Y_{1:m}\sim\mathrm{Gamma}(2+n,2+t).
\]

不同 \(n\) 的后验权重一般与当前相位相关。原实现因此保存未归一联合质量

\[
w_{n,i}=P(N(t)=n,I(t)=i,Y_{1:m})
\]

及累计模型时间。只保存四相边缘或平均速率会丢失相关性：两个状态相位边缘相同、跳数后验不同，未来分布仍可能不同。

由模型时间 \(t\) 前进 \(\Delta\)，已知 \(n\) 分量中的新增跳数服从负二项混合：

\[
B_n(k;\Delta)=
\binom{2+n+k-1}{k}
\left(\frac{2+t}{2+t+\Delta}\right)^{2+n}
\left(\frac{\Delta}{2+t+\Delta}\right)^k.
\]

该分量进入 \((n+k,(i+k)\bmod4)\)，随后乘对应相位的 emission。源码使用八分之一秒 ticks，所以 \(2+t\) 对应整数刻度 \(16+\mathrm{ticks}\)。

这里是模型时间合同，不是从真实 effect owner 认证取得的物理时钟。Python model hash 与只读 ndarray 标记也不证明原 owner 来源。依据：[THEORY_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3592f31160b76e54cc8d7ef9636b06363aa2a346/tools/hcsn/gamma_phase_belief_20270101/THEORY_ZH.md)、[model.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3592f31160b76e54cc8d7ef9636b06363aa2a346/tools/hcsn/gamma_phase_belief_20270101/model.py)。

## 3. 无界跳数、遗漏证据与数值宽度

连续时间内的跳数没有有限确定上界。主实现保留 \(0\le n\le256\)，即 1,028 个相位质量，lower/upper 合计 2,056 个 F64 数值；转换核另有随截断尺寸平方增长的临时数组和有界缓存。这不是无截断的精确有限维后验。

原实现区分保留区域的当前联合证据 \(S\) 与正相位质量 \(A\)、当前遗漏联合证据 \(D\)、以及首次越过截断边界时累积的证据 \(C\)。\(C\) 单调，但 emission 可缩小当前 \(D\)，所以 \(D\) 及遗漏后验比例不必单调。\(C\) 的先验尾界利用了离散 likelihood≤1，不能无条件套到可能大于 1 的连续密度观测。

若保留量精确且遗漏证据上界为 \(D_U\)，则

\[
\frac{A}{S+D_U}\le P(+\mid Y)\le\frac{A+D_U}{S+D_U}.
\]

实际源码还对保留量和运算实施 outward interval 运算。\(A/S\) 只是条件于保留跳数区域的读出，不能代替完整界。

原主面板十二次预测的最大完整区间宽度是 **8.326672684688674e-14**；最大保留 F64 数值宽度约 **8.304468224196171e-14**，最大截断后验质量预算约 **2.495695014699801e-39**。极小截断预算不能冒充整体误差。六个观察结束状态的最大完整宽度另为 **9.00390872971002e-14**，与十二个未来预测不是同一组记录。

小截断对照必须保留：交替序列在 cap 4、12、24 的最终预测宽度约为 0.9813、0.1753、0.001193。cap 256 的通过不代表任意小 cap 可用。validation 接受累计至 4,096 ticks、每步至 64 ticks，即 512 秒和 8 秒；实际主面板仅六个固定十二观察序列，观察结束均为 3.5 秒、预测跨度为 0.25 秒或 1 秒。输入上限不是整个上限域已经获得数值资格。

后继若输出 \(E[r\mid Y]\)，须另给 rate-weighted tail。遗漏概率界只控制有界相位读出，不能单独控制无界速率均值。可利用 likelihood≤1 及

\[
E[r\,1_{\{N(t)>M\}}]
=\frac{\alpha}{\beta}
P_{\mathrm{Gamma}(\alpha+1,\beta)\text{ mixture}}(N(t)>M)
\]

建立未归一尾一阶矩，再结合证据下界。当前仅承诺正相位读出，因此这是新增需求，不是原范围内的缺陷。

## 4. 与 Beta p/h 参考的差异及复用边界

| 语义 | Gamma-phase | Beta 连续先验 |
|---|---|---|
| 隐态 | 四相循环，符号由两相合并 | 两个离散符号 |
| 未知参数 | 段内固定连续速率 r | 固定观察可靠度 p 与离散翻转概率 h |
| 观测模型 | 三种已知传感器 emission | 未知可靠度参与后验 |
| 时钟 | 外生 Δ、累计模型时间 t | 已消费观察数 t，首个观察无 hazard 转移 |
| 增广统计 | 总跳数 n、相位 i、模型时间 | 翻转数 f、正确 emission 数 c、符号 z、观察数 |
| 隐藏计数范围 | n 无界，有限 cap 要尾证据 | 固定 T 下 f≤T−1、c≤T，范围有限 |
| Gaussian 精确性 | Gamma 积分含指数项，不能继承原多项式次数论证 | 有限 T 的 p/h 双变量多项式与正 Gaussian 求积 |
| 系统接线 | 原 owner、累计时间、kernel 与采用权限 | 相同 owner 问题，另有参数表示及 F64 forward 资格 |

四相模型合并为二值符号后一般不是二状态 Markov 链：同为正符号的相位 0、1，距离下次符号改变的分布不同。即使速率已知，也不能用一个固定 \(h\) 完整代替；Gamma 的已知 emission 同样没有解决 Beta 的未知观察可靠度。

两路线可共享正联合状态、明确时间合同、独立 oracle、原证据尺度、只读 forecast、完整状态编码和 owner 校验。它们不应仅凭名称合并 kernel，也不应将既有七 family、十一 role、十七 bindings 包装为新增能力。合适结构是在原 typed Prediction 能力下明确区分模型状态、时间单位、参数来源与误差合同。

未来若联合学习速率和多传感器可靠度，就需保留跳数、相位与各 sensor emission 统计的联合关系；状态增长、尾界、积分和 HIA 成本应另行预注册。现有结果不是这个联合模型的资格。

原融合合同也要求处理共享先验、重复证据及时间一致性。传播与融合一般不交换，不能直接平均后验或相乘后重复计算共同先验。依据：[FUSION_CONTRACT_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3592f31160b76e54cc8d7ef9636b06363aa2a346/research/hcsn/20270101_phase_type_stem/FUSION_CONTRACT_ZH.md)。

## 5. 原资格消费者不能只检查 exit 0

原 [qualify.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3592f31160b76e54cc8d7ef9636b06363aa2a346/tools/hcsn/gamma_phase_belief_20270101/qualify.py) 正常完成后会写 gates 和 all_gates_pass，但不会因为某项 gate 为 false 而主动抛错或返回非零退出码。

因此，消费者必须同时核验原执行回执、完整冻结源码和产物身份、九个预定 gate、all_gates_pass、记录计数及失败产物状态。**当前九门全部为 true；这个接收边界不推翻当前成功结果，限制的是未来如何接收结果。**

SciPy expm + quad_vec 是独立积分诊断，原 oracle 明确 quad_error 只是估计。十二个保存积分点都在相应区间内，但不能据此把积分估计升级为严格连续域证明。原 elapsed 9.985891882999567 秒在 imports 和源码 guard 之后开始，包含 NPZ 保存，在最终 results JSON 写入前结束；它不是完整端到端 wall 或 CPU 时间。源码 guard 位于 main，候选和 oracle 已在模块顶层导入，也不能称为“候选导入前的隔离来源验证”。

本次检查不改变原门、候选或原运行身份。

## 6. 已出现的 Phase Rust adapter

固定机器结果与受测清单位于：

- [RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3592f31160b76e54cc8d7ef9636b06363aa2a346/research/hcsn/20270101_phase_type_stem/evidence/rust_phase_v1/RESULT.json)，Git blob 636c3c2ec7fab76e06416fd5eafdbe24e9647d61。
- [TESTED_MANIFEST.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3592f31160b76e54cc8d7ef9636b06363aa2a346/research/hcsn/20270101_phase_type_stem/evidence/rust_phase_v1/TESTED_MANIFEST.json)，Git blob f21286cc7b4a5fdd875e8027b9af6c5320592f91。

原基底是 80601ec0b78f20a5d7840229eb6505c131a1ab12 加 manifest 七文件；源码提交为 a0c800c10be4444dca265019bdc410e7b1b2d00d 与 e367716b6b1edc02d3670bcdc9f52dfe51c1003d。核心 codex-rs/hepta-neuron/src/phase_belief_cell.rs 的受测 SHA256 为 e8f2868833263e8c709b769dcce47b31a55ca852255a92767c23114b29e410c6。

原 just test -p codex-hepta-neuron 记录 503 通过、0 失败、八个 binaries；一个原有 E64 私密 fixture 依赖测试忽略，六个新 Phase 测试全部实际通过。Rust fixture 为 17 个 F32 字段、两个传感器、速率 1.25、固定 horizon 300,000 微秒，不继承 Python 的字段、传感器与任务分数。

checkpoint 保持完整四相 F64 bits；CJ03 保存原 tick 与 receipt，依原重放重建四相状态，并非直接持久化 raw p4。真实文件 owner 的关闭重开发生在同一 OS 进程内。原结果明确没有新 OS 进程重开、daemon admission、HIA 执行、phase clone 或 pending-inference readback 资格，fix/fmt 仍待原身份对账。

本审查读取了机器文件与说明，没有重跑 Rust，也未将原日志中的 503 项称为本次执行。后继 mixed/Program/PhaseBelief 候选必须保留已存在 Phase 能力，但任何新变体、pending 或重开测试都不能自动继承该 503 成绩。

## 7. 检查器的复核输入

结果中的 source_identities 给出二十个固定来源的路径、字节数、SHA256 与 Git blob。可从固定提交 checkout 读取：普通文件保留原 UTF-8，state_bounds_v1.npz 用 base64；生成 files[{path, git_blob, encoding, content}]，source_commit 固定为本报告提交，再运行：

~~~text
python3 -B verify_gamma_saved.py INPUT_PACKET_READONLY.json SAVED_READONLY_RESULT.new.json
~~~

输出采用 create-only，不覆盖原结果。packet 来源须由调用方按固定 Git 提交保证；检查器的内容寻址和清单一致性不是对任意调用者自造 packet 的远端签发认证。原 packet 与首次工具回执已单独保管，没有将缺失产物改写为成功。
