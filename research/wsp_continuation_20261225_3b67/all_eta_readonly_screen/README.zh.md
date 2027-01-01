# 已保存全 eta 证书的只读筛选

本目录没有运行新的 LP、DP、PMF 或 policy。`screen_saved_eta.py` 逐项绑定旧 276 eta 结果的 Bellman fallback / repaired dual 来源，再以精确 primary SUBMIT_0 基线作必要条件筛选。

结果是：84 项因 eta 超过原风险 cap 排除，另 191 项由严格 primary 上界排除正增益，仅 primary eta=1 保留。191 项中 184 项使用原 Bellman fallback，7 项使用原 repaired dual；没有把 numerical infeasible 当证明。secondary 只按原支持与风险 cap 剩 192 项，尚未运行新的 dual 变换或 LP。

`PUBLIC_MAPPING.json` 是明确派生的完整 276 行公开映射。每行的精确差值表示为“原 Q64 upper rational 减去一次完整保存的 exact baseline”；同时保留差值的规范 SHA、Q64 包围和原记录 pointer。这个表达式与私有原 `RESULT.json` 中展开的完整 Fraction 相同，避免重复写 276 次大整数。原 RESULT 为 2176306 字节，SHA256 `8ffcce3c4aa4568c394e237c01e41e49e437dc3f31ab1200c0ce1c4dce9b9ad6`，保持原字节。

`DERIVATION_AND_NEXT_DESIGN.zh.md` 给出有限支持覆盖证明、来源链，以及后续 retained-dual、参数区间、分位数 cuts 的方案。它也指出固定 eta 不同后不能直接照搬当前根 lambda 修复的原因。这些后续计算尚未执行。

复现只读映射需要脚本中五个完全相同的输入：旧 ETA_RESULTS、本次 q1 RESULT / Fraction 字典、原 support archive、旧受约束源码。脚本只读取并校验旧源码字节，不导入执行它；也不导入 SciPy 或模型。必须另给不存在的输出文件，原科学结果不修改。
