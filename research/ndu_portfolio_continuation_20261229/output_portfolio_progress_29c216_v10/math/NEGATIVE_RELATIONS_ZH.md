# 十六个完整负例与独立拒绝门

每个变异从完整保存原件沿唯一登记路径copy-on-write，完整canonical JSON落盘；cache复用仍读全原字并核pin。reader用不同的自底向上构造重建完整变异，要求raw精确相等且非no-op，再调用登记验算器。准确匹配code/path，不把任意异常算通过。

N01：optimal gamma改4/5，P00_opt.gamma拒绝。
N02：own root A首child区间双端+1/4096，P00_own/x0/root::A拒绝。原风险见证不变，不重算另一目标。
N03：optimal root删最后动作，ALL_ACTIONS/x0/root拒绝。
N04：own choices root改未注册标签，其他表原字，P00_own.full_policy拒绝。
N05：root A theta2 law总导数改零，x0/root.complete_actions拒绝。
N06：root reset后b改8，x0/root/reset.b拒绝。
N07：root reset后elapsed改1/4，x0/root/reset.clock拒绝。
N08：root A时间费改零，x0/root.complete_ledger拒绝。
N09：root分解quality+1/4096，x0/root.full_nominal_decomposition拒绝。
N10：root risk区间双端+1/4096，同完整分解门拒绝。
N11：首候选eligible反转；N12：baseline optimal区间双端+1/4096；N13：删最后候选；N14：selected_id改未登记。四者均在joint.complete_candidates拒绝。
N15：pending candidate完整policy SHA改非SHA字串，joint.pending_state拒绝。HOLD时candidate仍是原完整state，路径存在。
N16：continuous_parameter_global_optimum_claimed反转true，joint.complete_summary拒绝。

除N03的ALL_ACTIONS，其他code均EXACT_SAVED_JOIN。原输入保证N05有非零law切线、N06原b=7、N07elapsed=0、N08时间费=1/4000；区间/有理移位、布尔反转、非法字串、删非空末件均显式非no-op。若实际触发其他code/path，整个negative reader失败并留原件，不能事后补“预期”。这不是泛域fuzz，未声称已实际拒绝。
