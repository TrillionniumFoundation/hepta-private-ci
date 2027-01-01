# Canonical 输出到 NDU 策略接受：完整证明与来源包

本包新增静态证明和接口规格，读取 Root 已完成的两份人工模型资格；本 peer 没有重跑候选、参考器、runner、H、provider 或模型，没有改普通 Git ref。

## 阅读顺序

1. proof/CANONICAL_TO_NDU_ROBUST_ACCEPTANCE_ZH.md：A0–A9完整证明。它区分原 affine NDU、R381 variance-F/H、canonical reference 和旧机器输出。
2. source_map/SCORE_SETUP_UNIT_JOIN_ZH.md：A2评分、A5.3 setup/H的七个逐字块；五份完整原消费源码位于 source_originals/R381。
3. reviews/AFFINE_SOURCE_AND_ACTUAL_V2_REVIEW_ZH.md：完整源码、旧actual_v2保存原件和后继源码阶段的独审范围。
4. reviews/TIGHT_ACTUAL_V1_APPENDIX_ZH.md：Root随后唯一新方法实际的独立附录，原actual_v2和原独审不改。
5. contracts/BRIDGE_INTERFACE.SOURCE_ONLY.json：最小可拒绝接受接口规格；不是已经实现或已向真实生成准入的validator。

## 单位和执行前件

原image terminal=-.25-MSE，speech terminal=-.25-.5*MSE；联合terminal为两者平均。目标、有效长度与机器评分误差仍需绑定。Q2输入不可自动当作评分target。

原setup_cost返回Fraction，消费端float转换后作零rate单原子ndu_backup，因此声明实数提升下为H逆(root-fee)。精确tariff、转换后word、80步机器值分开。planning_gate_calls与backup_calls可能随策略变化，同一CostContract不自动给相同setup。

canonical的误差界只覆盖指定reference算子、参数盒及已覆盖history。它不会自动证明联合kernel、可观察信息、其他动作、真实新参数机器计算或selector成本的桥。任何必要桥缺失必须保留WAIT_BRIDGE；本包没有填补旧25/26收集缺口、旧residual_scale字缺失或全48饱和负结果。

## 来源与实际

主证明修订只按Root要求替换两处措辞，数学未改；原17698B主稿及精确两行delta保留。source-map保留完整blob身份、原始ref接合及实际阅读范围。旧semantic/finite_ndu路径在当前头的404边界明确，不能冒称当前HEAD源码。

source_originals/NDU/main.tex完整原件仅作为可回读来源保留；本次只审状态、目标、有限算子及占用margin定理/证明，不声称重新审全部论文。原占用恒等式与B1–B5是既有结果，本轮增量是有限条件区间实施、目标桥和明确拒绝边界。

两套actual原字、源码、请求/环境/双流/执行回执全部保留。SAVED_IDENTITY_JOIN.json只做已保存原字和回执pin比较，不执行数学菜单。更紧下界仍是相同七个人工模型上的第二方法，非新数据、真实生成收益或NN全局最优。

所有成员UTF-8原字用files[].text保留。FILES.json列其余全部成员的byte数与SHA256，封包全文另有Git blob身份；逐件校验不得只相信manifest。
