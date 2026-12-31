# R373 条件边际、随机费用与原 NDU 的来源接合

状态：SOURCE_ONLY。新薄接口和菜单未导入、未执行。没有新模型、native、训练、采样、风险求根、H/provider 或普通 ref 操作。

## 1. 先恢复已有成果

原 J4–J7 共单调最坏方差和 J8–J12 score/gap/方向不是本轮新发现。原稿 blob 4ff04f1225d461a56625a37449b4ac9b34d7d860，13758 B，SHA256 2cd790823554efac576ee223e2247fe54966689e5ae847e6dee7d90e79613135；其精确路径在 docs/research/ndu_joint_law_r355/THEORY_PEER_BUNDLE.json（0ab512b208efaefabc957d9d95c582285c841919）内 authority/PROOF.original.md。发布可读版 JOINT_LAW_AND_GLOBAL_ONE_STEP.zh.md 增四项澄清后为15062 B/blob 488b4b8fe844ece87844937f6dfbd5829b78081a。

固定研究提交 cb92cd9bb7ab227bd66c457ec0dd6b32bacb736a 的 docs/research/ndu_joint_law_r355/SOURCE_BUNDLE.json，blob 074e2408704f2f92cd6797b832e248decda3438f，291313 B / SHA256 094c3e5b3e27dd04723a80b9794bd62f41f0b22601560a7393b1da5ac429d4af，已有：
- 2–4模态、各至多4原子，精确共同分位、零质量/重复值/断点合并，至多13联合原子；
- 完整有理 mean/second/covariance 和中心化 Gram 恒等式；
- P160 score、梯度、全simplex support gap 与固定权重方向；
- 不把用户质量权重或非线性compute allocation当固定线性payoff。

ACTUAL_EVIDENCE.json blob d1d79d8e36635fd726aa4dc6ed659df2019abc82，254284 B / 2c075f2167ff881bf917d402442a5ec534b60e9698dcf4d7b1aa178bd16191ab，保存一次 ROG 实际211/211、234行TRACE、19源首末一致。5次共同分位、6joint、6moments、6score、6sqrt，模型/反向/H逆/优化/采样/采用均0。本轮重新核了10原件的完整字节pin、19源接合、211个saved passed标志和234行计数；没有重新执行这些数值检查。

R373 coupling 包82db6b3d0ad5adb1070a61e0e4a0d8ebdeb47842 已有完整 joint transition 的 reward-cost+discount*continuation readout及原profile O1的L2误差。其C07/C08随机费用相关性反例和已完成230检查不改、不重跑。源码检索无结果不是研究分支未实现的证据。

本轮只增一个可核接点：将同条件的质量/费用原始记录变成完整净readout与协方差见证；没有joint时，使用已资格13段质量见证叠加费用反向分位，得到最多16段保守law；成本或条件边际缺失时明确返回不可识别。后续global NDU和训练必须消费同一个净law及tape，而非先减平均费用。

## 2. 三种来源必须分开

|输入来源|允许计算|输出范围|
|---|---|---|
|同条件、动作、生成器/评估器/clock版本的joint trace，每条有质量向量与同事件完整总费用|按同一条记录形成 R=sum alpha_i X_i、Y=R-C，保留原概率/经验权重与所有cross terms|若权重来自有限采样，只是经验目标；真实总体置信需另有校准|
|仅有同条件质量边际和费用边际|对全部相容coupling取共单调payoff最坏；费用用 -C 的升序分位|对所供边际的精确最坏值，或真实边际校准事件下的保守值；不是估计真实相关性|
|缺少条件身份、缺某质量边际、随机费用只有均值/没有law|不输出真实NDU数值，也不补独立性或零费用|UNIDENTIFIED，明确缺失项|

条件身份包括共同公开state/history与action、generator/model snapshot、evaluator/payoff单位、风险profile/clock及完整cost coverage。相同字符串或摘要只保证数据接合，不能证明这些声明在真实世界成立。新输出明确 population_validity_verified=false。质量、风险偏好、时钟和收费尺度固定，不能被actor自改。

## 3. 原静态定理的完整L2版本

固定 M<infinity、alpha_i>=0、beta>=0、delta>0、每个真实边际 F_i 有有限二阶矩。q_i(u)=inf{x:F_i(x)>=u}，0<u<1。用同一个U~Uniform(0,1)定义X_i^up=q_i(U)，mu_i=EX_i、Sigma^up其协方差。这里的任意非负暴露是数学对象；既有实现只支持精确simplex和有界负质量，不放宽原门。

有界二元变量先平移非负。layer-cake给
E[XZ]=integral integral P(X>x,Z>z) dx dz
<=integral integral min(P(X>x),P(Z>z)) dx dz。
同U的两超水平事件都是上端区间，逐点取等。平移项仅依赖固定边际均值，因此原变量也有相同乘积极值。

对L2变量用T_K(x)=max(-K,min(K,x))。截断分位a.e.等于T_K(q)。T_K(X)->X于L2，且
|E[T_K(X)T_K(Z)]-E[XZ]|
<=||T_K(X)-X||2||T_K(Z)||2+||X||2||T_K(Z)-Z||2 ->0。
同样处理分位乘积，故E[XZ]<=integral q_X q_Z。把所有pair相加，交叉系数2alpha_i alpha_j非负：
sup_coupling Var(sum alpha_i X_i)=alpha^T Sigma^up alpha。
同一共单调law达到所有非负alpha的界。零alpha、原子、重复值、退化边际、beta=0都允许，不声称最坏law唯一。

原风险F_delta(Y)=EY-delta*beta*(sqrt(1+Var(Y)/delta)-1)，用户本题Phi是delta=1。
均值固定、罚随方差非减，因此
inf_coupling F_delta(Y)=alpha^Tmu-delta*beta*(sqrt(1+alpha^TSigma^up alpha/delta)-1)。
确定费用c在RHS只扣一次；若H严格递增且其像覆盖RHS，
inf H^{-1}(F_delta(Y)-c)=H^{-1}(inf F_delta(Y)-c)。
共单调law取得等号；实际coupling集合若有额外限制，上式仍是安全下界但可能不再可达。真实未知coupling的值可以高于该最坏值的上端，不能把“最坏值外包围”当所有coupling值的双侧区间。

这继承J4–J6。L2延拓的用途是下一节校准，不是新增一次经典分位资格。经典出处的正式核验范围另列 REFERENCES_AND_READ_SCOPE.md。

## 4. 随机费用的最小可验证改进

设R=sum alpha_i X_i。完整joint记录直接给
mu_Y=mu_R-mu_C，
v_Y=v_R+v_C-2 cov(R,C)。
新端口同时保存从Y原子直接计算的v_Y与右侧展开，必须精确相等。若先扣EC再以R作风险，就删掉了v_C-2cov(R,C)。缺陷不只是均值不够精细：
F_delta(R-C)-(F_delta(R)-EC)
=-delta*beta*[sqrt(1+v_Y/delta)-sqrt(1+v_R/delta)]。
符号可以正、负或零，所以不能把均值费用接口当作保守替代。

精确例：X在{-2,0}等概率，C在{0,2}等概率。C=X+2时净值恒-2，v_Y=0；C=-X时净值为{-4,0}，同均值-2而v_Y=4。两个cost边际相同。R373 C07/C08已经实际演示同类相关性改变STOP；本轮只继承其结论，不再次运行。

仅边际时，对Z=-C应用第3节而不是对C应用同向“好事件”排序。共同U上：
Y^worst(U)=sum alpha_i q_i(U)+q_{-C}(U)。
它是所有质量与费用相容joint law中原F_delta的精确最坏值。等价地质量越坏时收费越高；有原子时用广义逆，不用容易在跳点混淆的未经限定逐点公式 -q_C(U)。

现有质量law.py最多4模态/13分位段，不改这个既有门。新 cost overlay 仅取这份已构造的13段见证与一个至多4原子的-C CDF，合并断点：
N<=13+(4-1)=16。
每个新区间同时选择原quality段和cost段，按区间长度输出完整quality vector、C、R、Y。逐边际精确回投质量与费用；所有段、零质量删除、联合质量、cost covariance和scalar moments均保存。这是独立最多16净原子的扩展端口，不冒称旧13原子/HIA7-lane或Torch数组已全部资格。

确定费用是常数C的特例，F_delta(R-C)=F_delta(R)-C。端口一律在每个净readout内扣费，后风险费用计数为0；因此不可能同时在risk外再减同一笔费用。若上游原本给rate，必须先依固定clock在来源层生成总费用，不能由本端口猜单位。全部activation/encoder/decoder/planning费用是否已覆盖是上游可审前件；“cost=0”的人工目标不等于真实计算免费。

## 5. 接到既有global NDU与训练日志

本轮输出一个有内容身份的净law tape：
- 固定 context/model/evaluator/quality-unit/clock/profile/cost-contract 身份；
- 原event id、精确p、每模态质量、同事件完整C、R、Y；
- exact mu_R, mu_C, cov(R,C), v_R, v_C, mu_Y, v_Y；
- 原F_delta的P160 score与同次risk scale；
- empirical_joint / specified_joint / marginal_worst / unidentified四种诚实状态；
- 保留 provenance 和未验证的population前件，不由SHA推出统计真实性。

现有global NDU入口应消费这同一p、Y和driver，接受值后以同一tape绑定H'(V)。当前新端口不计算H^{-1}，不伪造已经绑定的global-value ID。字段global_ndu_forward_id和outer_H_slope保持null，直到真实调用者以实际accepted forward补齐。训练日志若没有这一接合，不能声称以下pullback已进入模型。

固定alpha/beta/delta及H，p_theta随参数变化且sum dp=0时，记
s=sqrt(1+Var(Y)/delta)，b_e=1-beta*(Y_e-mu)/s，
ell_e=Y_e-beta*(Y_e-mu)^2/(2s)。
正确同次微分为
dV={sum_e p_e b_e[sum_i alpha_i dX_ei-dC_e]
      +sum_e dp_e ell_e}/H'(V)。
因此source-only返回的是RHS对净原子Y的区间partial p_e b_e和law切向系数ell_e；quality通路乘固定alpha_i，fee通路取负。不能detach cost变化、忽略law变化，或另对平均费用backward一次。若profile、clock、权重也变，公式不完整；本端口明确冻结它们。成本是不可微实际工作计数时，应保留端点费用评价或适用的离散估计合同，不能自造光滑price。

给出law tangent不是允许actor自由降低预测坏事件概率。真实world law和外部质量评价保持固定；仅在具有合法生成/score-function或模型校准合同的参数方向上使用。经验记录只支持该经验目标；既有speech静音、均值、bigram/STOP强基线和负结果均不因此消失。

## 6. 真实条件边际未知时的校准接合

假设某个已有外部证明的共同事件E上，对完整已声明条件/动作/模型查询同时有W2(F_i,Fhat_i)<=epsilon_i。由第3节乘积最大化也得到一维恒等式
W2(F,G)^2=integral_0^1(q_F-q_G)^2。
同U上的分位差满足||sum alpha_i(q_i-qhat_i)||2<=sum alpha_i epsilon_i。

继承R373 ORIGINAL_PROFILE_SCOPE_ZH.md/O1：
|F_delta(Y)-F_delta(Yhat)|<=K||Y-Yhat||2，K=sqrt(1+beta^2*delta)。
故两套全Fréchet最坏score之差<=K sum alpha_i epsilon_i。
如果随机费用边际也有W2误差epsilon_C，它作为-C坐标贡献K epsilon_C；若只有确定费用绝对误差e_c，则在risk外只加e_c。两合同不同，不能把随机费用误差误乘1。固定H' >=a给NDU最坏值差<=总误差/a。

外部校准半径、有效样本数、同事件概率预算、查询覆盖必须由真实来源给出；本包不计算这些未知数字。多个单独边际的置信断言不自动组成同一事件；观察结果后改model/query需要新的覆盖或本来就uniform的证明。不存在“从文档有calibration_scope字段就推出真实总体正确”的步骤。

对给定有限support盒直径B和有效TV界epsilon，可由maximal coupling给W2<=B sqrt(epsilon)。这只是转换定理；如何获得TV界和有效独立单位仍是另一条证据。无可靠边际/cost来源时，最小诚实输出是unidentified/null，而不是报独立组合的高值。

## 7. 动态与非加性边界

一般continuation不能直接用共单调闭式。两Bernoulli边际下V(x,z)=-1{x!=z}，同分位V=0而反向耦合V=-1。负暴露也失效：X1-X2在共单调时方差0，反向时方差1。改变decoder/动作改变边际，必须重绑定，不可沿用固定Sigma。

有限时域递归需要：完整共同state/history/预算/clock与合法action/STOP；每(t,s,a)非空紧conditional ambiguity set；可按状态/动作拼接的矩形性；所有backup/插值/误差比较留在共同不变盒，原风险对continuation单调。充分条件为beta*盒跨度<=1，或逐域证明风险边际非负。H严格递增、费用与动作clock相同。此时紧性/连续性使局部极小取得，单调性保持子策略序，矩形性允许拼接，逐层向后归纳得到所定义递归博弈的值。

这继承J13，不能将原Phi在任意域都当monotone chi-square-simplex扩展。R373 C02已经保存两者差异。一般V(S')仍需完整joint readout；静态末端的共分位方差界不是全路径自然最优。共享未知世界参数跨状态约束通常非矩形，逐行矩形化扩大对手并更保守，不是精确原问题；posterior标签也不自动证明充分性或矩形性。

## 8. 本轮交付范围

新代码仅做确定的来源分流、净law/费用协方差见证、原P160风险与局部微分接口。全部真世界校准字段保持unknown，global forward与optimizer adoption保持未接。新有限菜单只检验这条成本敏感接线和16段边界，不重跑旧211/230菜单，不新增模型或实际训练。原核逐字继承；若新菜单以后通过，也仅支持该固定有限接口，不扩为真实语义质量、跨模态自然joint识别或神经全局最优。


## 9. 当前训练/记录源码的精确接合边界

本轮全文读取了 global_ndu_training_round_v1 的 training_law.py（blob67482e7c0fa2e59d43c9f976e9ff8fb27e6fb3f6，5339 B / ee7afe662a652da78a572a2f752867a5b3e1c7cf82e86c9a978aa596baefe45f）及 training_updates.py（blob1200279374cac9897298dc594b0dd40d8a08d98f，5697 B / 53c6f7942178a554103696344d5dbc7429bab5ecbb4c16967196c3ee3b02b647）。

真实旧入口约束是CPU float64、128个原子、uniform 1/128、readout在[-4,0]。value/law都传入zeros_like成本项和0标量费用；profile固定delta=1、rho=.02、lambda=.005、beta属于{0,.1}。summary保存value/denominator/rhs/mean/variance/scale/beta/atoms；law还保存law_digest。update确实用同一全law的cotangent重放梯度，在六个冻结步长中以实际rhs差和实际value差判断，再保存已接受checkpoint。

因此“已有全局NDU训练”是真实存在的，但这不是“多个模态同时发生的完整joint law”或“已经扣全物理计算费”。新端口至多16段/可非uniform/净范围可到[-8,0]，不能直接塞进该128原子入口或重复填充而不证明概率、support、profile、source一致。本轮不修改它，也不声称新增端口已进入其Torch backward。

可验证的最小增量是新完整净law tape与费用微分：未来真实caller须在原scalar.global_cotangents/optimizer.trial_decision旁记录net_law_sha256、risk_tape_sha256、同次accepted H forward及slope，并让both baseline/trial消费该同合同净readout。无该真实forward时新输出的相关字段保持null。边际最坏模式中的局部partials只属于构造出的finite witness；没有计算分位排序或区间质量对边际参数的链式导数，不能直接冒称robust-objective parameter gradient。

父节点另完整核对的当前stem为 tools/hcsn/direct_stem_20261227/upstream/model.py（13012 B / 3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3）：input_conditioned_frozen_erlang_v1，2层32宽，输入决定rates，不是Brownian QVI。这里将此作为父节点给定的范围事实，不计本轮独立全文读。新context强制generator_family、operator_revision_sha256、policy_generation_sha256；原生QVI full-Z0和该训练stem的状态证明不能互认。

新cost_scope强制区分synthetic_total / partial_meter / claimed_total、included_components、unmeasured_components和证据身份，证据hash必须与共同context的cost_coverage_sha256相同。完整物理成本真实性不由字段或SHA验证，physical_cost_completeness_verified恒false，physical_cost_adjusted_value保持null。training_meter目前dense forward MAC/block/output bytes只是部分计量；backward/非线性/扫描/host overhead的未测项必须原样保留。若真实目标包含它们而无分布或可靠界，目标是UNIDENTIFIED；不是把未知成本设0。

另外本轮全文读固定85f的 codex-rs/core/src/tools/executed_tool_calls.rs，blob7434728e7e96bdf7f0abf927b278c1859c886919，12203 B / 16f0a77d23e2cfd4565228e978ab4e143c1eaafb09b567a231d4f9ef6a3f5a9a。它是best-effort attempted元数据：8KiB单参数、32KiB保留预算、256pending；取消/compact/yield无后续wait可缺记录，不能证明工具成功或全费用。UI恢复/redaction视图也不是未删减原始来源。新caller必须另绑定实际owner/source原记录；本包未读取或声称拥有这些未来真实joint traces。

## 10. 最坏值比较与真实增益不可混写

每个端点的共分位输出包围的是该端点的最坏值。即使 worst_after > worst_before，也只说明所定义robust criterion改善；它不单独证明同一真实未知coupling下的after-before为正，因为真实before可高于其最坏值上端。

固定同一H/profile、真实边际已校准时，一个无需新inverse的充分门是：after的最坏score下端严格大于before在全部相容law上的score上端。一个普遍但保守的before上界是其完整净均值，因为beta>=0给F_delta(Y)<=EY。若before完整joint已知，可改用其合法score上端。共同不确定coupling可以用更强的paired robust差界，但不是本轮已实现的运算。现有新端口不自动adopt，所有真实校准/同世界比较前件继续显式记录。

未计费用缺口也无法由dense计量补齐：即使所有可见trace与部分费用相同，额外未观测的确定费用K可任意增加，cash-invariance使净score减少K。因此没有完整费用上界或可信来源时，不存在从这些记录推出的一般有限真实成本后下界。若以后获得完整遗漏费用的L2上界epsilon，则第6节的K_risk*epsilon给一个有声明前件的误差项；本包不填写这个未知数。


## 11. 另两条已有桥接不能抹去

父节点随后完整读到 research/hcsn_rollover_theta_20261229/LATEST_NDU_BRIDGE_DELTA_ZH.md：已有finite_ndu_hcsn_bridge（非entropic，固定HCSN Erlang输出到真实Torch的桥，训练参数0，7维创新/8事件）及dynamic_hcsn_portfolio（entropic、两期、5个allocation logits的BP、12次训练与独立标量oracle）。本轮按父节点来源纳入prior，未重新全文读其代码，不计新增覆盖；父节点给定ref前缀ed6789不能替代完整immutable身份。

所以剩余接口缺口不是“项目没有任何桥”。本包具体解决的是完整条件质量/随机成本的净law记录及保守边际接合；仍缺真实条件边际/完整费用来源、参数改变law时合法的导数来源、与自然媒体训练真实callsite的同次接线。原entropic动态桥和原Phi的风险profile也不能互换。新端口没有覆盖或改写上述既有实际。


## 12. 完整状态/预算与远端成本来源

新context还强制state_snapshot_sha256、budget_contract_sha256、remote_cost_source_sha256，连同已有family/operator/policy-generation和context/action一起进入每条joint row的context摘要。声明应绑定完整history/typed-state/预算与未删减实际远端cost来源；字段存在本身不认证真实性，缺失者不能从UI或telemetry补造。

父节点新增审阅指出：rollout_budget.rs只是进程内加权token（优先服务端units），不是MAC或云费用；control_tool_analytics.rs的RAII local begin/end/Interrupted不证明provider释放；turn_metadata.rs的MCP视图会去掉部分harness/agent/parent/root字段；thread_rollout_truncation.rs会删除startup并处理rollback。上述信息本轮作为父节点提供边界保留，未新增计入独立源码全文覆盖。

因此这些telemetry只能成为有范围说明的辅助材料，不能单独认证同一完整条件state、工具成功、远端结束或全物理费用。当前包仍没有实际总体/完整费用证据，physical字段保持未识别，不能把新增hash字段当成填补该缺口。
