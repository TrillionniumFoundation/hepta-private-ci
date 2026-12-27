# HIA 原生 H3 决策权重与精确压缩：最终资格记录

本目录把已冻结有限控制模型的 128 个两状态 H3 alpha 向量，直接编写为可实际执行的 HIA v8 整数权重。完整版本与紧凑版本均完成了安装工具链的源码留存、Core admission、direct emit、实际 ELF encoding check 和隔离原生执行。紧凑版本在相同整数决策函数下，将 ELF 从 46,488 字节减至 13,720 字节。

这是一条真实的 HIA 决策算子路径。它只接收宿主已经提供的信念概率；未知环境建模、语言表征、观测理解以及 Bayesian belief 更新仍由宿主负责。本目录没有进行梯度训练或 GPU 训练，没有把该算子接入生产 CellOwner、权限或执行槽，也不构成 0.1B / 0.5B / 1B 整网 HIA 实现或通用语言模型能力证据。

## 1. 输入代际与实际产物

输入来自 `../finite_control_qualification/base/parameters.npz`，而非 cost-edit 或 discount-edit 变体。H3 包含 128 个策略，动作顺序为 `hold`、`emit`，原始 alpha 表尺寸为 128×2。

| 绑定项目 | SHA-256 |
| --- | --- |
| 原始 parameters.npz | `2808c0a439479d3efa7e38216c2f7b8e1bb243f8d63474b655f0c690715e554e` |
| 基座 numeric digest | `5bfbd0e9444cfc920fdeacb0acb60975ef40769f688c32141c47275ce63a07cd` |
| 仓库 alpha tensor digest | `87912ad7afef9e6ae0bbd1550f6d68b96a78c2d24bdd192cc1cb8dfa368f7616` |
| 完整 HIA 源码 | `a7ccd2944ea3d499fc9a48fa9403204a72285abafd9c58d045da839f049fdb8a` |
| 完整 Core | `a008c6d9c4d4008b784b6e0b4a156e9168bf3e4a03f6a8b10d10c04cfc6ed5f7` |
| 完整 ELF | `a9e7bf27200855c30ce64b959223c9b9ca5be02ffd3c8e5cf0472f6c0d7d9d33` |
| 紧凑 HIA 源码 | `eaa63503249208a73e4bd95ee74fa7b9d2b9c1f221e439dad49dd2b7426f13f6` |
| 紧凑 Core | `306fb2fbd8800bbc303310e66a793de0dab185b26004c92764cb732a754572e4` |
| 紧凑 ELF | `608ae33d57fbecf8db52113b28debc52f965b05e35944da10fcddc683d5d1e5b` |
| 紧凑比较 evaluation receipt | `529761dc036cbbb847c884f292a533606848eaa1c7b24db2587fb9ad6b0e1fb8` |

`artifact_bindings.json`、`compact/artifact_bindings.json` 和各自的 `binding.json` 保留实际服务器签发的 artifact ID、URI、摘要与文件对应关系。独立证明中的 alpha 原始小端 f64 字节摘要与仓库带类型/形状的 tensor digest 是不同摘要定义，不应混同。

## 2. Q30 信念与 Q32 权重

取 `S=2^30`、`T=2^32`。对原始 binary64 alpha 按其精确有理值计算：

```text
U[i,s] = floor(T * (alpha[i,s] + 1))
score_i = U[i,0] * (S-R) + U[i,1] * R
index = earliest index attaining the maximum unsigned score
packed = (((best_score + S/2) >> 30) << 7) | index
utility = (packed >> 7)/T - 1
```

HIA 导出 `choose_h3(ready:u64)->u64`。有效域是 `0≤R≤S`；宿主 belief 的精确定义为 `(1-R/S,R/S)`。所有 alpha 分量统一加 1，因此不改变最优策略。完整实现仅在严格更大时更新赢家，保留整数同分时的最早索引。独立证明确认本冻结模型的有效整数域没有最优同分点，因此不能把“最优同分执行案例”算作本次观察。

本输入的 alpha 范围为 -0.4784800803280182 至 1.5230076349625685；整数系数范围为 2,239,910,999 至 10,836,235,279。最大分数界为 11,635,319,033,766,608,896，加上舍入量后仍小于 2^64；部分分数超过 2^63，必须使用无符号运算。打包结果最多 1,387,038,115,839，小于 2^41，也可无损通过 binary64 JSON 数值传递。无效输入中的 u64 最大值则依然由 Python 原样序列化，不能通过 JavaScript 数值重序列化。

固定 Q30 输入上，系数量化对任一策略价值的误差单侧小于 `1/T`，所选策略的真实 regret 严格小于 `1/T = 2.3283064365386963e-10`，返回 utility 的绝对误差小于 `1.5/T = 3.4924596548080444e-10`。宿主任意 binary64 概率先按最近值、偶数平局规则量化到 Q30；适配器采用保守的 `1.5/T + 1/S` 价值误差界。独立审查利用实际斜率得到更紧的 regret 界 `6.694356014379046e-10` 与绝对价值误差界 `1.143435776805246e-9`，详见 `QUANTIZATION_REVIEW.md`。

## 3. 两处必须保留的 FP64 差异

完整和紧凑整数实现都保留以下差异。它们是量化改变临界决策的真实结果，不能被归入“全域 FP64 策略完全一致”。

| Q30 输入 R | FP64 / 精确原始策略 | 原生整数策略 | 根动作变化 | 精确 regret |
| ---: | ---: | ---: | --- | ---: |
| 55,658,493 | 9 | 13 | hold → hold | 6.878153925164412e-11 |
| 899,875,193 | 77 | 13 | emit → hold | 6.805311279504826e-11 |

这两个点的实际原生打包输出分别是 `719448786061` 和 `1246628767629`。两个版本的隔离执行均观察到了相同输出。204 个有效样本包含 195 个 margin 大于保守 `2/T` 界的分离样本与 9 个近临界样本；所有 195 个分离样本的策略均与 FP64 一致，两个索引差异位于近临界集合。

## 4. 精确整数压缩

独立审查从冻结原始 alpha 重新推导整数包络，没有依赖 HIA 源码或本目录的生成权重作为输入。对于每段的两个端点，逐一验证赢家严格优于另外 127 个策略，共 762 个严格不等式。每个分数差都是 R 的仿射函数；连续、无缺口的整数区间因此覆盖全部 1,073,741,825 个有效输入，无需枚举十亿次。

| 有效 R，含端点 | 唯一整数赢家 |
| --- | ---: |
| 0 至 55,658,492 | 9 |
| 55,658,493 至 899,875,193 | 13 |
| 899,875,194 至 1,073,741,824 | 77 |

紧凑生成器再次对实际绑定的 128 行整数权重检查这些不等式，随后只生成两个阈值分支和一个被选策略的分数计算。执行源码中的 alpha 常量由 256 个减至 6 个，打包/舍入/越界陷阱与完整规格相同，未增加新的近似。`COMPACT_REVIEW.md` 对区间边界、六个系数、端点打包值与源码作了独立复核。

`compact/weights.json` 保留完整基线权重的逐字节副本用于溯源；其中 `native_computation` 描述的是完整基线。紧凑实际执行方式以 `compact/compression.json` 与紧凑源码为准。

| 实际产物指标 | 完整 128 策略 | 紧凑 3 策略 |
| --- | ---: | ---: |
| HIA 源码字节 | 41,174 | 2,508 |
| ELF 字节 | 46,488 | 13,720 |
| 机器代码正文 | 36,602 | 1,721 |
| 编译器报告的函数栈帧字节 | 9,360 | 528 |

ELF 减少 32,768 字节，即 70.4870074%。安装评估器在 `artifact_bytes` 目标上报告 `outcome=improved`。回执同时明确 `net_optimization_benefit_proved=false`；本报告不把进程墙钟或带 FFI 开销的短调用时间解释为可靠加速，也不声称总优化成本收益已证明。

## 5. 实际执行证据

完整版本最初以相同 ELF 作为 baseline/candidate，检查工具链和工作负载，两侧各完成 204 次正常返回与 4 次预期 SIGABRT。随后完整与紧凑的真实对照沿用完全相同的 208-case workload：

| 最终比较 | 正常返回 | 预期 SIGABRT | 整数 oracle 不匹配 | 终止确认 |
| --- | ---: | ---: | ---: | --- |
| 完整 baseline | 204 | 4 | 0 | true |
| 紧凑 candidate | 204 | 4 | 0 | true |

4 个无效输入为 `S+1`、`2S`、`2^63-1`、`2^64-1`，均在隔离子进程中实际观察到 abort。工作负载只有 208 个不同案例；两侧重复运行不能被计为更多独立输入覆盖。最终回执的 `planned_workload_complete`、`report_complete`、`termination_confirmed` 均为 true，`adopted=false`。

本地适配器另在宿主 Bayesian feedback 中进行了 12 次真实 ELF 调用：从 p=0.05 与 p=0.95 各执行 6 个固定观测，使用 native 输出动作更新宿主 belief，再重新规划 H3。12 次全部逐位匹配整数 oracle，12 次分离样本策略一致，最大价值绝对误差为 `8.270914453470078e-10`，在任意宿主概率的声明界内。这是滚动 H3 再规划，不能称为一次由 native 独立执行的收缩时域策略树或完整 POMDP。

## 6. 加载一致性修复与失败保留

适配器对 binding 和每个产物一次读取为有界不可变 bytes；校验、JSON 解析和 ELF 加载都消费这些字节快照。ELF 通过 Linux sealed memfd 加载，保留 fd 生命周期，拒绝无法封印的环境。一个针对核验后文件替换的回归实际修改临时 weights 和 ELF 路径；适配器仍加载原已核验字节，返回正确结果，直接写入 memfd 被 `EPERM` 拒绝。摘要绑定仅表示完整性和一致性，不是权限或安全沙箱。

保留的失败包括：本地 Python 缺少 `fcntl.F_SEAL_*` 名称，核对实际 Linux UAPI 头文件后使用相同内核常量并成功封印；一次 emit 请求引用错误字段，在启动前被 `INVALID_ARGUMENT` 拒绝；第一次完整/紧凑比较因 baseline 属于另一个 context 被 `E_HIA_RECEIPT_BINDING` 拒绝。后者通过在比较 context 内重新导入、验证、直接编译原完整源码解决，得到与原完整 ELF 完全相同的摘要。没有改写绑定，也没有重放未知状态操作。相关失败与更正请求均保留于 receipts。

## 7. 证明边界与复现入口

Core admission 与实际 ELF encoding check 已通过。两种程序的 native lowering refinement 都是 `unsupported`；紧凑程序的独立证据明确指出 `int.mul.checked` 超出安装 Safe Core 验证范围。因此，全网格的数学/源码等价性和有限机器执行观察是两类不同证据，不能合并为全输入机器正确性证明。安装的路径仍是 v8 整数 HIA，不是已部署 FP64 v11 或十亿参数原生网络。

完整复现命令在 `tools/hcsn/direct_programmed_stem_20261227/hia_control/README.md`。源码生成器要求新输出目录；实际 HIA 重编译必须使用发现的 profile 与服务器签发的 refs。`file_manifest.json` 覆盖两个新目录内的文件，排除 manifest 自身和 Python 缓存。

主要证据入口：`isolated_summary.json`、`native_feedback.json`、`native_snapshot_regression.json`、`quantization_review.json`、`compact/isolated_summary.json`、`compact/size_comparison.json`。`receipts/native_runs.subtree.json` 与紧凑对应文件是从保留 measurements 页中提取的完整 `/native_runs` 子树；各 summary 记载原 artifact 摘要、字节范围和页面回执。完整 measurements 的后续 VM 内容未全部下载，本目录不把子树摘要宣称为完整测量文件的摘要。
