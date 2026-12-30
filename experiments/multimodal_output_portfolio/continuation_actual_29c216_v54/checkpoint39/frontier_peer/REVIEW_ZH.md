# 四模态 frontier 包：独立数学与源码对照审阅

## 1. 结论

对冻结 `ndu_theory/four_modal_frontier_enclosure_v1` 的全部正文与输入/退出合同完成独立审阅，并全文对照真实 `78761df0…` 的费用、现金、动作约束、生成、当前状态、转移、risk、值与保存值消费者。结论是 **CONDITIONAL_MATHEMATICAL_SOURCE_ADMISSION：在正文明确的固定参数点、有限转移有定义、真实 hard quality 范围、完整信息状态与可行策略类条件下，主要定理成立；没有发现必须改写原冻结包的确定数学错误。**

这不是来源或运行准入：7876 新科学/全保存 reader 的实际、未知818全图分支的机器 totality、shared actor 的实现性、root-reset 数值等价、全W最优、真实世界条件律、primitive VJP以及HIA均未在本审阅中得到资格。未执行任何被审项目函数、law、solver、codec、模型、consumer或H，也没有写Git refs。本地执行仅为完整文件字节/ZIP/JSON/AST元数据核验。

精确冻结身份：

| 对象 | 字节 | SHA-256 |
|---|---:|---|
| Frontier SOURCE_MANIFEST.json | 960 | `93b459d4c978f0b4881c16ed6819d6417c7b8bb3393cd48fdc6cfc8fade77dc6` |
| THEORY_ZH.md | 18487 | `78aefe86780919fe099e4194192f7839f3aadf44d6943c78334339674087080b` |
| Frontier SOURCE_ORIGINALS.zip | 29083 | `7657f0571345bfc8407de9c158f3d416503c2dd811fe1d90d343633e631bc9f2` |
| 真实 forward SOURCE_MANIFEST.json | 101022 | `78761df08d2668f37f2f179990d93bfb8caa6df5b41f755a0c17840827c680fb` |

本报告是对证明内容的审阅。`BYTE_REVIEW.json` 只记录原字关系；`READSET.json` 明确全文语义读取范围，不把整个父包的哈希覆盖冒称所有父代码已重新作语义审计。

## 2. 费用与现金：公式确实对应7876

`jw_budget.fees` 从原 fee 记录取 `emit=terminal[0]-P`、`refine=current[0]`、`root=static_total[15]-emit=10P+common`。`mm4_fees.policy/per_row` 保留原 binary64 乘法所得的 emit/refine 有理提升；它们不能在消费者中替换成理想的9P/18P。root common 含 setup、可见量copy与原extra-root词，非负且对同一row固定。

真实 `legal/successor/selected_values` 对应：

- 非终端统一 decision `d=P`；terminal `d=0`。
- flow 的 `f=refine+4P` 在除以 `α=5/4` 之前扣；第一次flow的entry `ι=P` 在折扣之外扣。
- reset `r=P` 和父decision均不折扣；reset减少fuel而不减少remaining_flows，保留entry_paid。
- flow现金减少 `d+f+ι`，并为其后继的decision（若非terminal）和完整emit预留；reset减少 `d+r`并为同t后继预留decision+emit。
- root common先从可用现金扣一次，最后从root值扣一次；“现金扣减”是可行性约束，不是再加一次value费用。每row root费须分别扣，不能因为称common就跨两个row从initial risk外统一提出。

正文的Bellman表达准确：

\[
F_i=-d_i+\max\{H_i-e,\;\gamma[G_F(p_i,F_{flow})-f]-\iota_i,\;F_R-r\},\quad
V_r=F_{root,r}-c_r,\quad U=G_I(\nu,V).
\]

`jw_value.row_value` 对已保存child自身策略值做backup，动作以Q.lower最大、Stop/flow/reset固定顺序破同值。这只是一个可行有限表策略。正文正确拒绝把该选择的upper或这些own-child Q.upper的max称为83最优upper。

### 现金值盒的非循环证明

先对任意已在K内的向量证明第3节的G单调/常数保持，再对rank归纳，不需要先假设父值在K。

1. terminal或Stop：合法性给 `b≥d+e`，所以 `H-e-d≥-b`，upper≤1。
2. reset：归纳有 `F_R≥-b_R`，且 `b_R=b-d-r`；因此 `F_R-r-d≥-b`。
3. flow：全部16子节点有相同 `b'=b-d-f-ι`。归纳给各child≥−b'；单调和常数保持给G≥−b'。于是

\[
\gamma(-b'-f)-\iota-d+b=(b-d-\iota)(1-\gamma)\ge0.
\]

最后非负性由flow可行性给出，因为 `b-d-ι=f+b'≥0`。upper由G≤maxchild≤1、非负费用和γ≤1成立。root `b=B-c_r`，扣c_r后仍在 `[-B,1]`。因此 `K=[-1/16,1]` 可归纳使用，不依赖未证的最优动作或参数单调。

## 3. 两种risk不能混用

对固定正概率p，令 `μ=Σp_jv_j`、`S=√(1+Var_p(v)/h)`。原源码使用

\[
G_0(p,v)=\mu-h\beta(S-1),\qquad
\partial_{v_j}G_0=p_j\left[1-\frac{\beta(v_j-\mu)}S\right],\quad \sum_j\partial_{v_j}G_0=1.
\]

因为K直径D=17/16，`|v_j-μ|≤D`，且S≥1；无需假设方差非零。flow的β=1/2，initial的β=1/4，得到：

| 层 | h, β | q_j/p_j | 动作外系数 |
|---|---|---|---|
| flow | 1/4, 1/2 | 15/32至49/32 | 4/5 |
| initial | 1/2, 1/4 | 47/64至81/64 | 1 |

两者hβ虽都为1/8，根号参数不同，因此不能由相同前系数推同一导数。源码 `jw_law_risk._parameters` 分别只允许n=16 flow与n=2 initial；`initial_law` 另保证ν在[3/8,5/8]。正文准确对应这些不同ABI。

若采用原已证明的monotone-hull定义 `G_+(p,v)=sup_{min(v)≤w≤v}G_0(p,w)`，整个优化盒仍在K内；上述正偏导使sup恰在w=v取得，故G+=G0。等价的概率约束dual中，原unconstrained q已经全正，也不触发support裁剪。此结论限于该值盒。对未知分支，必须先用已证明的值域建立上界；不能把任意预测词强行clip进K再声称原预测已合格。

以端点常数向量比较还给出 `min v≤G≤max v`、cash additivity和K内L∞ 1-Lipschitz。这些足以支撑frontier界，不需要对不同分支假设统计独立。

## 4. 83与818：是动作类差异，不是law截断

7876 `declared_actions` 在root允许flow而不允许reset；第一flow保留全部16原子；只有第一原子0或15允许第二flow及其reset后的flow。每个flow仍使用16项原law，没有对留下的事件再归一化。

全部现金允许时：

\[
N_{00}=N_{01}=1,\quad N_{10}=17,\quad N_{20}=273,\quad N_{11}=34,\quad
N_{21}=1+16\cdot34+273=818.
\]

flow数为50，physical边800，reset17。固定稀疏图为 `1+16+32+2+32=83`，flow5，physical80，reset2。代码以这些数作上限；有现金屏蔽时，真实生成数可以更少，不应以文字“83/818”代替实际index的计数。

一个新增第一层完整direct/reset单元为33节点、2flow、32边、512 q.step、128个实际modal candidates、1reset。root-reset整单元为273节点、17flow、272边、4352 q.step、1088 candidates与一次reset。这里四个head候选/边与16ticks/边都与 `jw_transition.physics/active_child` 相符，不是把没有运行的随机抽样算成工作。

2t+k在flow下降2、reset下降1；t=0禁止reset，所以拓扑严格有限。费用与cash只删动作，不能增加这些最大数。对应全legal动作不能直接调用7876的 `legal` 获得，因为它最后显式与 `declared_actions` 相交。未来consumer必须独立实现“原现金/fuel合法性，不含83mask”的FULL_ACTION_SPEC，并保留原Stop可行性。

## 5. 可行策略类与共享参数

对完整可见历史上可各自选动作的有限表类，83mask只删full动作，所以restricted表类包含于full矩形表类。单调归纳给83最优≤full最优。

这不是共享actor实现定理。固定同一W/模型点后，矩形表值是该点任何可行selector的upper；它没有覆盖改变W后law或转移随之改变的另一个模型。若actor的输入没有cash、fuel、history、持久输出或row辨识信息，有限表不一定能用同一owner实现。即使输入含这些字段，也需要证明该actor类能实现该有限表，而不是仅有完整state schema就视为实现完成。

正文第9节的两历史反例正确。两个不允许区分L/R的常动作actor仅有(1,0)或(0,1)，其initial值为

\[
\frac12-\frac18(\sqrt{3/2}-1)=\frac58-\frac{\sqrt6}{16}<1.
\]

矩形表可选(1,1)，值为1。额外给R强制Stop的mask若不属于原actor接口，会扩大可行类。故“83 masked lower≤full unmasked actor optimum”不是无条件真。正文已准确限制该包含关系；未来无实现证据时actor lower必须为null，仍可报告离线83表策略lower。

## 6. Frontier上下界：证明与可实施性

### 6.1 下界

已保存own-policy节点值是同一张有限表沿自身child-policy组合的区间。对未观测frontier，若预注册合法Stop fallback，可用 `−d−e` 作其策略lower；Stop硬质量未测量，不能伪填H=0的actual。这个fallback在矩形表类可行；对shared actor另需mask/owner实现证据。

向上只组合所选动作及该策略自己的children；root扣原row费再用同θ的ν。这样得到Lπ≤Uπ。更换W、用另一个actor的child lower或在row之间挑不同共享owner，会破坏这条可行性链。

### 6.2 上界

full upper每个节点要对全部full合法动作取max，children也必须用full-optimal upper。有完整law时，可由单调G把child upper送入原risk；没有law/child实际时，用 `G≤max child≤1` 是合法的统一乐观界。Stop upper为 `1-e-d`，unknown-flow upper为 `γ(1-f)-ι-d`，reset upper为 `1-r-d`。也可以对未知逻辑子树按费用和cash继续作不依赖state的有限backup，但不能称未知physical state已生成。

观察子图的actual node/state/cache/raw/output/ACK不能被逻辑未知节点替换。frontier必须是无重叠antichain，未知子树须有唯一parent/action/atom；未展开flow的16个原事件不能偷删成两个极端事件。取先前合法界、值域与新外向区间的交集是安全收紧；空交集说明来源/算术/条件不成立，必须拒绝。

由逆拓扑归纳，`F_full,rect*≤upper`。结合Lπ给 `0≤U_full,rect*−Uπ≤Ufull,upper−Lπ`。actor regret可以由同一矩形upper减真正actor lower界住，但不能将其全部归为“遗漏分支误差”。预算用完只能保留界和HOLD，不能把新upper的存在本身写为ε达标。

### 6.3 实施所需的最小分栏

必须同时保留：actual own-policy lower/upper；独立83 optimal upper；full rectangular upper；在实现证明通过时才有的actor feasible lower。后两类不能使用旧own upper改名。当前理论包没有consumer实现或实际结果；正在写的新consumer应以此分栏为硬输入/输出合同。

## 7. 非均匀误差与14δ/5独立推导

固定同一p，取K内x≤y，e=y−x≥0。线段积分导数q，结合 `Σq=1` 与 `q_j≤(1+βD)p_j`：

\[
0\le G(p,y)-G(p,x)\le
\min\{\max_j e_j,(1+\beta D)\sum_jp_je_j\}.
\]

所以flow传播为 `γ min(max e,49/32 Σp e)`，reset为e_R，initial为 `min(max e,81/64 Σν e)`。这是确定性包含关系：无需分支误差独立，也无需最坏误差向量由同一共享参数同时实现。共享参数通常只使此矩形误差盒更保守。

对真正full可行的固定π，定义每个非终端的

\[
r_i=\max_a Q_i^a(F^\pi_{children})-d_i-F_i^\pi.
\]

π自己的动作在max中，故r≥0；terminal仅Stop，r=0。各动作这里必须接同一个π在所有相应counterfactual histories的continuation。若将每个动作接不同最优策略，就不再是π残差。

令 `E_i=F_i^*−F_i^π≥0`。用 `max A−max B≤max(A−B)` 及上述传播，得

\[
E_i\le r_i+\max_aT_a(E_{children}).
\]

若所有非终端r≤δ，terminal为0，则

\[
B_{10}=\delta,\quad B_{20}=\delta+\gamma\delta=9\delta/5,
\quad B_{11}=\delta+\max(0,B_{10})=2\delta,
\]

\[
B_{21}=\delta+\max(\gamma B_{11},B_{20})
=\delta+\max(8\delta/5,9\delta/5)=14\delta/5.
\]

root fee在同一比较两边相同，initial又是1-Lipschitz，故initial regret≤14δ/5。这没有把reset错误地乘γ，也没有在t=0另加不存在的decision residual。

保存区间残差upper使用 own-child upper 与 own-node lower：`max(0,max_full Q(own-child upper)-d-own-node lower)`，确实包住r。未知full动作要以合法统一upper补入，不能删掉；若全π未定义，要先登记合法fallback扩展。数值误差η、费用/law/hard误差必须另列，不能从critic经验MSE推 uniform δ。

## 8. Root reset 支配条件与不能提前使用的简化

第7节是充分条件命题，未把它当7876已通过的机器关系。其论证正确：若reset后的所有数值、信息、clock/entry/law/转移与原root等价，cash仅约束合法性，且类对相应策略模拟封闭，则原root直接执行reset后k=0策略，与reset路线只差额外 `d+r`。直接路线有更多cash/fuel，所以可行并严格更优。

必须覆盖persistent raw/output、重新compose的cache、原actor可见clock、history/reset标记、remaining cash在ActiveStep中的作用，以及控制类是否能忽略这些差异。仅400state复制相同不足。真实 `jw_transition.reset` 复制origin物理状态，保留当前raw/output并重算cache；7876没有生成root-reset分支。因此本次也不把root-reset支配写为actual/source等价已闭合。

默认full上界仍需含这273节点逻辑子树。若将来全部数值与实现性条件闭合，才可删root reset，节点最大值变545；545−83=462=14×33。这个算式成立不代表当前已取得剪枝资格。

## 9. 已尝试的反例与范围检查

未发现反例击穿正文当前附带条件的主要命题。以下纸面压力例说明这些条件不能在实现中省略：

1. **Own upper不是optimal upper。** lower-greedy选Stop，而另一动作区间下端稍低、上端显著更高时，selected policy可以非最优；沿own children得出的上界并不覆盖child的所有控制选择。正文与原saved-reader均正确保留这个差别。
2. **Flow不能借initial常数。** 一个很稀有低值child、其余children近高值时，flow的 `q_j/p_j` 可逼近49/32；拿initial的81/64作flow加权上界一般不足。正文用了正确常数。
3. **两极端原子并不占主要概率。** u全1/2时，六κ的和为−13/16；0/15两极端各为 `(1/16)(1−13/64)=51/1024`，总51/512，余下461/512。这个公开公式纸面例支持正文警告，不是一次新law计算或真实kernel观测。
4. **Shared-owner拼接失败。** 第9节两历史alias反例已复核；新增强制Stop接口可扩大类，不能将masked策略自动移植给没有该接口的actor。
5. **未知转移totality不能由值域推出。** 可以给一个数学上有定义的未知子树上界，却不能据此宣称未知q.step/codec在机器预算内一定成功。正文首段及退出合同保留该条件。

## 10. 对正在实现的consumer的核验要求

这些是现有理论的落实点，不是原包must-fix：

- 固定每endpoint自己的W、initialν、两个row、fee词和source；跨endpoint的新W不得共用law或child表。旧J/U门与owner不变。
- FULL_ACTION_SPEC独立恢复cash/fuel/entry规则，不能直接复用带83mask的 `jw_budget.legal` 或仅枚举已保存children。
- 为未生成的full动作保留覆盖完整16原子/单reset子树的frontier；未知state、payload、law均null，不复制某条actual来补洞。
- 已保存83每个节点的hard、law、cash、完整own-policy值和ACK都需绑定；true optimal upper单独从所有动作及child-optimal upper构造。
- 平方夹界验证应检查非负下端、上下平方与operand的有理不等式、完整舍入/费用顺序，不能只相信producer的`passed`或G区间字段。
- 原own lower即使足以作为完整矩形表的可行lower，也不自动成为shared actor lower；缺实现性证据保持null。
- 输出full upper−own lower及可解释的残差upper，所有区间、未知覆盖和来源全保留。原own-upper、83optimal-upper、full-upper不得合栏。
- 14/5仅当全非终端的同π residual有统一δ且terminal残差0；若只核可达已选分支或83动作集，则只能报告对应受限范围。
- 任何实际新增展开另版登记调用/费用/存储与target-fence合同；现7876先生成后target的语义不能被事后hard自适应静默替换。

数学正文及合同可作为上述保存算术后继的条件基础。当前未作新图、上界数值、actor部署或科学接受结论。
