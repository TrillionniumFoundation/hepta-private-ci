# 当前状态补充（2026-12-25 19:16 America/New_York）

DESIGN.zh.md 和 SIGNAL_CONTRACT.public.json 保留当时的历史设计；其中“secondary 全 η 尚未闭合/η1尚未执行”已被后续工作更新。

固定 secondary、原三预算、原 T/K 条件历史合同下，相对 own-root SUBMIT_0 的全 η 容量已精确收紧为 [0,0]，详见 [四点闭合](../secondary_capacity/four_eta_duals/RESULTS.zh.md) 与 [独立审核](../secondary_capacity/root_four_eta_audit/RESULT.json)。

所以只识别 law、且给定 law 后与当前 episode 结果独立的信号，不能产生该固定原问题相对根动作的正收益。历史设计的一次 probe 信息门、两次 probe 主动费用/调用排除推导仍保留其本来范围。今后若引入当前 episode 的新信息，必须定义不同观测合同并证明合法来源，不能将 oracle 标签当作真实部署观测。

当前没有新增实际校准日志、broker 查询、世界、LP、控制器或生产收益。
