# 可执行接口与调用方义务

## 原生 binary

在已审 409 Cargo 源树添加 `native_patch/codex-rs/hepta-ndu/src/bin/ndu-finite-law-numeric.rs` 的原文。原 Cargo.toml 支持自动 bin 发现，不需修改 lib.rs、四个算法文件或原 tests。以后允许的构建是 `cargo build --offline -p codex-hepta-ndu --bin ndu-finite-law-numeric`；本包没有执行它，也未声称 full-workspace CI。若采用原隔离 Cargo closure，应给依赖包一个显式别名 codex-hepta-ndu 并保留原 409 算法原字；不能把隔离构建说成整个 workspace。

worker 无 argv，STDIN 为有限 ASCII LF 行。第一行为 HELLO，最后为 QUIT。每行含单调序号；F64 用 16 位大端十六进制 word，digest 用 64 位 lowercase hex，拒绝 NaN/Inf、额外字段、非法序号、超 cap。请求 digest 不含末尾 LF。一次错误返回 ERR 并非零退出，客户端不重启。

- HELLO: `HELLO seq schema`。
- LINEARIZE: `LINEARIZE seq conditioning_sha q p xminus xplus yminus yplus`。
- VJP: `VJP seq handle original_linearize_request_sha mean_utility_bar z_bar`。
- QUIT: `QUIT seq`。

字段之间是 TAB。LINEARIZE 返回三个原生 digest、13 个 F64 数值（mean_increment、mean_utility、C、rawB、Z、两诊断 p、max_weight、scaled_total、norm_residual、condition、eigen_lower、solve_residual）以及 handle。VJP 返回同一 law/estimate 与 seed digest、两原子的 raw_weight/increment/utility bars、duration bar 和 solve residual。所有返回末尾是 DENY_ALL；该字符串不授予外部任何权力。完整 canonical request/return 字节由客户端先保留。私有 factor 在 worker 内限量保存，不由调用方编造。

## Python 主动选择入口

新 `research/` 与既有 `legacy/` 源目录可作为独立研究进程的显式模块路径。生产 import 路径不改。入口接受：
- 原 `Meter` 与已经进入的 `nobj_support.Patch`；
- 未来构建出的绝对 binary 路径、实际 SHA256、构建源清单 SHA256、固定 409 基 commit；
- 调用方的总预算/期限检查函数。

`NativeRecursiveScope` 在旧 Patch 的已知边界追加新 adapter 和 objective 的捕获，并在离开时只撤销自己追加的绑定。它的构造及退出不得被包进通用 Meter.call 去遍历 Popen/Path；入口已经显式保存全部普通数据 binding、native 原始输入和输出。adapter 的 __dict__ 只含原模块与 plain binding，进程/callback/factor 置于私有外部 registry。

示意调用（这不是自动训练脚本）：

```python
with NativeRecursiveScope(m, already_active_patch, approved_binary_binding,
                          before_compute=outer_budget_check) as native:
    actual = native.actual_from_retained_scores(tree, complete_hard_scores)
    proposal_object = native.proposal_from_retained_samples(tree, complete_pairs)
    cotangents = native.recursive_cotangents(tree, proposal_object)
```

原 `natural400_adjoint.proposal_pullback` 可直接消费 cotangents 的四个 map；完全不需要新的物理 reverse。完整已批准生成森林上的一个 proposal 入口是：
`native.propose_from_generated(generated4xN2, observations8, approved_targets8, which="recursive_ndu")`。
它真正调用原提案生成/评分代码和原 adjoint，返回合并的 825327 参数梯度与 embedding/missing bars。它没有 bank/eval read 或 owner commit。该调用会发生新的科学工作，当前**未执行且未获本包自动授权**。

## 实际研究 profile 的成功与比较范围

1. 请求来源必须是经过原 Tree/owner/kernel/input 验证的当前实际树。kernel p 来自该树的目标不可见创新；没有从 Step 导数反推概率或参数。
2. 原完整生成先于 targets 的门仍由调用方和既有 source 保证；本片不因为持有 targets 参数而自发读取新 target。
3. 相同新 profile 下，incumbent 与 candidate 的 recursive NDU 都应从完整 actual-hard scores 重新经此 adapter 备份。外部 CE 仍原定义；原 static baseline 没有 C0，不因此换门槛。不得把旧动态 C0 的保存词无声明当作 native 数值 profile 的 identical baseline。
4. 只有 complete raw returns、native 正常 QUIT/exit0、原 source/binary 身份、原 C0 residual/finite 门、所有必须的 physical/codec/CE 门和完整归档都成立，才可称一次新研究执行完成。源码 AST 不是这个完成条件。
5. 发生原生拒绝、raw line/schema/handle/digest 不合、进程失败、期限或保全失败，当前实验必须保留实际前缀并失败。没有改旧 source、放宽阈值、自动 retry 或落回旧闭式导数继续冒称 native 成功的路径。
6. 该 profile 不恢复 CE Phase I、不接生产 RunStart、不把 numeric receipt 当 artifact 认证、不经过 Q24 量化再宣称仍是连续梯度。现有稳定回归/精度转换接口保留，后者如要生产接线须另获原 admission 许可。

## 精确调用差分

`MINIMAL_CALL_CHAIN.patch` 由原文机械生成，只含：
- objective 研究副本的 native opt-in、真实 conditioning、profile 标识与 native external 反向拒绝；
- pool 研究副本的 objective import；
- proposals 研究副本的两个 import、recursive-only、native flag 与 upstream bars 保存。

`NEW_NUMERIC_BINARY.patch` 只是新增一个 bin。原 qvi/core/adjoint/heads/input/terminal/old driver/old adapter 和全部 409 算法文件原字不动。44 个 legacy Python 文件作为完整现存接线参考闭包保存；没有声称将这些旧运行器用于新资格或训练。
