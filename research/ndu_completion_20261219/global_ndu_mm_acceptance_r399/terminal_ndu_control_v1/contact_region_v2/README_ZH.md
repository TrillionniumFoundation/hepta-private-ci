# 同一有限树上的接触域与区域搜索内核

状态：SOURCE_ONLY，尚未运行新方法。两模块已完成独立全文数学与源码审阅；原固定七例实际不重跑。
新入口 `solve_contact_regions(problem, contact_lambda_upper=..., tolerance=..., max_cell_calls=..., journal={})` 保留原完整 Problem 准入，再在同一棵树上求均值最小、均值最大、二阶矩最大三个问题。

两个模块复用已实际验证的 `../fixed_seven_v1/finite_terminal_control.py`（Git blob e794f2888901e088dd6d03d7b705d2129dd5a4b9）。导入时把该共享模块放在模块搜索路径，后继冻结运行会材料化并核验同一原字依赖；没有复制另一套终值核。
原Problem的支持与lambda上界不变。较小的contact_lambda_upper另以同Π矩界验证；均值区间不是payoff支持。

## 关键行为

- 每个区域调用原Bellman、形成其实际可行策略law，并保留原J区间。
- 单区域上界只覆盖接触点落在该区域的策略；它可能小于该中心返回策略的全局J。只有完整覆盖的最大区域界上界全问题。
- 两个孩子都完整返回才退下父区域。第二孩子未开始或失败时仍有父覆盖、之前的有效界和具体incumbent策略。
- 继承父界保证全局上界非增，incumbent下界非减。所有部分记录共用一个原Arithmetic计数器，不为每次内层求解重置帽。
- 正容差在精确无限资源条件下有限停止；tolerance=0没有一般有限停止保证。实际字长、操作、cell调用及运行资源帽继续生效。

原两阶段例子的“三次矩Bellman+一个中心求解达到1/4096”仍是待新实际核对的规格。新对照将另外封定，不能把当前SOURCE_ONLY或原七例通过写成新方法已经运行。
