# 精确贡献扣除与模型遗忘：固定父权重、逐轮 Q24 和重建边界

日期：2026-12-04。本文是本轮新增的撤回边界推导，接在既有表示、并发和技能组合推导之后，不将这些旧推导重复计为新成果。

**结论：新增多源 `subtract` 可以正确移除当前充分统计中的原贡献，但不能据此声称最终模型已遗忘该来源。父权重、encoder、冻结通道、超参和后继版本均可能保留影响。实际每轮 Q24 舍入还会让一个最小单位的影响长期残留。**

## 1. 与当前源码对应的已审边界

只读快照的 checkout HEAD 为 `3a001eaa79bdfc149d42afbd3120a327c80a1939`。新增 `SourceSet.subtract` 当时尚未提交，下面清楚区分 HEAD 对象和工作区对象。

| 源文件 / 函数 | 观察到的 Git blob | 用于本推导的实际语义 |
|---|---|---|
| `cell_head_action_only_source_set.rs` / `CellHeadActionOnlySourceSetV1::subtract` | 工作区 `2919bfbfbce1a4311a3274cb33bafea88d0004fb`；HEAD 原对象 `8861ffa41e780649b1c5f1b4728a2f957b75b88e` | 精确 context 查找，调用原单源 subtraction，再规范重建所有剩余 sources；最后一个来源移除时返回 `None`。 |
| `cell_head_action_only_statistics.rs` / `subtract`, `validate_update_inputs`, `fit` | `db4b79349547a3049780319ba4900cb9f7d67178` | 保留原 parent、binding、supervision 和 head_scope；不是任意可换父版本的原始 Gram 接口。 |
| `cell_head_ridge_statistics_core.rs` / `MomentView::subtract`, `MomentView::fit` | `63b06db259c00b80874bef94c0efe1a615f18ffc` | 扣除原始 Gram/RHS；拟合时另外加 `ridge I` 和 `ridge × parent`；仅改目标 action rows，其他参数来自 parent；FP64 解逐项 `.round()` 到 Q24。 |
| `cell_head_ridge_solver.rs` / `solve` | `908c1139c2ea63806400596bea9eb122740a37ca` | 有界 FP64 Cholesky 求解及数值诊断；不是区间证明或任意平台位级一致性保证。 |
| `cell_head.rs` / `CellHeadV1::evaluate` | `262a6c05683efccb30f416cda614493c39a5bec8` | 真实推理还使用 encoder、generation、value、uncertainty 和 abstain threshold；并非只看动作 argmax。 |

完整 SHA256、字节数、函数位置和只读源码快照位于 `withdrawal_source_review/SOURCE_IDENTITIES.json`。本研究没有改动这些源码，没有将 Fraction 检查冒充 Rust 编译或原生测试。

对新增 `subtract` 的独立静态审查没有发现当前贡献扣除的身份或算术回退问题：先验证精确原 contribution，再 clone 剩余 source 集，失败不修改任一输入；规范重建保持各来源原解释。它的正确性范围是**同一固定父版本下当前贡献的排除**。授权、持久化、撤回后采用和全历史遗忘属于其他边界。

## 2. 命题：父 prior 中的来源影响在扣除后仍存在

逐个动作考虑列向量参数。令保留样本的增广特征矩阵为 `Z`，标签为 `y`，`G=ZᵀZ`，`h=Zᵀy`，ridge 系数 `λ>0`。当前父参数为 `p_s`，它已受到待撤回来源 `s` 的影响；在声明的干净历史中，对应父参数为 `p_0`。

在完全相同的保留特征、标签和超参下，当前统计扣除后的实数目标解为

\[
w_{\mathrm{del}}=(G+\lambda I)^{-1}(h+\lambda p_s).
\]

从干净父版本重建的对应解为

\[
w_{\mathrm{clean}}=(G+\lambda I)^{-1}(h+\lambda p_0).
\]

两式相减得到

\[
\boxed{w_{\mathrm{del}}-w_{\mathrm{clean}}
=\lambda(G+\lambda I)^{-1}(p_s-p_0).}
\]

**证明。** 两个目标的一阶条件分别是 `(G+λI)w=h+λp`；`G` 半正定且 `λ>0`，所以 `G+λI` 正定并可逆。相减即得上式。因为 `λ(G+λI)⁻¹` 可逆，实数解相等当且仅当 `p_s=p_0`。

若 `v` 是 `G` 的特征向量、特征值为 `g≥0`，对应影响乘数为 `λ/(g+λ)`。尤其 `Gv=0` 时影响完全保留。新的保留样本没有覆盖的方向不会因扣除当前贡献而自动遗忘。

这是实数解的命题。Q24 可能将很小的不同实数解舍入为同一整数，不能把上式误述为每一种 Q24 输入都产生不同字节；下面反例的差异恰好可由 Q24 精确表示。

### 与 action-only one-hot 目标一致的精确反例

用一个始终为零的非偏置特征，增广特征为 `(0,1)`，两动作，`λ=1`。矩阵每行依次写非偏置权重和 bias。

1. 干净父动作参数是 `[(0,0),(0,0)]`。来源 A 的 one-hot 标签为 `(1,0)`，一次拟合后父参数变成 `[(0,1/2),(0,0)]`。
2. 现轮精确扣除 A 的贡献，只保留来源 B 的 one-hot 标签 `(0,1)`，但父 prior 仍是上一步结果，拟合得到 `[(0,1/4),(0,1/2)]`。
3. 从干净父参数仅训练相同 B，得到 `[(0,0),(0,1/2)]`。

两模型的动作 argmax 都是 B，准确率可以完全一致，但第一个动作 bias 仍差 `1/4 = 4,194,304` 个 Q24 单位。统计没有 A 的行，与模型没有 A 的影响，是两个不同命题。

没有剩余样本时，prior-centered ridge 的实数最优解就是 `p_s`。因此 `subtract` 返回 `None` 仅表示无剩余贡献，不能被宿主解释成“回到 parent 即完成遗忘”。

## 3. 命题：逐轮 Q24 冻结不能合成为一次实数映射

当前 `MomentView::fit` 使用 `.round()`，半整数向远离零方向舍入。设 `q=2⁻²⁴`，第一动作的父 bias 恰好是一个单位 `q`，每轮保留数据对此动作的 `G=1,h=0,λ=1`。每轮实数解是父 bias 的一半，但实际冻结为

\[
Q_{24}(q/2)=q.
\]

因此第一轮、第二轮、后续每一轮均保留同一个 Q24 单位。两轮未舍入映射合成后再冻结却是

\[
Q_{24}(q/4)=0.
\]

这给出一个精确反例：将多个实数 ridge 更新的矩阵相乘，然后只舍入一次，不能替代实际逐轮版本重建。它也说明不能仅由实数收缩乘数宣称原生 Q24 源影响最终必然消失。

本反例使用二进制精确数，FP64 中 `q/2` 可精确表示，不依赖病态矩阵或浮点误差。它仍是数学对应检查；实际 Rust 回归结果由实现任务分别提供。

## 4. 可以严格检查的两层标准

### A. 当前固定父版本下的贡献排除

这对应新增接口可支持的局部主张：

- 原 contribution 的 source context、row ID 和内容承诺完全一致，不能用同 ID 的不同输入、特征或标签扣除。
- 剩余 row 集与逐源规范重建一致；Gram/RHS 等于从剩余原 contribution 重建的结果。
- 原 parent、encoder、target semantics、head scope 和数值 profile 保持不变。
- 再次扣除已不存在的相同 contribution 被拒绝，失败没有修改旧对象。

这四项可以支持“当前原贡献已从统计中排除”，不能自动升级成模型遗忘。

### B. 相对已声明历史的受审干净重建

更强主张必须先固定比较对象：**相同受审训练算法，在指定干净 anchor 上，仅使用保留的数据、依赖和随机性所得到的模型。** 不能只给一个“unlearned=true”。

| 必须核查的条件 | 不满足时的处理 |
|---|---|
| anchor 早于该来源在所审 update 历史中的首次影响；其相关组件有完整依赖记录 | 无法证明 anchor 干净时保留未确定状态，不能补一个 hash 或 bool 代替 |
| 保留 encoder、feature law、targets、超参、mask、样本选择和接受规则均未受该来源影响 | 重算受影响表示、标签或选择；不能只扣该来源的 Gram/RHS |
| 所有受影响 action、value、uncertainty、threshold、router 和缓存均在依赖闭包中 | 重建或失效对应组件；action-only 数值成功不足以通过 |
| 从最早受影响版本开始，按原算法逐轮求解、Q24 冻结、拒绝门和版本规则重放 | 不得用未舍入复合矩阵或跳过原接受门替代 |
| 新 artifact 持久化、真实 runtime 重载、旧后继与待发布版本失效、采用时重新检查撤回代数 | 尚未完成时只能报告候选重建，不能报告已部署模型遗忘 |

模型比较应覆盖完整推理状态和运行语义；generation 与撤回审计元数据允许按明确重建协议演进，不应靠删除重要元数据强求旧新 artifact hash 相同。相同准确率、有限 probe 的相同输出，或同一参数对象可由不同数据产生，都不能证明某数据从未被使用。

这里的干净主张只针对有可审计身份的 update 历史；不知道基础预训练数据时，不能延伸成整个基础模型从未见过该来源。

## 5. 降低重建成本的数学机会，以及现 API 的禁止边界

若表示、targets、超参、保留行和接受规则均固定且独立于待撤回来源，可以从最早受影响的干净祖先开始，重新计算变化的统计，然后按原顺序重放后继小型 ridge 求解。以前不受影响的前缀无需重做。**归纳证明**很直接：干净起点相同；每步的合法保留输入、确定算法、舍入及门相同，就产生相同下一状态；由此整个后缀与受审参考重建相同。这个方向不需要把每轮换成 BP。

但是，**目前接口不能把旧 `Statistics` 对象直接拿到新 anchor 上拟合。**

- `CellHeadActionOnlyStatisticsV1` 私有保存旧 `parent`、`binding`、`supervision`、`head_scope`。
- `from_samples` 的 context digest 绑定当时实际 parent；`validate_update_inputs` 检查上述完整身份。
- `MomentView::fit` 在算术之前要求 `parent == self.parent`。
- 特征批的 encoder/generation 身份也不是可随意改写的数值注释。

因此“复用数值 G/H”只是满足条件后的数学优化机会；**还需新的受审重新绑定协议，或由真实 owner 使用合法原样本/重新生成的特征批构造新统计**。直接改 parent digest、复制私有字段或重命名 source 绕过 Binding 检查，既不符合现 API，也破坏本证明所需的输入身份。

如果 encoder 或样本选择本身受该来源影响，旧 G/H 已不表示新的参考目标，必须重算相应 features/selection。没有完整依赖和原材料时，不应宣称这种重建已经可做。

## 6. 在线 agent 的额外因果边界

“在保留的已观察数据上重训”与“世界从未使用过该来源时会发生的全部轨迹”也不同。来源 A 可能改变策略，策略选择动作后才产生来源 B 的观测；B 的直接作者身份不意味着它与 A 因果独立。

设在真实历史中策略只执行动作 `u`。两个环境在 `u` 上完全相同，在未执行动作 `v` 上不同。没有 A 时策略本应执行 `v`。仅凭已记录历史无法区分这两个环境，而对应无 A 轨迹不同。因此无法从现有日志普遍恢复完整的无 A 世界。

产品可以声明、实现和验证相对固定保留记录的算法重建。若声称更强的因果消除，则需要环境可重放、反事实覆盖或其他额外假设，不能由当前 `source_digest` 或减法推出。保留行还应记录产生它的 behavior model/encoder/target 依赖，避免把直接来源标签误当成完整因果来源。

## 7. 本轮实际检查

命令：`python verify_withdrawal_semantics.py`。只用 Python 标准库 `Fraction`，不下载模型，不调用 GPU，不发外部请求。

本轮最后一次结果：

- 432 组 2×2 正定 ridge 精确恒等式全部满足；
- one-hot 父 prior 反例：扣除后第一动作 bias 为 `1/4`，干净重建为 `0`；
- 保留数据零空间方向原 `3/4` 影响完全保留；
- 最后一源移除后空数据目标仍返回受影响 parent；
- 受来源影响的 ridge 给出 `1/2` 与 `1/3` 两个结果；
- 受来源影响的 encoder 给出 `4/5` 与 `1/2` 两个预测；
- 每轮 Q24 冻结 32 轮后仍为一个单位，两轮实数合成后冻结为零；
- 运行耗时约 0.080 秒，具体回执保留在 `withdrawal_exact_results.json`。

这些是精确小型命题检查，没有构成真实用户遗忘、完整原生测试或长期模型质量证明。

## 8. 对照的一手文献

- [On the Necessity of Auditable Algorithmic Definitions for Machine Unlearning，USENIX Security 2022](https://www.usenix.org/conference/usenixsecurity22/presentation/thudi)：强调应在算法层面定义和审计遗忘；仅凭模型接近或某条轨迹不能证明数据缺席。
- [Adaptive Machine Unlearning，NeurIPS 2021](https://proceedings.neurips.cc/paper_files/paper/2021/hash/87f7ee4fdb57bdfd52179947211b7ebb-Abstract.html)：删除请求随已发布模型自适应选择时，需要额外保证，非自适应条件不能自动沿用。
- [Reconstruction Attacks on Machine Unlearning: Simple Models are Vulnerable，NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/bd996108ed57d388866ca6deb7acf6cb-Abstract-Conference.html)：模型精确更新和隐私是不同维度，公开删除前后的模型也可暴露被删数据。本报告的局部撤回代数不提供隐私保证。
