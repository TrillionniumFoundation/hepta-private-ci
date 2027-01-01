# 直接gene编辑、重新准入与回退接口审计

本审计只据当前具体接口判断。新增实现仅完成独立查询组合，没有修改旧owner或为其注册新codec。

| 环节 | 可复用接口 | 已支持边界 |
|---|---|---|
| 概率bank authoring | `numeric_belief_20261231.model.Belief` 与 `exact_integer_belief_20261231.model.ExactBank` | 完整F32数组、parent；再限定对称精确Q16和正质量profile |
| 目标gene authoring | `ndu_alpha_20261231.compiler.compile_head` | 完整F32 utility、cost、discount与有限horizon；精确Bellman重编译，无梯度拟合 |
| 完整head重新准入 | `ndu_alpha_20261231.model.NDUHead` | 重建metadata、全部系数/误差/policy；新包装检查Q24、范围和行预算 |
| 状态准入 | 冻结R2 `BoundExactBank` | model/archive/config/budget/runtime及完整prior；不能重贴旧state标签 |
| 原始head重载 | 保留旧完整NPZ后重新准入 | 实际observe→terminal→observe，最终完整决策对象恢复；无active-pointer操作 |

仅检查F32有限值或patch preimage，不足以证明整个head仍满足Bellman语义。单个系数被修改而未重编译时，现有完整准入拒绝它。本次没有新增原生F32 patch调用；改变控制目标也不能称为原目标下的质量提高。

## 持久采纳与回滚结构

`leased_stem_20261230.owner.Owner.adopt` 已有SQLite事务、expected_epoch、candidate.parent、任务/retention检查和lineage记录；通过后只切换未来请求使用的active model，旧session保留lease。`rollback` 限于当前cell已有lineage并递增epoch；`revoke` 是明确停止旧lease的另一个动作。

`persistent_belief_cell_20261231.owner.BeliefOwner` 复用该事务结构，并加强完整payload/runtime/cache、历史input/receipt及祖先prefix检查。但其codec registry目前仅含numeric Belief和RegimeBelief。EIS1状态、完整bank/head组合、原生slot执行、可执行预算、pending请求和决策目标尚需专门适配。NDU head自身没有旧owner所需的parent/initial/step完整模型接口。增加codec名字不等于完成采纳或回滚。

概率bank gene变化后，原state的model/archive/config/budget/runtime可能失配，不能改标签继续。可借鉴新版本genesis或完整原始观测prefix重放；重放数值观测不能重新执行外部动作或记虚构新观察费用。旧lease必须保留其原身份。

已有owner的evaluate回调是受信任应用代码，protocol字符串与case数量不是独立认证见证。本次算术/接线资格没有替代科学质量及retention门禁，不触发自动采用新bank。

## finite episode的具体缺口

当前默认query不保存原horizon或policy承诺。下一模块必须固定完整head/model/runtime、root policy、剩余horizon和实际费用账本；observe只有在真实原生更新成功后才能推进cursor、减horizon、沿minus/plus child row转移并计费。未执行、拒绝或失败观察不能推进上述量。terminal收益也须由独立环境记录，不能把价值函数输出直接当作实际收益。

gene变更会使旧policy承诺失效，必须显式结束或重建任务版本。独立Fraction环境可枚举有限分支核对首次观察无transition、后续clock、折扣成本与terminal收益；有限模型结果不能推导生产收益、全模态能力或无界RSI。
