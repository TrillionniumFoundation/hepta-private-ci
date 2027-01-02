# 静态 HIA Phase 入口合同 v2（ABI v1 不变）

本文件规定 `hia/neuron_phase_belief.hepta` 的新增静态入口。它复用已经冻结的完整 Phase 数值函数；新增入口、锁定编译器构建、Rust owner 接线必须各自取得资格，不能继承旧共享库的运行结果。

## 来源与生成

原完整数值源 SHA256 为 `a5eac67ed9bea91ec3b8a81b0a7c073babc7213a6511b505d4b55eac98f252b1`，共 21 个函数。生成器核对四份原生成材料及该完整源的 SHA256。静态 V1 的首个真实 B3 门在 `full_normalize4` 的第四个返回类型处拒绝；锁定 selfhost 最多三个返回值，通用 Core 的四返回支持不能转移。V2 保留 15 个 scalar/guard 函数及 V1 的 `f0` 全部字节，将 `full_normalize4`、`full_convolve4`、`full_poisson4`、`full_propagate4`、`full_sensor4` 受限地展开到 `phase_full_step`。每条原指令只重命名 SSA，调用/返回改成显式块边与 continuation；不改常数、浮点操作、求和次序、循环次数、guard、参数或返回错误。生成材料输出逐实例块/SSA 映射，并检查借用不重复传递及 selfhost 参数/SSA 上限。

在仓库根目录执行以下命令可重新生成源码及逐函数清单；该命令不执行数值核，也不编译或链接 ELF：

```sh
PYTHONDONTWRITEBYTECODE=1 python -m tools.hcsn.phase_type_stem_20270101.generate_static_phase --manifest /tmp/phase-static-generation.json --mapping /tmp/phase-static-ssa-map.jsonl
```

锁文件显式登记 `neuron_phase_belief` 的 `borrowed-buffers-u32-v1` profile。保持 Hepta `dc7c2d68440cc030426054e19665b6f20a85290a`、B3 SHA256 `515c38463d19e40c88f136b70386902d5dfc9b6cc7ca8ddd2f18bee7a702aa3a`、`x86_64-unknown-linux-gnu` 与既有构建/admission 合同。原 189 个模块与两个 platform component 保留，新增模块后需按现有 build 路径构建全部 190 个模块。

## 形状、返回值与所有权

Core 首函数签名为 `f0(readbuf, mutbuf, mutbuf) -> u32`；参数依次为 source、output、workspace，无显式 Core exports。链接符号由既有构建器命名为 `codex_hia_neuron_phase_belief`。

| 检查顺序 | 条件 | f0 返回值 |
| --- | --- | --- |
| 1 | source 长度不等于 200，或 workspace 长度不等于 0 | `0xffffffff` |
| 2 | output 长度小于 72 | `0xfffffffe` |
| 3 | output 长度大于 72 | `0xffffffff` |
| 4 | 原核形状或参数拒绝，原状态 1/2 | `0xffffffff` |
| 5 | 原核数值拒绝，原状态 3，或未知非零状态 | `0xfffffffc` |
| 6 | 原核返回 0 | `72` |

每条返回失败的路径均不写 output；source 只读，workspace 不读写。原核只在全部结果检查成功后一次写入九个 u64。这里不把进程故障或非法裸指针称为普通可返回错误。

现有 Rust safe bridge 将前两个错误码映射为 `InvalidRequest`、`InsufficientBuffer`，将 `0xfffffffc` 映射为 `InvalidResult`。三个 slice 在进入 f0 前仍受既有 1 MiB 长度上限约束，超限属于 bridge 的 `BufferTooLarge`，优先于本表。拒绝后不得使用另一数值实现继续提交。

有效调用要求借用区域存活、尺寸正确且与可写 output 不重叠；安全 Rust slice API 提供这一约束，空 workspace 不含活动字节。f0 不暴露指针算术，也不自行检验裸 C 地址。旧四参数 direct-byte ABI 的完全/部分 overlap 拒绝结果不自动转移至 B3 静态入口；B3 包装器的裸 ABI 拒绝如需单独声明，须以该实际产物另行验证。

## 200 字节 source

所有字段均为 little-endian u64 word。F32 参数占一个 word，低 32 位为真实 F32 bits，高 32 位必须为零；不先提升成 F64 再按十进制边界判定。

| 字节偏移 | word 数量 | 内容 |
| --- | --- | --- |
| 0 | 4 | 当前完整四相概率的 F64 bits |
| 32 | 1 | rate 的 F32 bits |
| 40 | 8 | sensor 0 的负观测四相发射，再接正观测四相发射 |
| 104 | 8 | sensor 1，同上 |
| 168 | 1 | sensor 0 观测码：0 负、1 缺席、2 正 |
| 176 | 1 | sensor 1，同上 |
| 184 | 1 | elapsed 微秒整数 |
| 192 | 1 | forecast horizon 微秒整数 |

沿用原核域：rate 的 bits 在 `F32(1e-6)` 与 `F32(1e6)` 之间；16 个 emission bits 在 `F32(2^-24)` 与 `F32(1-2^-24)` 之间，并满足原两相组对称、正负互补约束。不得把 `F32(1e-6)` 提升后的值与精确十进制 `1e-6` 比较而误拒合法下界。

两个时间字段允许 `0..=2^53-1`，传入前必须先在 Rust 用 u64 计算时间差。本接口没有绝对时间、sequence、max-gap 或历史信息；首事件锚定、时序单调、max-gap、绝对 `time + horizon` 溢出及事件身份仍由现有 owner 验证。forecast 只读当前 posterior，不推进 owner 的时间或 sequence。

prior 保留原 HIA guard：四个非负且不大于 1 的有限 F64，和的误差不超过原 `1e-12`。按 raw bits 的 guard 拒绝负零；Rust 的 is_sign_negative 检查同样拒绝负零。Rust guard 未逐项要求不大于 1，个别略大于 1 的成分是既有 guard 的形式域差异，不能声称二者对任意 raw tuple 等价。有效状态必须由对应 backend 的合法 genesis、推进与回放产生。

## 72 字节 output 与恢复

九个 little-endian F64-bit words 依次是 posterior[4]、evidence、forecast[4]。完整四相 posterior 是后续状态，evidence 是本次条件概率；forecast 不是下一次 posterior。Q24 readout、动作选择、abstention 与 journal 的摘要编码保持由 owner 完成。

该数值 profile 的正 Poisson 32 项、循环卷积、归一化、F32 提升、时间换算及 forecast 全由 HIA 函数完成；Python 仅用于生成静态源。不得把 Python subprocess 当生产数值后端。

Rust 与 HIA 的浮点结果不承诺逐位相同。新 backend 身份必须绑定已捕获静态归档的 seal 与该配置/运行域；旧 Rust digest 域保持不变。跨 backend 的旧 checkpoint 必须拒绝，不能仅靠切换编译 feature 沿用旧 runtime 身份。对应 backend 内的冷恢复需核对完整 p4 bits、物理时间、sequence 及源/代际身份，不得用概率容差代替 checkpoint 相等性。

## 资格边界

生成与静态检查只证明本次文本、签名、15 个保留函数及 adapter 的逐字一致性，以及受限展开的逐条指令重命名关系；不能代替控制流/ABI 的实际 native 资格。首门失败、V2 隔离编译和后续完整构建必须分别记录。旧 809f 编译器、旧 `.so` 的 424 次同面板调用和旧 Python/HIA 任务面板均不构成本静态 B3 模块的运行资格。发布运行结论前仍需锁定 B1/B2/B3 实际构建、safe symbol 调用、独立数值比较、错误不写负控，以及真实 owner 的提交/重放合同测试；不得绕过现有 admission 或新增 parallel owner。
