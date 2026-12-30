# 最小勘误：N14 的非负 beta 前件

原 THEORY_ZH.md blob 2ce8ccda32a1d2d23f44d2beeedc83499b541a16（35908 B / SHA256 7ef52f3ff96b1900a737abe2603553a1c51a8bc5bb07ad3b89c6451e29106a8c）与12成员包 5c6487e5a562c02f02ce4f85c79309e20c16af1b 保持不改。

Root 全文审阅后指出：§6 在 N14 前仅写 beta<=beta_max，虽然 R362 风险前提本来要求 beta>=0，局部范数界应直接明列该非负条件。采纳版将该处唯一一句改为：

    固定偏好、delta>=delta_min>0、0<=beta<=beta_max：

其余 N1–N31、scope、反例及接口不变；标题仅增加 v1.1 采纳标记。R1/R2 对 beta 的非负系数上界因此具有完全显式的前件。若 beta<0，不得沿用该条件定理；本件没有扩张到负风险厌恶参数，也不增加科学实验。

附属 THEORY_ADOPTED_NONNEGATIVE_ZH.md 是完整采用版。R363 原候选/菜单和实际请求不变；没有新增模型、训练、采样、求根、provider 或普通 ref 写入。勘误是前件表述明确化，不能把尚未实例化的 neural/HCSN 条件自动变成实际资格。
