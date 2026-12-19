# 动态 entropic 时间一致性：独立数学与检查源码审阅

结论：**PASS_STATIC_WITH_EXPLICIT_DOMAIN**。下列固定有限期合同、解析反例及七组检查源码未见剩余静态阻断。
本审阅没有执行候选 Python、AST、导入、模型、训练、轨迹或旧求值器；没有 H、Git ref 或生产权限变更。
全文阅读旧四件后，对作者最终三件逐行差分；并独立从完整 UTF-8 字节重算 SHA256 与 Git blob 身份。

## 1. 最终绑定与实际范围

| 对象 | 最终 Git blob | 行数 / 字节 | SHA256 |
|---|---|---:|---|
| 理论 | 9a43af759b52220bc1639f5752df8227f47b84f7 | 259 / 16869 | 5aa7b9a0d622273713b02eda446933a0837b217613ad3b7bd527272857229cc6 |
| check_dynamic_entropic_identities.py | f893e7bfae41d5840f72b3dd6430fd02db515e91 | 173 / 7646 | a654233835bf2b4e9487a33992598a630a9cec09029f04cfad68bba1938ec642 |
| 运行计划 | b67223e53bacbe67966d780fa63d91ef0e0bbcb4 | 44 / 2760 | 4a5b907d4d4981c5ecd84308e13abaa0e79c1c7e6defbe671fce11b5aba88c05 |
| 来源范围 | 13e63e9686535124cfaf70b86fafd86bee7270a5 | 44 / 3081 | 6318ce927217c776e6e405d40e479575a1afbb0d8a84555a59ccf9e6e339b68f |

旧理论 4080b256、检查源 3eda6e62、计划 346fc826 已全文读过；本次不是对其它仓内论文或全仓的重新审计。
最终差分仅两条理论假设澄清、两个固定算术组的显式构造及计划 pins/命令 SHA；来源账本字节未变。
原 count/N Rust c674248f、严格区间 e51a06cf 的契约理解沿已完成独审；本次不重新运行它们。

## 2. 固定根单位的递归成立

取有限 H、同一联合路径 law、同一信息时序与可行策略类；D_k 严格正、有限且 F_k 可测，D_0=1。
r_k 在 F_(k+1) 可观察，终端 G 完成且可测；未观察的 G 必须保留条件完成边界。
根目标 R=Σ D_k r_k+D_H G，固定 η>0，并要求有关根单位剩余收益共同有界或逐式核准指数可积性。
令 U_k=CE_η(R_(k:H)|F_k)，则
~~~
exp(−η U_k) = E[exp(−η D_k r_k) exp(−η U_(k+1)) | F_k].
~~~
证明使用 D_k r_k 的 F_(k+1) 可测性和条件期望 tower；没有假设 reward 与后继独立。
因此相关 reward、完成信息和下一状态必须属于同一 atom；独立拼边缘会改变目标 law。
任意 k<m 合并宏步也是同一 law 的 tower；更换求解网格、decoder 或路径生成过程不由此得到等价。

当 A_k=Σ_(j<k)D_j r_j 已知时，条件全收益 CE=A_k+U_k，过去已知收益不改变同 history 的未来排序。
原假设自动保证 A_k 为 F_k 可测。作者最终已明确：隐藏过去奖励是放宽该观察假设的另一情形。
该扩展下不能直接提出 A_k；普通预测 posterior 未必足够，需要保留例如 E[e^(−η A_k)1_{S_k}|F_k] 的风险加权信息。
这里没有证明某个真实 encoder 已经输出充分信息态，也没有把未观察终值交给 actor。

## 3. 当期单位与 η 的正确变换

V_k=U_k/D_k、η_k=η D_k、δ_k=D_(k+1)/D_k 给出
~~~
V_k = CE_(η_k)(r_k + δ_k V_(k+1) | F_k),  η_(k+1)=η_k δ_k.
~~~
δ_k 可以在联合转移中随机实现；其与未来收益的相关性不能删去，D_k/时钟仍需入信息态。
D=0 不属于该除法公式的域，应直接在根单位使用吸收完成边界。
可变持有期费用还需要正确的区间内折现积分，不能自动用决策时点 D_k 乘未经定义的总费用。

已独立核两动作翻转：η_root=2 log 2、δ_0=1/2，未来 risky={0,1} 等概率、safe=3/8。
正确 η_local=log 2 时 risky 更优，等价于 65536>52488；错误保持 2 log 2 时 safe 更优，等价于 4096<5000。
这是单位与原目标不匹配的精确反例，不是某个模型已取得的收益。

其它 η-rule 的嵌套 CE 可以定义自己的单调时间一致递归目标；不必等于固定根 η 的全路径 CE。
作者已补齐每层 η 严格正、有限、F_k 可测并在评价前冻结；未来数据挑选 η 不属于该结论。
同一目标下才可比较策略。d CE_η(R)/dη=−KL(Q_η||P)/η² 成立，降低 η 造成的分数上升不是策略改善。

## 4. 其它身份与停止边界

仿射单位 R'=(R−b)/a、a>0 要同时采用 η'=aη，才有 CE_(aη)(R')=(CE_η(R)−b)/a。
局部 potential shaping 必须连终端一起变换：r'_k=r_k+δ_k Φ_(k+1)−Φ_k、G'=G−Φ_H。
路径根收益恰变为 R−Φ_0；混合 prompt 时应还原各自初值项，不能把不同 Φ_0 的评分直接比较。
上述现金平移性质不自动适用于一般 y-dependent NDU driver。

随机 prompt 的全局 CE 等于条件 CE 的再 CE；通常不等于各 prompt 条件 CE 的算术平均。
0/1 等概率确定 prompt 的 pooled 值 log_2(4/3)<1/2；严格比较可化为 16<18。
输出权重在看到结果后才选，会改变可用信息与目标；单次随机选择与同噪声同时物理组合也不同。

STOP 必须绑定真实完成 law、已耗费用、剩余费用与持续时间；费用不能因 reserve 重复扣除。
任务 reset 不自动退还已花预算或恢复时钟。τ 后补齐固定 H 应冻结 D=D_τ 并只结算一次 G_τ。
固定例 τ=1、H=3、γ=1/2、r_0=−1/8、G_τ=1 给正确 3/8；继续将终值贴现到 H 得 0。
这些是契约边界；本稿没有实现 decoder 完成、随机持有期或 reset。

## 5. 同 bank、信息与控制域

同一有限轨迹 bank 按完整 prefix 取真实条件频率，乘积由计数约分复原原经验路径 law；这个代数等式不要求 IID。
它不等于总体有效性；IID/自适应数据/critic 选择仍需另行统计条件。
原 bank (1,−1)、(−1,1) 的 R 恒为 0、partition 为 1；中间丢弃 history 并独立拼接给 partition 25/16。
该差异是 law 改变，不是条件期望 tower 失效。只保存某个压缩状态必须另证相应充分性。

固定策略的恒等式不自动给全局最优。逐节点优化还需同一目标、合法信息/动作域、可测选择及策略类允许拼接。
共享 NN 通常不能拼接所有逐状态最优动作；实际部署 greedy 误差 τ 必须保留。
固定根 CE 对续值的 sup-norm Lipschitz 常数为 1，故评价误差可按 E_k≤E_(k+1)+ε_k+b_k 传播。
局部单位有 δ_k≤δbar_k 时续值系数可取 δbar_k；任意 η/费用/law/STOP 身份变更不能藏入数值残差。
原一般 NDU ledger 的真参照比较与 Lipschitz 条件仍需成立；本稿没有将 entropic 性质推广给一般 driver。

## 6. 七组源码与失败保留

| 固定组 | 独立静核的构造与预期 |
|---|---|
| discount_reversal | 两个严格正整数幂比较，等价于上述 CE 排序翻转 |
| compatible_bank | 原两条路径与原条件 tower 为 1，独立重拼为 25/16 |
| prompt_aggregation | partition=3/4、平方=9/16>1/2 |
| potential_shaping | D=(1,1/2,1/3,1/4)，原 43/80、变换后 27/80，相差 Φ_0=1/5 |
| completion_time | 显式 D=(1,1/2,1/2,1/2)、r=(−1/8,0,0) 求和得 3/8，错误延后贴现得 0 |
| physical_vs_lottery | 单独列同噪声资产 (1,−1)/(−1,1)，平均后恒 0，partition=1；随机择一为 5/4 |
| affine_units | R=0/2 的 partition=5/8，经 a=2,b=1、η'=2log2 变为 5/4 |

最终 completion 和 physical 两项已经使用明确数据构造；不是把结论写成两个相等字面量。
physical 组的 power2 使用 numerator；在已冻结的 0/±1 整数 payoff 域内正确，不将其宣称为一般有理 exp 求值器。
源码只用标准库与整数/Fraction；固定七组，不调用 exp/log、模型、旧 solver、随机数或网络。
每个组函数完整返回后才加入已完成数组；正常捕获异常保留完成前缀，不补造失败组的输出。
源前后 SHA、七组计数、报告上限 32768 字节与 create-only 输出均已静核。
参数/初始身份/建目录失败、发布失败或 OS 强杀可能没有子报告；父执行方仍需保存 stdout/stderr/exit。
建议 1CPU、CPU5/6秒、whole10秒、AS128MiB、单文件256KiB 属计划，checker 本身不实施 OS 限额。
candidate_accepted=false、production_authority=false 不因这七个算术门改成 true。

## 7. 文献读取与未闭合范围

独立实际读取 [Detlefsen–Scandolo 工作稿](https://d-nb.info/1206827556/34) 的相关引言及 Proposition6.4 附近；
其 fixed-parameter conditional entropic 递归支持本稿背景，但本审阅对增量/单位公式另行推导，未声称重读全文。
独立读取 [Ruszczynski 2009 作者稿](https://optimization-online.org/wp-content/uploads/2009/12/2497.pdf) 的 §3 A1–A4 与 §6 开头。
A4 正齐次不属于固定 η entropic；没有把其 coherent discounted 定理冒作本稿的公式依据。
作者来源账本中的其它全文范围属于作者，本审阅不据此冒领独立全文阅读。

静态通过不等于七组已执行，也不等于 Rust 已接入动态目标、真实 encoder 充分性、总体收益或生产提升已完成。
当前单步 API 缺 D/clock/reset/STOP；owner adapter 的观测 unit 经验 CE 仍是独立限定目标，不能变为全局净收益事实。
旧 85/90、TT、Natural36、严格区间及生产 None / DENY_ALL 原有结论不变；本页不重新验收它们。
