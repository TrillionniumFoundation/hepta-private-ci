# 现有 selector 费用接口窄审

状态：SOURCE_ONLY。已全文读原 composite_costs.py（4332 B / a5e6bd85b13e32e1f488d2f59ddcf2e8c91d02516e87cd1f471dcb0626cefa24）；本件未读取或接受尚未冻结的新 actor/live 候选。

CostContract.extra_setup_fee 在 setup_cost 中无条件加一次；include_planner_charge=False 不去掉该项。它可承载事先冻结、按初始 episode/decision 一次预付的 selector/replanning tariff。必须绑定何时收费及同一账本：STOP 保留已支付费用，后续状态 lookup 不重复扣同笔。

若 replanning 次数/费用随控制或事件改变，一笔固定 setup 只能是明确声明的统一 tariff/budget，不能当作测得真实成本；实际逐事件费用须进入正确分支并与 valuation/live 一致。固定 mask 只免除原六输出 gate 的1944 MAC，不免新 selector。若一次 selector 实际计算后返回 FixedMask，不能按动作类型抹去已经发生的选择工作。

费用目标或费用放置改变后，旧 value、严格带和目标身份不能直接继承。须使用新共同费用合同重新备份。若费用放在H逆之外，必须明确该量是post-setup值，不能混用进入H的同事件费用单位。预付外部tariff的记录仍须保 actual selector/replanning 次数与 work，并保留原 external_cost_scope 和 complete_physical_cost_established=False 边界。

这与 registry 仅接 STOP/FixedMask/原 JointGate allocation、physical u 显式拒绝的最小后继兼容；真正物理u与均匀误差仍未闭合。0新模型/H/风险/测试/provider执行。
