# 冻结 Emit 动力学的真实分段续跑

这是执行层补充，复用 c718d1c 的全部原物理、VJP、目标、搜索和比较合同。首次 r2 资格已通过，但预先声明的单段估算为2133.797660725322秒，超过570秒。原失败2711c8b及r2全部原件保留。本补充没有缩短32次迭代或12个步长。

## 连续性边界

每段最多完成4个原迭代，共最多8段。只在一次完整搜索后交接，不在已生成梯度或部分候选中间重新开始。原 training.run 本来在每个迭代开始重新执行 assess(gradient=True)，这个完整前向与反向仍按原顺序执行并计费。续段本身不额外调用encoder/initial/QVI/actor/head，也不重新生成fit输入。

checkpoint包含九个完整参数块、78向量、原fit字节、历史与全局assessment编号、当前metrics、候选原件归属及来源/环境绑定。原算法没有Adam或动量。搜索状态明确为next_trial=0、pending_model_call=false；失败或超时的未完成搜索不能被此接口重新执行。

原Emit缓存只保存后续不变性比较需要的400状态字、encoded5、outputs42及目标law标识。FlatStateWords仅提供flat比较，永不作为QVI推进初态。每个新的原协议assessment仍从当次参数执行真实初态与完整受控树。保存/恢复不使用pickle。

## 身份、账本与后续数据

每个成功段绑定完整前一段manifest。全局assessment序号连续；下一段保留此前history和operation前缀，不能删除已完成调用后重新计数。每次候选仍调用原proposal/search、原完整Evaluator、原physical CE过滤，并保留全部拒绝候选。早停只允许原search_exhausted或zero_representable_projected_step，不把它们解释成驻点。

汇总器核验所有成功段完整文件后，复制原checkpoint字节并封存原候选集合。selection和evaluation调用原candidates_on_split，输入在前一阶段封存之后才生成。选择规则、Emit3费用、外部1e-10门槛、NDU排序及固定index tie均不改变。

## 新资格的范围

固定二次函数fixture让原32迭代循环与8×4续跑逐项比较，验证五个checkpoint的九参数字、全部决策、历史和调用顺序。fixture只检验执行接线，不是Hepta训练效果。原循环仅临时注入fixture evaluator与已保存输入，finally恢复原对象；不改原源码文件或科学常量。

另用原资格两个已保存输入做一次真实Emit3及两次同参数完整QVI assessment；恢复有物理调用spy，恢复本身必须为零调用，之后对全部原保留数组和路径律逐字比较。没有新增梯度差分或重跑原19-forward套件。16个checkpoint非法例必须在物理调用前拒绝。

完整源发布后才执行新资格。只有通过且实际环境一致，才按原fit16协议执行真正训练。跨主机或版本不能沿用此资格。

## 资源与失败

每段采用原r2 journal的固定f_max/g_max，调度式1.5×8×(49f_max+4g_max)+90；49包括4×12候选与首段anchor一次。后段使用同一保守式。它不是最坏运行时间证明。实际executor施加外层120/600秒，child分别110/570秒；ZIP的32MiB限制是事后检查。

所有首次失败、stdout/stderr、完整源/输入、参数/路径/决策和实际成本原件均保留。超时不自动重跑模型计算。没有新定时任务或云认证查询，也不把本地执行称为Colab。尚不声称生成质量提升、全局最优或所有研究问题闭合。

## 冻结前停止边界修正

原5b98草稿未执行。独审发现search_exhausted时current仍为梯度点，不能要求它等于最后一个已付候选调用。修订只在新续跑层为已完成operation补入同次参数digest，current须对应一个真实完成记录并与保存参数一致；其后的拒绝调用全部留账。新增固定12候选全拒绝后恢复与先拒绝再零步的纯fixture资格，终止状态不得重新推进。原23源码与真实训练协议不变。
