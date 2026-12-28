# Same-hidden v2：封闭外部重组漏洞

## 结论与版本关系

v2 已把 `PftVocabularySameHiddenPredictionV1` 的 `base` 和 `corrected` 两个字段设为私有，只提供 `base()`、`corrected()` 两个只读访问器。外部 crate 可以读取同一次求值结果，却不能把两个不同行的合法对象重新组合成此结果类型。真实外部编译正例退出 0，错配构造反例由 Rust 以 **E0451** 拒绝。

v1 的模型内部 `forward_hidden` 确实从同一行计算 base 与特征，但 v1 的公共结果字段允许调用者事后重组。因此，v1 的证据只支持函数内部路径；不能据此声称公共组合类型不可错配。v1 源码补丁、源码冻结、输入冻结和结果完整保留在相邻 `same_hidden_v1/`。发布到产品路径的适配器应使用 v2。

本轮仅修复类型封装和资格程序访问方式，数值公式、头部权重、特征生成器、系数分片和阈值均未改变。源码冻结比较的 258 个文件中，只有适配器和资格 `main.rs` 两个文件改变。96 个旧样本的四份输出，包括三个主要数值输出与一个边界特征夹具，全部与 v1 **字节一致**。这是一轮 API 修复资格复验，没有新训练、独立验证集或在线 Transformer 前向。

## 精确身份与构建范围

| 对象 | 身份 |
|---|---|
| Git 基础提交 | `35d3c729b985037bdf7ddd71f49537a34dac9758` |
| v1 源码冻结 SHA256 | `68f5f94587792b617059c7fc1e7ee6ac114779d2c1b28d5f00b72a4277a6e143` |
| v2 源码冻结 SHA256 | `2134ce3efba6e255522765a8097febfb4e414c591a88c3a98079a09344e6d33d` |
| v2 资格二进制 SHA256 | `f493da4ce3c8d6957a4d586de3b1d4d977c22d5bba47dbf46f82beca6dbe02cd` |
| 共同输入冻结 SHA256 | `8a5012e8d22db3d61b63b6bc09417a5cca48289d453fbe614ce1ac5cebd86c79` |
| v2 产品适配器 SHA256 | `f4dab8fff9ce6a435b98c073ec6c94c018c78e942e3893437d4bf5ab20bc047f` |
| 外部编译证据 SHA256 | `e98a25cb306ce0f21fdeb4df8a9f1ac78450191ae49de1aa8af204a695b4634a` |
| Rust | `rustc 1.100.0 (0ef1bc386 2026-11-09)` |

构建使用四个真实 crate：`hepta-types`、`hepta-learning-artifacts`、`hepta-infer-core`、`hepta-neuron`；资格程序通过路径编译三个真实 Agentd PFT 模块。外部边界检查把同一套 Agentd 模块编译成独立库，再编译另一个 crate 中的正、反例。没有用替身加载器或伪造数据验证此边界。完整构建耗时 **24.437397 秒**；格式化退出 0。

这仍然不是整个 `hepta-agentd` crate 的全依赖构建。产品 `lib.rs` 的模块声明与公开导出已包含在补丁内，实际全 crate 集成构建尚未完成。不能把这个模块级资格说成整个 Agentd 产品已接通。

相关原始证据为 [SOURCE_FREEZE.json](SOURCE_FREEZE.json)、[BUILD_RESULT.json](BUILD_RESULT.json)、[EXTERNAL_TYPE_BOUNDARY.json](EXTERNAL_TYPE_BOUNDARY.json) 与 [external_negative.stderr](external_negative.stderr)。

## 外部可构造性检查

外部正例仅通过共享借用访问结果：

```rust
pub fn read_lengths(p: &PftVocabularySameHiddenPredictionV1) -> (usize, usize) {
    (p.base().logits().len(), p.corrected().prediction.logits.len())
}
```

外部反例接受两个分别合法的类型，然后尝试重组：

```rust
pub fn mix_rows(
    base: PftProducedVocabularyBaseV1,
    corrected: PftVocabularyFeaturePredictionV1,
) -> PftVocabularySameHiddenPredictionV1 {
    PftVocabularySameHiddenPredictionV1 { base, corrected }
}
```

实际结果为正例编译成功、反例报 `E0451: fields base and corrected ... are private`。完整最小源代码保存在 [external_positive.rs](external_positive.rs)、[external_negative.rs](external_negative.rs)；库包装源为 [boundary_lib.rs](boundary_lib.rs)。检查仅针对 safe Rust 的公开 API；它不声称调用者提供的原始 hidden 已由某个真实 Transformer 产生。

## 96 行数值资格与算术口径

输入是已固定的 Parent 模型 `embed_out.weight`，从 F16 精确转为 F32；原始 F32 头部文件共 **25,755,648 字节**，SHA256 为 `c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6`。hidden 同为 F32。base 的既定口径是 **F32 权重与 hidden、按既定顺序进行 F64 点积累加**。这不要求与 PyTorch 既有 F32 base cache 按位相同。

| 检查 | v2 结果 |
|---|---:|
| 样本行数 / 每行词表宽度 | 96 / 50,304 |
| base 对独立 NumPy F64 最大绝对误差 | 0 |
| corrected 对独立 F64 最大绝对误差 | 8.881784197001252e-16 |
| 特征 φ 最大绝对误差 | 2.220446049250313e-16 |
| base 对旧 F32 cache 最大绝对误差 | 1.6209744160278206e-5 |
| base 对旧 F32 cache 平均绝对误差 | 5.664042683293308e-7 |
| 误差 / (gamma128 × 绝对乘积和 + 1e-10) 的最大值 | 0.05312271686783261 |
| base / corrected argmax 改变行数 | 0 / 0 |
| 头部新拒绝案例 | 14 / 14 |
| 原分片 / 原特征拒绝案例 | 16 / 16；19 / 19 |
| 独立汇总检查 | 11 / 11 |

11 项汇总检查包含拒绝案例的聚合结果，不能把这些数字相加声称独立检查总数。旧 F32 误差界是本次固定数据与声明算术模型下的实际检查，不等于对任意加速器归约路径的普遍认证。

四份输出与 v1 的长度、SHA256 均一致；精确记录在 [execution_v2/EXECUTION_RECEIPT.json](execution_v2/EXECUTION_RECEIPT.json)。数值结果与拒绝项见 [execution_v2/INDEPENDENT_COMPARISON.json](execution_v2/INDEPENDENT_COMPARISON.json) 和 [execution_v2/RUST_REPORT.json](execution_v2/RUST_REPORT.json)。

本次完成调用 native 用时 **1.837889 秒**，独立核对进程 **3.042254 秒**；进程记录的最大子进程 RSS 分别为 **139,300 KiB** 与 **526,492 KiB**。后一数值是到该步骤为止的子进程最大值。完整执行包装耗时 **5.101251 秒**，输入复制及核对另用 **0.126775 秒**。这些时间不包括构建、H 工具派发和证据传输。H 请求预算为 CPU 200% 与内存 1 GiB；没有读取实际 cgroup 限制，不能据请求值声称限额已被实测验证。

## 文件游标与完整字节绑定

头部加载器检查常规文件类型、精确文件长度、读取后的精确长度、完整原始字节摘要以及全部浮点值有限。它从调用者给定文件描述符的当前游标读取，不会静默 seek 到开头。对于精确长度为 N 的文件，游标为 4 时只剩 N−4 字节，读取后长度检查拒绝该输入；此案例已包含在 14 项头部拒绝测试中。当前范围不需要为此更改读取器或数值公式。

## 未完成调用的保留

准备外部编译检查时，最初的构建产物查找沿用了旧的 `target/release/deps` 假设，而当前 Cargo 产物位于 `target/release/build/.../out`。该检查在启动数值资格前终止；修正了实际产物目录发现。

随后第一次 native 调用完成了 96 行的主要数值输出，但旧拒绝测试使用 `create_new`，遇到了 v1 prepared 目录中已有的 malformed fixture，因而整次资格未完成。没有将它计作一次合格执行。其错误、输出摘要与当时源码冻结保存在 `execution_v2_incomplete_attempt1/`，另见 [RECOVERY_RECORD.json](RECOVERY_RECORD.json)。

完成调用只复制输入冻结中列出的 11 个文件到独立 v2 目录，再运行资格和独立对照；前后都核对了 v1 与副本的原始冻结字节。结果记录区分 **1 次完成调用、1 次先前未完成调用**。两次访问的是同一 96 个样本，不能把它们累计为 192 个独立样本。历史包装脚本 `run_v2.py` 与 `resume_v2.py` 为实际执行记录，含本轮私有工作目录及恢复前置条件，不是从空目录启动的通用入口。

## 发布与复现边界

精确父提交为上述 `35d3c729...`。根代理应建立独立研究分支，用最终 `tree_entries.json` 中四个产品路径和两个版本的研究附件构造提交，不覆盖移动中的 main。

在本轮最终 Git 内容已集成的 checkout 上，`build_reproduce.py` 依据 v2 冻结核对并复制每一个源文件；未变的资格依赖文件从相邻 v1 包取得。它只构建，运行例如：

```sh
python build_reproduce.py --repository /path/to/checkout --destination /tmp/pft-v2-rebuild --cargo /path/to/cargo
```

要重建历史 v1，应从明确父提交创建另一份 checkout，应用 `same_hidden_v1/PRODUCT.patch`，使用 v1 构建入口。直接用最新 v2 产品文件重建 v1 将被原 v1 冻结拒绝，这是预期行为。

对数值复验，需要授权持有者按 `INPUT_FREEZE.json` 准备一份干净的输入副本，创建空输出目录，然后调用资格二进制 `PROFILE PREPARED HEAD OUTPUT`，再用 `compare_same_hidden.py` 对相同四个位置执行独立核对。原始模型、hidden cache、分片、权重和大输出不放入 Git；发布的是固定身份、代码和完整结果证据。

## Agentd 与研究主目标的剩余距离

必要的 Neuron 与 Agentd `lib.rs` 声明、导出已经包含；结果字段封装漏洞本轮闭合。剩余工作是整个 Agentd crate 的集成构建，以及生产 owner/actor 调用此入口、把真实 backbone hidden 与所固定 checkpoint 的来源绑定、通过原有 admission/cancellation/revalidation/activation 规则消费校正结果。

现有 shared-terminal owner 仍然是真实的学习和发布调用者，本补丁没有把宽词表 PFT 入口安装到该路径。返回 authority 仍为 DENY_ALL，registry 和 CURRENT 未变化。

本轮没有证明从初始输入与最终输出唯一恢复全模型参数，没有把 PFT/FBSDE 的 Z 当成参数梯度，也没有证明多 owner 的分片留存就等于共同目标的高效去中心化训练。有限缓存上的算术一致性不能替代独立任务验证、旧能力保护、长程质量或端到端吞吐证据。
