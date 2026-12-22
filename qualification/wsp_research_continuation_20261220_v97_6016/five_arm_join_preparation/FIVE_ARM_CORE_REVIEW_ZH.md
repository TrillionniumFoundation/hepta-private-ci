# 五臂保存数据核心的纯源码独审

被审对象：`/tmp/wsp601614-root-v97-five-arm-join/source/five_arm_join_core.py` 全文。没有导入或执行该模块，没有新数据扫描、Actor、PMF生成、DP、solver、抽样或资格。

## 核心公式与字节接合

`verify_return_projection` 以完整50字帧SHA及G graph摘要绑定17字节投影，动作采用首个合法最大值；selected-score 与 belief直接截取原F64字节，不重新格式化浮点，因此signed zero也受原字校验。50字布局中 q为0..5、belief6、mass7..39、bank40..48、logit49；四臂保护切片与此相符。

PDI使用候选自己的保存occupancy乘父Bellman优势，值与calls两式符号正确；终止calls=1、继续calls=1+期望子calls，收益继续减原edge fee。父臂逐状态Bellman等式也被检查。first-hit流只在动作仍相同时向后传播，在首次动作分歧截断，适用于固定完整历史DAG与同law环境。支持区间[-5/2,1]下，均值界(7/2)δ、calls界6δ、CVaR95界min(7/2,(7/2)δ/(1/20))均正确。

交互项逐状态恒等式为 dQB(AQB−AQ−AB)+(dQB−dQ)AQ+(dQB−dB)AB，展开等于dQB·AQB−dQ·AQ−dB·AB。分别汇总值/calls后等于VQB−VQ−VB+VP。源码明确不把CVaR写成这种加性路径分解。

pooled CVaR先按每个世界的等权重合并完整PMF，再取最低收益5%作为上尾损失，正确处理边界原子分割；不是世界CVaR的平均。新48个描述性对比没有冒用或扩张原28事件置信族。两套独立实际forward最后逐字比较完整返回，和从源码推测law无关是不同证据。

## 报告需明确的三项范围

1. `joint_cancellation_rows` 当前条件是联合回到父动作且“任一”单臂改变（OR），不是此前理论禁止的“两单臂都改变”（AND）。这是一个合法更广的描述计数，不能据该字段非零判违反定理。精确例子：仅STOP、continue1、terminal4/5合法；父continue=1、terminal=±3/4；Q将continue改1/2；B将terminal改±1/4。动作依次为(1,4,1,1)，OR计数1，而禁止的AND模式不成立。原完整contingency表足以另行计算两者，建议文档使用“至少一单臂改变后联合返回父”或增加独立AND标签，勿静默混同。
2. `finite_cohort_strict_gain` 是三指标Pareto至少一项严格，不等于任意非负NDU权重都严格改善。若只有calls下降，call_cost=0且其他项相等，NDU差仍0；原仿射系数已给出，报告按系数条件解释即可。
3. 核心依赖调用者已绑定完整成功G/E/V原件；它没有重新生成candidate各状态flow或全部Bellman值，terminal_rewards仅查形状并按原posterior定义终端值。因此这是一份对真实保存原件的后验接合审计，不是任意caller字典均可自证真实V的独立执行owner。原完整身份/完成门不可省。

`Arithmetic.operations` 可精确解释为经q.op执行的有理二元算术计数；Fraction构造、约分内部成本、比较、取负及hash/JSON操作并非都进入这个计数。外部CPU/wall/内存界仍须独立保留。

在上述明确范围内，未发现PDI、interaction、pooled-CVaR或50字投影的阻断性数学错误。有限资格与最终carrier仍由root另行审核，此记录没有运行授权。
