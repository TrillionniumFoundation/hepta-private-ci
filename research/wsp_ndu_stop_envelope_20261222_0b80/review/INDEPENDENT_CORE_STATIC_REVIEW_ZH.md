# NDU / STOP 仿射包络核心独立静审

本审阅完整读取 `envelope.py` 与 `qualification.py`，并读取原任务的初始状态、终端分支及终端效用源。没有导入或运行被审模块，没有读取新模型、PMF 或实际逐状态数据。输入的完整长度/SHA 见 `SOURCE_PINS.json`。

## 数学结论

未发现核心数学阻断。对 kappa >= 0，真实效用位于 `L_i=mean_low-kappa*risk_high` 与 `H_i=mean_high-kappa*risk_low` 之间。若 i 是真实最优，必有每个 `H_i >= L_j`；每个 `L_i >= H_j` 则足以保证 i 是最优。代码区分 possible 外包络与 guaranteed 内包络，不把区间边界当成真实效用。若不同统计界有共同依赖，外包络不必代表某个可同时实现的真实参数配置，这仍不损害其必要性解释。

`region` 对每个 `a-kappa*d >= 0` 与 kappa 非负半轴求闭区间交。d=0、负上界、空交、零宽交、负斜率产生下界及无穷上端的处理一致；保留精确 tie。精确参数时，内外区域均回到真实最优集合，不能只报单一 argmax 标签。

`c_stop_witness` 的充分性正确。若候选最高均值非正、最低风险非负，则 STOP 全域弱支配。否则，在最高均值/最低风险均正的分支，令 t=mean_high/risk_low；[0,t] 上“比较者最低效用−候选最高效用”是仿射函数，检查 0 和 t 两端非负足够；kappa>t 时候选上界严格负，STOP 支配。两端严格正时，所报全有限非负 kappa 严格支配也成立。未覆盖的符号组合正确返回未证明。

`positive_pair_crossing` 与 `stop_crossing` 的定向比值界在其显式正间隔条件下正确。它们给出包络而不是新的最优参数或风险偏好。

## 合成参照覆盖

625 组精确家族为两条线四个整数参数的 5^4 完整笛卡尔积，加 STOP。参照直接计算效用，使用全部非负交点、相邻开区间中点及末端尾区间代表点，覆盖分段仿射排序的所有区间与 ties。四个不确定盒的 16 角点共 64 个家族，再包含被审内外区域端点，足以检查每个固定角点的必要/充分包含关系。它不是任意不确定集合的穷举；一般结论仍依赖前述代数证明。

10 个非法输入覆盖规范有理数、位数、反向区间、重复/空家族与负 kappa。核心直接 Line 构造器并非任意 Python 对象的通用解析器；实际 reader 仍需绑定输入来源、类型和数值范围。runner、真实固定24包络读取合同及资源隔离尚不属于本次两源静审，不能以本意见代替其后审阅。

## 根 STOP 的实际来源

原文件 `ownc_head196_diagnostic_source/frozen_review/pinned/joint_task.py` 为 12,845 B，SHA256 `51139ba57004f2a5d69381af2f781b3717404318f122d8b6bec8416004efffa5`：

- `initial` 第 51–55 行将根 tick、elapsed、charges 初始化为 0，submitted=None、terminal=False。
- `legal` 第 58–64 行在非终止状态始终允许动作0。
- `successor` 第 79–102 行：动作0在第 92–94 行直接设置 terminal=True、submitted=None 并返回，发生在 read/repair/latency 费用累加之前。
- `evaluate_terminal` 第 249–253 行：submitted=None 的 reward=0，utility=reward−charges。因此从该根直接 STOP 的支付确定为0，损失也确定为0；与终点 label 无关。

已完成共同阈值核心 `loss_core.py`（7,397 B，SHA256 `f8e58c093de995e7c9afb40a900784f9b731b9d59b037d061957b5e65c52af6b`）给出对应规范定义：第 27–30 行 STOP 未来损失为 `{0:1}`，第 60–62 行根前缀精确费用区间为 `[0,0]`。两者与原任务语义一致。

这只证明原任务支付口径下的根 STOP 均值和 CVaR 为0。中途 STOP 已发生费用不能归零；额外推理、部署、等待和资源价格也不能被无依据地设为0。现有生产 NDU 价格注册仍需单独给定。
