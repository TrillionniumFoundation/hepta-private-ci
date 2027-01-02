# R2 独立复核：余数保留的数值修复与保留边界

日期：2027-01-02。复核者未参与本版 reference、test、THEORY 或 native 程序的编写。本报告只审查冻结的 R2 数值更新与证据，不更改 R1 或 R2 接口，不发行采用权限。

## 1. 审查结论

在文中明示的条件原假设、有效区间下界、冻结比较合同和外部 owner 状态约束下，未发现 R2 的下界证明、整数更新、越界换算或原生输入防护存在正确性缺陷。该版本解决的是从新比较初值出发、每块量化净增量为 1 时 R1 的固定点；它没有消除任意历史后的功效损失，也不能从未越界推导无改进。

R2 的资本缩放与 R1 不同。数学上可用 S_k=d_k c_k 保守迁移既有 R1 状态，但本版未实现活比较迁移；禁止直接将旧整数按新缩放解释，或以迁移为由重置已用比较预算。

## 2. 证明与算术复核

对 d_k=2^(17+k)、n_k=d_k+x-b、C=4DQ、B_k=C d_k，合法域给出 n_k≥0。将 S_k=q d_k+r 分解，0≤r<d_k，则

\[
q n_k+\lfloor r n_k/d_k\rfloor
=\lfloor S_kn_k/d_k\rfloor.
\]

实现的两个乘积与直接大整数计算相等，没有用近似除法取代取整。向下量化输入、向上量化阈值、资本取整与截顶均只减小资本，因此 S_k/(Qd_k) 逐路径不超过相同真实结果序列的精确资本。对齐权重 8、4、2、1 与阈值 4DQ·2^20 恰好对应四资本等权混合≥D。

独立检查的上界为：q n_k<2^59，r n_k<2^41，更新两项之和实际上也小于 2^59；理论表给出的较松界小于 2^60 仍成立。单个对齐资本≤2^58，四项总和≤2^60。原生 crossing 使用的 wrapping 乘法在这些输入防护下不会回绕。非法 D 或 k 先换成安全操作数，再形成移位和上限；其余非法操作数也在乘法前归零，避免先溢出再拒绝。

R2≥d_k·R1 的归纳成立：若 S≥dc 且 n≥0，则 floor(Sn/d)≥cn≥d floor(cn/d)，按相应上限截顶仍保持不等式。故同一合同和同一分数历史的 R1 越界不会被 R2 丢失；历史越界须由同一比较的可信 sticky 状态保留。

## 3. 统计合同不能由数值核代替

错误率结论要求每一原始评价块满足 E[X_i|F_(i-1)]≤δ，F 包含实际用于决策的历史。任意相关任务仅有无条件均值限制不够。δ=−1、+1 均在合法域内；最小投注的零因子不会产生负资本。每轮 D 必须来自全局比较预算分配，不能由调用方为提高功效自行降低；本接口仅检查 D 的数值范围。

恢复区间必须仍是同一真实结果的合法下界，重算原位置的前缀；恢复不产生第二个样本。不同合法恢复版本都被同一精确过程支配，所以恢复本身不额外产生独立比较。若下界只以某个概率有效，其失败概率需要另行计入合同，不能直接当成逐路径成立的 L_i≤X_i。

样本单位是完整任务块及其完整费用，不能把同一任务的步骤当作独立未来任务。候选冻结、原始样本身份、区间真实性、时间顺序、部署分布桥、全成本及 owner 绑定均不由此整数接口验证。漂移下拒绝逐时条件原假设，也不等于证明所有未来任务均有增益。

already_crossed 只能来自原比较已核历史；任意传入 true 均可使合法数值调用返回 1，因此该位不是自认证证明。非法输入的 sentinel=2^62 必须被拒绝。crossing 调用者应检查返回值恰好等于 1，不能使用非零即真的判断。

## 4. 明确保留的功效边界

从初值 S_k=Qd_k 出发，x-b=1 给出 S'_k=min(B_k,S_k+floor(S_k/d_k))，每步未截顶时至少增加 Q。理论文档中的有限上界及二阶二项式期限推导成立。

这只覆盖声明的初值与输入序列。若 0≤S_k<d_k，同样的 x-b=1 仍满足 S'_k=S_k。复核者独立以直接乘积重算 D=20、b=0、256 个 x=−Q，得到

\[
(S_0,S_1,S_2,S_3)=(0,0,0,4582).
\]

之后任意多个 x=1 都不改变状态。零资本仍吸收；也不能以这个反例为由清空负历史、另开未计费比较或重置错误预算。

X=1/(2Q)、δ=0 仍量化为 x=0；更细资本精度不恢复已丢失的输入信息。固定四投注、效用漂移与长期亏损仍影响功效。数值未越界始终不构成“没有改进”的证据。

## 5. 本地证据：作者运行与独立复核分列

作者的 LOCAL_RESULT.json 记录了 960 个边界坐标、2,048 个固定种子随机坐标、33 个越界边界、20 个非法接口检查、1,020 个短二值树前缀、160 个有理数前缀及 8 个区间恢复前缀。该结果还记录 D=2、b=0、每步 x=1 时第 166,631 块首次越界。它是合成数值见证，没有 Agent episode、模型更新或生产采用。

复核者未重跑该完整 suite 或 166,631 步轨迹，而是执行了针对明确风险的独立检查：

- 对冻结的 896 个唯一 native fixture，使用 Fraction 形式的直接资本更新和单位尺度混合重新计算预期值；不调用 workload 生成器作为 oracle。512 个 step fixture 中 500 个合法、12 个非法；384 个 crossing fixture 中 370 个合法、14 个非法。全部与冻结 expected 以及 Python reference ABI 一致。
- 检查 δ=+1、X=−1 的零因子及后续 X=+1 的单位因子；检查 δ=−1、X=−1 保持初值。
- 检查 sticky=true 不能绕过非法资本输入的 sentinel 拒绝。
- 检查作者保存的首次越界前后状态确实相隔一合法步骤，且此前对齐和为 549754745113、之后为 549757366316，阈值为 549755813888。此项独立确认局部转移与阈值关系，不冒称独立复现了首次越界的全部历史。
- 独立恢复上节 256 步负前缀反例并检查下一步 x=1 不变。

读取和核对 u64 结果均通过 Python 的整数 JSON 解析；大于 2^53 的资本与 fixture 不能经 JavaScript Number 改写。

远端参考执行的公开 [REFERENCE_EXECUTION_SUMMARY.json](REFERENCE_EXECUTION_SUMMARY.json) 记录 HeptaRuntime CPU 上的一次成功终态，exit 0、输出完整持久、三份源码未变。复核者确认 [REFERENCE_RESULT.json](REFERENCE_RESULT.json) 与 LOCAL_RESULT.json 逐字相同，均为 3,561 字节；没有据此声称重新独立查询了原远端 job。该重复参考执行不产生新的 Agent 改进证据。

## 6. 原生实际结果复核

复核者读取冻结的 [native/NATIVE_CASE_RESULTS.json](native/NATIVE_CASE_RESULTS.json)、[native/NATIVE_RESULT_SUMMARY.json](native/NATIVE_RESULT_SUMMARY.json) 及 [native/README_ZH.md](native/README_ZH.md)，逐项核对全部输入、原序号、冻结 expected 和两侧实际 native 返回值，再以独立 Fraction oracle 检查结果：

| 算子 | 唯一夹具 | 实际观测 | 与独立值不符 |
|---|---:|---:|---:|
| carry_step | 512 | 1,024 | 0 |
| carry_crossing | 384 | 768 | 0 |
| 合计 | 896 | 1,792 | 0 |

摘要记录两侧均完成计划调用、exit 0、无 trap。baseline/candidate 使用相同 ELF，是同一产物的重复资格验证，不是两个独立实现或速度优势实验。原生夹具确认了微小增量的局部转移，也确认了 4582 停滞反例的下一步；没有原生执行整条 166,631 步路径。

两核的 encoding_check 均为同实现重生成校验。仅 crossing 取得其最终共享 ELF 的独立 Safe Core→x86/ELF lowering_refinement；其全部输入结论以指定标量无环 profile、有效 SysV caller/stack/loader、可信模型及 Z3 为前提。step 的 checked 乘法与移位不在该独立 profile 内，有限实际 fixture 通过不能升级为完整机器精化证明。

本复核使用的是公开数字投影，不是完整原始运行回执。原生作者记录其从保留工件前缀提取了完整 native_runs；后续逐例 VM ledger 未下载。最初 crossing 的 512 例输入超出服务字节合同，在编译执行前被拒绝；随后保留定向例、只缩减随机补齐为 384 例。这一失败和调整已在公开摘要披露，未计入实际调用数量。

## 7. 冻结身份与合并边界

| 复核文件 | SHA-256 |
|---|---|
| reference.py | fb320fcc3672ca699df67927e7105f63fc58ed70b8981c4daabbafb09498570e |
| test_carry.py | 36402a88995017d12134afc345c5f3278fba012298847787acd1244c985ffa2f |
| THEORY_ZH.md | bdf95b5cfa9093726b50f11e9ad81aae0990542c3551c9db9c8d37ef06ece09f |
| LOCAL_RESULT.json / REFERENCE_RESULT.json | a1750228206146f388871c0e74cca5fe4571bb199ca64c84df8708879b98de86 |
| native/rsi_carry_step.hepta | 7981fea0fb4781daba961a709e9697c793143901979e73dda27937973fc15c73 |
| native/rsi_carry_crossing.hepta | 8f077b3b98647b4314a5fa941e35289adf53d6b6d21bb95b029c8ef5be28d7cc |
| native/make_workloads.py | 4dac417716d97e10d7cef62b8ab0e7cbcbbb20281f098a0849e9a2daf3e47a82 |
| native/workloads/carry_step.workload.json | c8db1d1e409a438cc4cf8e58dadd06b9ca22929932d2589293a2ad08a20bdeac |
| native/workloads/carry_crossing.workload.json | 8ec8f50e062d855122c52d8e9c08d3542ed93108791645d30e578d3d1ea08f4f |
| native/NATIVE_CASE_RESULTS.json | 28dcf3495a216d4a4d5594fb17363ee37257e6ce7b275b660fa12eb360e2896c |
| native/NATIVE_RESULT_SUMMARY.json | 1c5052ebaf5d76c326a6be5372ed92db8a18b1aa611c7a34899fa57da4d81537 |

可按冻结范围保留为数值方法修复及原生资格证据。生产接线仍需同一 owner 对四次更新和一次 crossing 进行原子状态管理，绑定比较身份、阈值、D、槽顺序与 sticky 历史；本版没有完成该集成。真实 Agent 的未来任务收益、完整成本优势和递归改进能力仍须独立实验，不能由此算术修复推定。

