# Belief49 安全投影：独立完整源码审阅

本审阅只读取固定源码和协议，未导入目标模块、运行合成资格、投影、模型、DP、实际世界或新数据。完整阅读了 `belief_inputs.py`、`qualify_belief.py`、`belief_pipeline.py`、`run_real_once.py`、`run_synthetic_once.py`，并核对 `body_words.py`、`interval_math.py`、`interval_oracle.py`、`actual_check.py`、`synthetic_checks.py` 与两份 draft。输入身份在同目录清单中保存。

未发现这组源码的新执行前数学或控制流阻断。真实执行仍须补齐协议中有意留空的完整已资格 baseline、旧 Belief49 原件与合成 RESULT；本意见不把这些 pending 项视为已通过。

## 完整基线复用

`SavedBaseline` 先核固定 OUTPUT_MANIFEST 整体身份，拒绝重复文件名，再逐一核 required_files。其 BASELINE_ACTUAL_CHECK 必须 complete、baseline、passed，并有 76,984 次 started/completed；原 Q、动作、受保护 Q、负优势、动作变化五类计数均为 0。原事件 RESULT 还必须 complete 且 baseline_passed，随后读取原 AST 身份与 profile。

每个 OUT4 通过该固定 manifest 的整文件 SHA、展开字节数与 finite 检查；177 世界的每个状态前三个 out 字与原 Q1/Q2/Q3 按字节对应。完整 cached AST 身份在 pipeline 首部与原 baseline 相等，实际数值 profile 也逐项相等。因此该路径能复用父 baseline，不能用 UNKNOWN、仅存在部分文件或未完成事件的 baseline 替代。最终 baseline expected/manifest 的填充值仍需按实际原输出复核。

## 表示、生成约束与可读范围

生成阶段遍历原 177 世界、76,984 状态，读取已有 H48 与 own canonical 优势；不重建隐藏表示。`interval()` 明确要求 STOP 合法、原 first-index 动作匹配、父优势精确为 0，固定 continuation 最大值因 STOP=0 而非负。不能仅从设计推断实际 masks 全满足；目前代码会实际拒绝不满足者，另行只读保存 masks 统计仍有价值。

每状态最多两行，记录 state、符号、精确 dyadic bound 和 parent-center adjustment。所有 177 个生成 geometry 路径在 hook 安装前显式加入可读白名单；读取自身生成文件时还核私有输出下的路径、整 SHA、完整 case/state 轴。没有靠放开整个输出目录的读权限来完成后续校验。

oracle 的二进制浮点 bound 是提议用近似；精确阶段重新读取保存的 Fraction bound。阈值 `log1p` 的舍入、parent clamp 与真实 sigmoid 并未被冒称为严格动作安全证明；完整实际 head 门继续承担最终动作资格。

## 参数字与精确全行资格

实际可写轴是 W2 第四行的 48 字及 bias 第四字（索引 144..191、195）；其他 147 字逐字保护。delta 以实际发出的 196 字重建，不能以浮点优化器的 proposal 差代替真实参数差。四个 alpha 轴固定并按完整 body 去重，alpha=0 明确保留全部父字节。

投影 lower bound 使用原非负 dual 的精确字值与原选中行，对所有生成行和实际 radius 再核；zero-bound 行与所有状态轴保留。候选 exact 检查与 body 均先保存，再按固定 objective/axis 次序做实际 head。该 exact gap 只针对冻结线性投影问题的欧氏目标，不意味着全局任务最优、概率校准改善或 NDU 最优。

## 实际动作与收益

`actual_check` 与原 147 版的有意差异是保护 Q0/Q1/Q2/Q3，而非 Q0/Q4/Q5；其余完整 Q6、OUT4、first-legal 和 own canonical 动作优势核验路径保持。每个非父候选完整检查全部 76,984 状态；最多三个非父轴，共 230,952 次新 head，真实 runner 在收尾再次核 started=completed 及上限。

若完整动作轴不变，复用父值并明确零 gain、零新增 occupancy。否则用既有 own 图检查访问质量下的优势和与直接规范支付/费用值相同。该门证明的是固定 own law 上的非回归，未覆盖 independent law、尾风险、校准或实际外部计算价格。父回退只能记作 unchanged，不属于提升。

## 封套与合成范围

真实 runner 固定 profile、全来源、19/23 文件资格轴、单核／线程与资源限额；Python3.14 的 `_ast_unparse` 在 hook 前预加载。合成 runner 在指定 primary Python 环境执行有限 Decimal/字节/oracle 夹具；当前合成源不构造 CachedProgram，也没有真实模型输入。它不能替代实际原 head 门或真实 baseline custody。

保持 180/181 CPU、220 秒 alarm、240 秒外层 timeout、768 MiB AS、64 MiB 总输出及 1 MiB 收尾预留。`SOURCE_PIN_CHECK.json` 记录 draft 全 23 源与磁盘原字相等；本静审不曾运行这些算法。
