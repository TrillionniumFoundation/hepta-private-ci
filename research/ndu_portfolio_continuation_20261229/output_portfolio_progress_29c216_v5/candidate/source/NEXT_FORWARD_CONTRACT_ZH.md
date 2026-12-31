# 下一次真正前向的参数接口与 utility clock 分离

本包会输出 `FORWARD_HANDOFF.json`，把保存候选选择直接变成可由下一个独立任务消费的精确参数输入。它不是自动执行器。记录包括本次 SELECTION_RECORD 的 pin、原固定输入身份、before/after 的三项约分 Fraction 字符串对、选中 id、原算子身份，以及所有 future source/actual 的空槽。

## 1. 参数到完整物理图

已审 physical primitive 的调用 ABI 是：

`physical_model.build_graph(tuple[Fraction, Fraction, Fraction]) -> complete graph`

其源码 SHA 为 `2885a606e296a17a05374e79a583d623f19d99c79784abf48fa8ee5ee5dc97fb`，父 MF 为 `3d477e16ae8261a53f49a5b3281acbce60d112ad261742ab3c7a738ce25a0fc8`。下个任务先按两项字符串对恢复精确有理 theta，核三维、约分、[-1,1]^3 和选中记录 pin；不把它改成 float 后再造输入。source 仍需完整新外层准入，不能只信本段文稿中的函数名。

图生成必须重新保存该 theta 的完整 origin、latent/raw、law p、portfolio alpha、clock、现金、合法动作和固定 own choices，仍为两请求固定 mu。每个 primitive 的 JVP 是固定 history 的共享 theta 总导数；scalar adjoint 与这些总导数组合一次，不同时再沿 physical parent 重复累加。真正前向及其独立保存核要有自己的新 key、source-before/after、全部原件、exit/logs 和 root admission。

## 2. 两种明确区分的后续任务

### 2.1 原 gamma=4/5 的复验

如果只复验原目标，后续必须保持原 h、beta、gamma、费用、mu、own policy 和 primitive。一份 fresh baseline 和一份 fresh selected-theta 的完整原件可与本次相应旧点包围比较，但不能把旧保存点改名当作 fresh 结果。旧13点中的选择仍是候选选择，实际新参数应用由另一个显式 owner 接口完成。

### 2.2 优先的 utility-clock gamma=1 后继

原负值目标带 gamma<1，纯等待也可能提高效用。对同state deterministic Flow、post fee=0、Stop 值 S<0，有

`Flow-Stop = (gamma-1)S-c_pre`。

若 `c_pre<(1-gamma)(-S)`，没有质量改善也会得到正增益。这是目标含义，不是本次保存算术的错误；因此下一次真正方法验证优先另立 gamma=1、显式时间费用 profile。该 profile 是新的算子，不可把当前 gamma=4/5 证书直接迁移。

新任务须先冻结至少这些字段：gamma=1；h 与 beta 的意义；每次 flow 的显式非负时间费用；Stop/Reset/setup/emit 的位置及一次扣费；允许的物理步数与现金预算；外部 mu 与原始输入；同一个候选 theta 和重新计算的 baseline。若新增时间费用改变现金合法mask，图与策略表也须重建并重新资格，不能只改 value row 的一个常数。

本次选中的 theta 只能作为 gamma=1 后继的一个预先指定候选。它不继承严格改善保证。新目标上的接受门仍要求同一新目标的 `candidate.lower > baseline.upper`，或者另有完整有效的增益区间下界>0。所有旧候选证书保留原 gamma 标签；不得跨目标取交集。

## 3. 审核后可调用的最小边界

下个任务的准备器消费 `FORWARD_HANDOFF.json` 和本次实际 root admission；若本次 HOLD，可明确保留 theta0 或停止，不得偷偷改选另一未证点。准备器输出独立 `FORWARD_REQUEST.json`，至少有 source MF、profile identity、baseline theta、candidate theta、selection pin、primitive pin、固定 raw inputs、policy identity、operator/cost/clock 全字段及 root review。

本包 FORWARD_HANDOFF 里的 `future_source_manifest`、`fresh_baseline_actual`、`fresh_candidate_actual` 和 `applied_parameter_owner` 都为 null；`execution_authorized=false`。这些槽只能由将来真实的 root 任务填成另一个对象，不能回写本 frozen source 或本次只读记录。
