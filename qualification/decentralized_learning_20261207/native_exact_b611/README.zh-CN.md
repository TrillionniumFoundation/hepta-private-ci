# 原生精确数值校验：相同有理数关系与实际进程成本

本切片直接处理前一研究中观察到的瓶颈：Python 精确校验最大实例需约 3.4 秒，而原生拟合约 0.202 秒。新增的是独立研究 executable，不是一个权限、执行或效用凭据。它没有运行新的训练或 fresh 评估，也没有发放收益。

## 1. 实现与精确范围

原生 `native_exact_relation` 读取原始输入、规范 CellHead artifact 和实际输出记录。原 codec 重新核对 artifact 字节、内容摘要、维度和参数范围；随后以独立整数计算核对训练/验证 logits、完整 k+2 通道输出范围、非负 uncertainty、冻结通道和相同/下一代关系。

`native_successor` 仅检查相应 generation 的数值关系。`standalone_parameter_readback` 明确要求同代独立构造头，不能被称为继承或 ModelUpdate。二者都输出 `model_update_lineage_verified=false`。拥有正确摘要的文件也不证明来源、一次真实运行、独立标签或有效权限。

目标和证书保持不变：J(B)=SUM||ZB−Y||²+λ SUM||B−B₀||²，包含 bias；r=Zᵀ(ZB−Y)+λ(B−B₀)，所以 J(B)−J*≤||r||²/λ。λ 通过实际 binary64 位模式分解为精确 a/b，包括最小 subnormal。未约分分子/分母按有理数相等比较，而非字符串相等。

原 Q24 边界为 d≤4096、n≤256、k≤16、|x|/|w|/|bias|≤8Q。原始点积绝对值小于 2⁶⁷；完整整数输出边界进一步使误差 |e|<2⁵²。因此 Σe²<2¹¹⁶，|Σz·e|<2⁸⁷，|ΔQ²|≤2⁷⁶，ΣΔ²<2⁷³，均可用 i128。平方及累加另有 checked overflow 拒绝。a/b 及最终残差平方使用 `num-bigint=0.4.6`；这个包已在原 Cargo.lock 中，本切片只增加研究 example 所用的 dev-dependency，没有更新其他包版本。

精确分母仍是：J 的 bQ⁴、gap 的 abQ⁶；最优值下界分子为 max(0,J_num·aQ²−R²)。完整数学与输入合同保存在前一研究中。

## 2. 实际验证结果

- 4/4 原生单元测试通过，覆盖解析可知最优解、一个 Q24 量子的扰动、同代/下一代不可混淆、bool 分数、输出越界和最小 subnormal。
- 12 个此前原生规模实例，以及 24 个真实 Qwen 特征上的原生/BP 参数结果，共 36 个候选，五个精确有理数结果逐项与已封存 Python 结果相同。
- 9 个实际子进程拒绝控制全部通过：数值/boolean 输出篡改、父参数不匹配、零 ridge、boolean 标签、错误代关系、artifact 摘要篡改、超大输入以及参数合法但输出越界。保存实际 stderr，没有把任意非零退出都当成目标负控。
- 所有原输入先对照原证据 manifest 的 SHA256 和字节数核验。原 archive SHA256 为 `57c19a1d41d2b026f28a52160bc5edec4e99a23846f585afdd288ae433eb3851`，manifest 为 `e928396682f6811535d9dfbb1967d8cb2e1df3593867ba3bf7b6c946f32c8746`。

此次没有修改原候选，没有使用新训练数据，也没有因重复读取而产生新的独立样本。

## 3. 配对执行成本

在预先固定的两个实例上各运行 ABBA 和 BAAB，A 为 Rust 实际子进程，B 为独立 Python Fraction 子进程，共 16 个配对执行。每次都重读输入、验证精确关系并写新结果。Rust 还执行原 canonical artifact digest 检查；Python参考侧没有这一独立 codec 检查，因此不把二者说成完全相同的防护程序。

| 实例 | Rust wall 中位 ms | Python wall 中位 ms | wall 比值 | Rust CPU 中位 ms | Python CPU 中位 ms | CPU 比值 |
|---|---:|---:|---:|---:|---:|---:|
| 256×4096、16动作 | 89.469 | 3230.419 | 36.11 | 66.964 | 3179.707 | 47.48 |
| 35×1024、6动作、λ=.01 | 11.588 | 85.967 | 7.42 | 4.350 | 78.107 | 17.96 |

最大实例的 Rust 内部 verify 为约 47–49 ms；小实例约 1.26–1.38 ms。内部时间不包含最终 JSON 序列化、fsync 和 stdout；表中完整子进程 wall/CPU 包含这些环节。观察 wall 包含父进程 wait/监控开销，不能当作纯内核执行时间。

首个原生校验冷启动为 755.269 ms、CPU 4.573 ms，完整保留，没有从 raw campaign 删除。配对阶段是已运行过校验后的状态。这些是同一主机上有限次数的观察，可能有其他研究工作并发；不提供跨硬件或任意输入的速度保证。36 正例、9 负控、16 配对子进程的整个 campaign 为 15.215399667 秒、子进程累计 CPU 13.785484 秒。

结果表明此次实现确实消除了 Python 算术循环造成的主要验证瓶颈。它不是 BP 训练加速比，也不改变前一 Qwen 诊断的负面验证收益。

## 4. 源码身份与保留记录

新模块通过 `just test` 后才进行 release 执行；完成全部实际 campaign 后按仓库要求运行 scoped `just fix` 和 `just fmt`。测试源码经相同 rustfmt 参数变换与最终源码逐字节比较，未在 fix/fmt 后重跑测试。

随后仅补仓库要求的参数名注释，包括前一研究入口中四个 numeric literal callsite。依据来自真实本地签名：BigInt `from(n)`、`pow(exponent)`，本地 `ridge_fraction(value)`，Vec `resize(value)` 与 process `exit(code)`。初版文本比较器因 rustfmt 给 tuple 添加尾逗号而拒绝；该失败保留。随后采用“声明的注释插入→原 rustfmt→最终字节相等”的构造式检查，保留完整转换记录，不将失败删除，也不声称重新跑过测试。

所有 module 小于 500 行；生产库算法未改，研究 dev-dependency 的 lock diff 只有 codex-hepta-neuron 依赖表的一行。新返回字段只描述数值关系。真正的 Evaluation、ModelUpdate、全来源撤销、完整成本认证和 PoUW 仍由对应 owner 与协议承担。

## Required Bazel lock gate

The added pinned research dev-dependency also requires the repository Bazel lock refresh. `just bazel-lock-update` completed with exit 0 in an isolated checkout of the exact delivered source. `MODULE.bazel.lock` and all tracked files remained unchanged; its SHA256 is `366b2121f31377b8262528a3afb8d0168b56b4f5d23b61d8eb2af2242a7f60a1`. Existing platforms/rules_cc resolution and libgit2/libssh2 annotation warnings are preserved. This is a lock-refresh gate, not a Bazel compilation or test claim. No post-format test was run. The separate gate archive retains the original runtime request, terminal witnesses, stdout/stderr and inputs.
