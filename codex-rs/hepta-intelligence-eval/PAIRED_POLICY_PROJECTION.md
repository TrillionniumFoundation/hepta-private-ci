# 成对策略概率构造：证明、Colab 结果与原生资格

## 已完成的增量

`project_paired_policy_v1` 已实现一个确定性的 Q32 概率映射：在完整动作集合上，输出严格归一化、有行为策略支持、满足预先指定成对比值差界的分布，并在这个可行集合内最小化相对于提案的 L1 距离。实现直接使用现有 `ProbabilityQ32`，支持 1–128 个动作，时间与额外空间均为 O(K)。

本轮完成了解析证明、一次实际 HeptaRuntime Colab 有限精确算术实验，以及一次原生功能门。原生门 **35/35 通过**，其中七个为新构造测试，二十八个为既有 OPE 点估计与簇区间测试；130 个其他测试不在本次选择范围内。生产实现和两个公开导出在测试后保持原字节。随后仅将测试夹具中的五元组类型命名，消除新出现的类型复杂度 lint；最终测试源通过所选 crate 的严格 Clippy 编译检查，没有再次执行这些测试。

它提供了后续成对验证所需的概率构造能力。真实采样器、完整动作顺序与模型版本绑定、成对置信区间的产品接线、实际收益验证和持久准入，仍是下一层接入工作。现有默认评估与 authority 语义保持原有行为。

## 输入与输出合同

令 Q=2^32，行为分布为 m、比较基线为 b、未经约束的提案为 q。三者必须使用同一个完整动作顺序，每个分量在 [0,Q]，每个向量之和恰为 Q。基线应满足 m[a]=0 时 b[a]=0。参数 D 通过 `ProbabilityQ32` 限制在 [0,Q]，d=D/Q。

每个动作的整数界为：

\[
h_a=\lfloor Dm_a/Q\rfloor,\quad
\ell_a=\max(0,b_a-h_a),\quad u_a=\min(Q,b_a+h_a).
\]

先将 q 逐分量夹入区间，再按输入顺序用剩余上调或下调空间修复总质量。b 本身可行，故剩余空间足够，至多再线性扫描一次便能完成。返回的 c 满足：

\[
\sum_a c_a=Q,\qquad |c_a-b_a|Q\le Dm_a.
\]

所有交叉乘积均在 u128 内计算；D=m[a]=Q 时的乘积为 2^64，仍合法。实现拒绝一个 raw unit 的归一化误差，明确区别于旧 OPE 点核容许的一 raw unit 容差。零支持动作在输出中保持零。

若 A=Σ(q[a]−u[a])_+、B=Σ(ℓ[a]−q[a])_+，完整证明给出最小 L1 距离 2max(A,B)。规范动作顺序只决定多个最优解中的选择；调用方须绑定动作身份与顺序。该 API 没有随机采样、文件访问、模型推理、holdout 消费或发布权限。

## 与有效验证成本的关系

在实际策略对每个合法上下文均执行同一冻结构造的条件下，成对重要性比值差在全域有界，而非仅在已观察日志上有界。对 [0,1] 收益，候选与基线的最大绝对价值差也受到 d/2 的限制。因此减小 d 同时限制可获得的改善，不能把更窄的区间直接解释成更好的模型。

若 b=m，原生舍入后权重仍在 [1−d,1+d]，非零分母下代数 ESS 至少为 n(1−d²)。这个界描述权重集中程度。若行来自同一相关簇，它们仍不能被当作独立观测。

对预先规定且条件独立的簇，令 N=n²/Σn_g²，成对 IPS 的理想 Hoeffding 半径为 2d√(L/(2N))。正确倾向概率、固定策略、收益识别、簇独立性及实际多比较预算仍须成立。候选绝对价值区间需单独保留。将差值区间冒充候选价值，或者在读取同一 holdout 后再选择 D，均不符合这里的合同。

这些是条件推导。当前原生改动只实现概率构造，尚未改变产品中使用的置信区间方法。证明原文随冻结实验源保存在 qualification 子目录，保持其首次执行前版本。

## 实际 Colab 实验

一次实际 Colab CPU 执行完成了预先冻结的全部十一组矩阵，结果为 `PASS_FINITE_EXACT_ARITHMETIC`：

| 检查 | 原始结果 |
| --- | ---: |
| 小整数域完整输入枚举 | 528,163 |
| 对全部可行分布的 L1 距离比较 | 1,706,259 |
| Q32 确定性压力输入 | 1,344 |
| 额外完整边界向量 | 6 |
| 包含零支持的压力输入 | 336 |
| 可检查舍入 ESS 的实例 | 788 |
| 被拒绝的无效输入类别 | 13 |
| 记录的科学计算时长 | 11,076,492,345 ns |

输入源在执行前后均匹配冻结内容。原始输出、首次异常记录夹具和全部边界向量均已收回；原运行成功终止，所属运行资源经正常协议释放。十一秒描述这项有限算术实验，不是原生接口性能、真实训练速度或网络吞吐量。

原 profile 的进程级约束为一 CPU affinity、CPU soft/hard 45/46 秒、1 GiB address space、4 MiB 单文件上限和 64 文件描述符。该记录不能扩充为 aggregate cgroup 资源证明。此前 v1 只有计划、没有执行；v2 增补首次异常捕获与输出留存，数学模块、输入矩阵及数值门槛不变。

本目录保留原始 `projection_outcome.json` 及其 SHA256 `373a5597a37a1881675a3a962e56a50452ca51905b050442b105ff8bc39bb359`。源、预注册和 proof 文件可按各自固定摘要核验。

## 原生接口与功能门

资格基线为 `c4fe09f91c3d4082885ac3dabacdd0e80c0ea59b`。新模块私有，crate 仅增加函数与错误类型两个明确导出。没有新增依赖。原生实现的七个测试分别验证：

1. 6,975 个合法三动作输入，对全部 1/16 网格可行输出做独立 L1 oracle 比较，并核对原交叉乘积与严格总和；其网格与 Colab 小整数 oracle 的网格不同，不能把两者称作同一次试验。
2. 三个输入角色分别出现 ±1 raw unit 的总和误差时拒绝。
3. 空向量、长度不一致及 129 动作时拒绝。
4. 不受行为分布支持的基线时拒绝。
5. 128 动作上界下的规范质量修复。
6. 原 Colab 六个完整 Q32 边界向量互操作。
7. 真正调用现有 `estimate_ope`：在明确标注的两行合成数据上，IPS、SNIPS、DR 为 5/8，最大权重为 5/4，authority 为 `DENY_ALL`。

命令按仓库规范执行 `just fmt`、`just fix -p codex-hepta-intelligence-eval --locked`，随后执行一次：

```text
just test -p codex-hepta-intelligence-eval --lib --locked \
  -E 'test(paired_policy_projection::tests::) | test(ope::)' --test-threads 1
```

实际结果为 35 passed、130 skipped。原生数据包共有 42 个成员、41 个索引文件，根代理另行核验全部长度、SHA256 和十五个命令的三十份输出流。原包 SHA256 为 `5d801c88423cea44ee2ab9f910ce7786f8f1daec210fcd191702f7c60f83f3f3`。

第一次读取构建配置时发现固定提交对象未本地 materialize，另一次准备因源检出的 cone 模式断言而退出，两次均在编译与测试前结束，原异常保留。后续在独立对象库中按固定 Git blob 恢复原配置，用标准 sparse-checkout materialize 所需文件；原仓库配置和源码没有被改写。

功能门中的新测试类型复杂度警告随后由一个精确的局部类型别名消除。最终生产两文件与测试时完全一致，测试文件仅有该别名替换；严格检查为：

```text
just clippy -p codex-hepta-intelligence-eval --no-deps --locked -- -D warnings
```

所选 crate 检查通过。Cargo 的既有 `imbl` 未使用 patch 提示仍保留，不能把这写成全依赖、全仓零警告。别名修复后只编译测试，没有重跑功能门或 Colab；机器可读资格文件分别列出功能门源码与最终源码身份。

## 下一层实际接线

调用方需要在实际采样之前取得同一上下文的完整行为、基线与提案向量；将构造结果送入真实采样器；在日志中保存同一动作身份、模型版本与概率来源。若基线就是行为策略，可复用已经绑定的同一完整向量。否则旧策略评估及权重获取的成本需要测量。

成对区间接入应沿用现有共同 observation 与簇连接检查，另行表达差值统计量、独立绝对底线及比较族预算。最终发布须通过真实持久 owner、holdout 消费与现有准入路径。该构造单独不能提供这些业务证据，也不能据此宣布 PoN、分布式训练或整条自主进化闭环完成。

## 依据

- 本 crate 的固定 Q32 类型、OPE、confidence 与 product runner 源码；基线提交如上。
- [Hoeffding, 1963, *Probability Inequalities for Sums of Bounded Random Variables*](https://www.cs.rpi.edu/academics/courses/spring06/random/hoefding.pdf)：独立有界和的区间依据。
- [Dudík, Langford, Li, ICML 2011, *Doubly Robust Policy Evaluation and Learning*](https://icml.cc/2011/papers/554_icmlpaper.pdf)：离线价值估计及识别条件背景。
- [Dwork 等, NeurIPS 2015, *Generalization in Adaptive Data Analysis and Holdout Reuse*](https://proceedings.neurips.cc/paper_files/paper/2015/file/bad5f33780c42f2588878a9d07405083-Paper.pdf)：重复与适应性验证的背景。

本增量的目标是实现和验证一个可复核的构造及其工程合同，未主张新的统计最优性或文献优先权。
