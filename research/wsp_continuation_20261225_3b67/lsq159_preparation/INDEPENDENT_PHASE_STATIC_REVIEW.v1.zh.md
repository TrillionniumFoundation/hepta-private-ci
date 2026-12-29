# 新 LS159 分阶段入口：独立只读审查

范围：SOURCE_MANIFEST f0bad0afa471d20d7fbf26b10c53b2c2d0736ad4922de5314dd8e2a31cb80f7e；study PROTOCOL 19adb7fd2484afd82c56f32d05f4b0ae05846e922d843a6af1f6b8b953847bdd。只审源码，0 entropy/world/Actor/fit/PMF/solver/统计资格；没有修改冻结包。

## 1. 结论与具体缺口

未见独立 law 进入 TRAIN/fit/selection、先看 TEST 后选参数、两臂读取不同 Gram、或把独立 posterior 用于动作的实现。world0 修改只保存已经算出的值，没有新增 student head/occupancy/DP。以下来源门应在真实 phase 前闭合或限定声明。

**前置 ENTRY receipt pin 未消费。** prepare_request.completed() 核前置 RESULT 与 ENTRY 成功，并把 pin 写入 prior_complete_entry_receipts；entry.py/run() 从不读取该字段。实际 Gram、fit result、candidate 文件有各自 pin，但这不能代替 phase lineage 的前后核验。建议科学/entropy 前读所有列明的 receipt pin，并核 phase/exit0/postcheck/failure/source/protocol；成功前再读相同原件。

**ASSETS.json 没有 after。** run 初读 request.assets 后，phase_input_check 前后核由内存 manifest 指出的 checkpoint/learned/evaluation 文件，却不重读 ASSETS.json 本身。建议 completed 前重核原 manifest pin。当前只可说实际列出的数据文件具 after 门。

**TEST 原始 truth 字节读取顺序。** run 的 phase_input_check(evaluation=True) 在 test() 内部重核 candidate manifest 前，已读 truth_transitions.npz 原 bytes 做 hash；np.load 数值解码确实在 candidate seal 门之后。控制器此前 prepare_request 已核 candidate，因此不是 TRAIN/fit/selection 泄漏。若合同要求任何 truth 文件读取前必须在当前入口先核候选，则应后移 evaluation raw 检查；若只要求 numerical loading，应精确区分两者。

## 2. 已核的信息顺序

TRAIN 的 definition allowlist 不执行旧 load_context 或独立表初始化；load_actor 只解固定 E6。sampler 先持久化固定长度 entropy tape，再按128-bit block/PCG64/固定六 choice 展开全部 proposal；重复与历史 exposure 标记不导致丢弃或重抽。

共同 features/parent/target/mask/fee keys、G/b/c/constraint 一次封存。fit-only worker 只读同一 Gram，不具 world/Actor/truth 接口，结束前再核 request 与 Gram；direct/Adam 同 numeric profile、半径和目标。compiled quadratic 不冒称精确逐row MSE。

SELECTION 先核两个 endpoint 与精确球，再写九个菜单参数及 MENUS_FROZEN，之后才取64个 learned IID world 的 entropy。最终两 candidate 文件与 CANDIDATES_FROZEN 完成后，下一独立授权 phase 才 TEST。

test() 核 manifest、1272B参数、精确球、source/checkpoint/profile，之后数值加载旧 independent law，才取 TEST entropy。四政策在同world/law配对，IID/OOD 保留原 pair id；完整处理全部 pair 才报告，不因失败、重复或坏结果删除/替代样本。


## 3. 缓存、pure-save、tie 与支持

ReachableWorld action key=(label,state,exact_fee)，没有 law。所有非 E6 行动显式用 posterior("learned",key)；E6 用原 Actor。独立 law 仅进 transition/terminal payoff。posterior 与 edge cache 含 law，Actor/phi cache 可共享但不改变政策。独立 law 特有可达状态也用 learned posterior 决策。

正质量分支用 F(float_probability)/sum 精确归一；inclusive calls 每决策加占用质量，fee 按边增量累加；PMF 结束核质量1、calls[1,7]、payoff[-3,1]。这是冻结 canonical state/T/K 合同下结论，不从缓存代码推出真实世界的条件充分性。

exact.py 旧5f97fbb7到新7cdad79b差异是 capture_values、terminal score hex、已计算V的8MiB保存和诊断字段rename。caller唯一 number==0；超限标unavailable，不换world或重算。由于三个terminal都合法，STOP +0为首项，最大score为0时选STOP；SUBMIT被选则score严格正，因此所选 terminal 的 Fraction→float→hex 不丢一个可被选中的−0身份。

augment 覆盖所有合法 continuation formal edges，包括零概率边；child索引大于parent且tick+1。全部结构可达 fee keys 进入target支持，可覆盖同 TRAIN world 学生改动作后的子节点；不证明新world泛化。全六action first-index tie 保持：STOP0赢continuation同分，continuation1/2/3赢SUBMIT4/5同分。零surrogate gap的tie也可能有不同calls/risk，仍须独立三预算门。

## 4. 失败与成本的准确边界

run 异常保留failed RESULT与已写prefix；entry finally写实际limits、总CPU/wall与source-request postcheck。内层RESULT/SEALED completed=True早于entry after，所以必须同时要求ENTRY和可信终态；prepare_request按此核，不能只读内层RESULT进入下phase。

三项陈述须准确：

- 失败中局部 Counter 未必返回RESULT。已保存world prefix与ENTRY总CPU可用，不是失败过程完整精确调用账。
- selection保存逐world phases；TEST仅最终累计Counter与全phaseCPU，没有逐world phases或统计/I/O独立计时。不能把共享Actor成本称作每臂独立端到端耗时，也不能说TEST全部类别计时齐全。
- Outputs.used cap包含phase evidence/RESULT/SEALED，但最后的ENTRY_RECEIPT不在此数中。若严格总cap包含wrapper receipt，须预留扣除；否则应声明证据cap加另有界receipt。

这些记录边界不要求改teacher、目标、law、两臂坐标、sample数或统计门。原解析资格的未执行/失败状态由其真实回执独立陈述。

## 5. 阅读范围与范围外

完整读 orchestrate、entry、prepare_request、sampler、loader、lazy_eval、fit_worker、graph、common、新exact、SOURCE_MANIFEST、ASSETS、study PROTOCOL与MATH合同；读 pair_gate 的固定输入/after接口。selection数学已有前审，本次只有scope字符串变化。另核原joint_deploy、proposal_adapter、joint_law及joint_task Oracle/planning枚举与OwnTableLaw。

qualify_analytic.py只读solver/Gram/teacher前段，不能计本代理全审；其完整资格以root审查与独立可信执行为准。本报告不等于重新核全部上游/运行平台，也不替代未来真实phase、人口统计或六模块质量证据。所有已读原件身份见 SOURCE_PINS.json。
