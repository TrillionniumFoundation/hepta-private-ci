# Policy realization 定理：独立数学与原评分核审阅

## 范围与结论

已全文读取固定 commit 3854ee4ce5738bc983e28686dec41b5cd03c4f95 的 POLICY_REALIZATION_THEORY_ZH.md：10979 B，SHA256 b1129257bd5d071c0f7b075453f36ddaa9673f32ed826c5e7e4c6338840e6221，blob fb7e43cd5caeddd971c2a9d823e283c2700809ef。以下同时对照缓存原整数 Reader、control、clip、selector、graph 与递归备份源码；只有本次一条新增 Git GET。

在固定输入、精确算术、同服务 law 与同费用的前件下，3/2、3、402 tick 界及局部扰动 +2/+4 界成立。同策略保持命题按字面前件成立。发现一个可直接加强的表示障碍，并列出将来应用必须说明的三个接口边界。没有发现使统一严格 margin 构造方向失效的错误。

0 H、0 Python/Rust、0 actor/encoder/head/graph/flow、0拟合、0新数值fixture；没有读取未来 joint96 新图，不能认定240行可实现或不可实现。joint96 后继包保持冻结。

## 1. 原算序、bias 与误差界

english_pair_math.py:95–118 的 head 实际执行四组完整384投影。query=key=0，value=local，同侧bias=0；L1≤3Q 且输入逐坐标≤Q，故 ±8Q clip 不生效，返回恰为该侧一次RNE点积。

english_pair_fit.py:218–232 先将 bias·Q 放入 total，再加入32控制乘积，对整个分子一次RNE；随后加两侧返回、clip到±Q/16，再乘共同正数256×64。论文公式与此算序相符。

bias不能任意移出RNE：RNE(1/2+1)=2，而RNE(1/2)+1=1。稿件正确保留了该边界。Python整数精确；未来native仍须保证全部中间量无溢出或使用原checked arithmetic，不能仅以最终返回成功推出无wrap。

固定已导出整数参数时，三个舍入误差各≤1/2，所以 |S−T|≤3/2，两个动作的差误差≤3。clip内缩3/2且连续差严格>3足以得到整数严格差≥1；严格不等号不能擅改成≥。

对master量化，800个权重贡献
    (||x_L||_1+||x_R||_1+||c||_1)/(2Q)，
唯一控制bias再贡献1/2，三次RNE贡献3/2，故E_i≤400+2=402。两侧bias必须仍严格为0。该界只关于实际表示的master参数与固定原输入，不包含encoder、F32→Q24、训练、law或模型误差。

master L2/坐标、整数L1、control L1与bias门仍须独立核；连续可分不自动保证这些帽内非零margin。402是保守充分构造界，不能当实际表达能力下界。

## 2. 矩形障碍：原架构可加强到任意严格正gap不可能

原§6得到δ≤3，推导本身正确，但对当前分侧舍入架构过松。固定同c/mask的真实四角，定义
    f(L)=RNE(w_aL·L/Q)−RNE(w_bL·L/Q)，
    g(R)=RNE(w_aR·R/Q)−RNE(w_bR·R/Q)，
    k=RNE((u_a·c+b_aQ)/Q)−RNE((u_b·c+b_bQ)/Q)。
舍入后的raw差本身为 D̃(L,R)=f(L)+g(R)+k，因此精确满足
    D̃00+D̃11=D̃01+D̃10。

共同clip单调且1-Lipschitz。若clipped差在对角线≥δ、另外两点≤−δ，δ>0，则raw差分别≥δ和≤−δ。于是等式两侧分别≥2δ和≤−2δ，矛盾。

所以，原文这类真实完整矩形、同controls/mask和严格相反a/b排序，不能利用1–3tick舍入阶梯绕过。可以把§6松界后的讨论替换成上述更强证明。本文没有声称实际240行存在这样的矩形；必须列真实四行、动作约束和key。目标3允许的tie析取也不自动给四个严格方向约束。

这与把整段左右点积合进最后一次RNE的非仿射量化反例不同：当前原核先形成两个各自只依赖L/R的函数，再相加。跨side交互须是明确的新算子，不能凭量化自动得到。

ep11_peer对上述纯符号强化另行确认；该确认不等于新数据或新源码执行审阅。

## 3. 原selector是unique-max-else-3

common_clock_reference.py:330–340与english_pair_reference.py:233–240均在合法最大值唯一时选它，否则返回slot3；3甚至可以不在并列最高集合中。

task_rebuild_values.py的max((lower,−a,a))只是离线从区间表选标签，并不是实际模型tie规则。

原§2“如果runtime使用最小编号”的弱条件作为条件命题正确，但当前runtime并不满足这个前件。例如目标0、C0=C1=1、C2=C3=0满足最小编号弱式，而原runtime返回3。请明确该弱式仅属另一个未采用的selector合同。首轮统一严格一tick条件完全适用当前核，不需要改selector。

## 4. 同策略的风险与NDU保持：字面成立，应用需事件映射

原命题要求所有相关模型返回、服务law、完成与费用不变，所以沿根到叶耦合、再从终端逆向应用相同条件平均与非线性flow的证明成立。无需线性utility。风险和NDU必须取同一个完整策略；可达状态动作一致即可转移其根law，核全240行是更强覆盖。共享key需同一固定参数与selector，不能逐节点另选参数。

新action logits通常不会逐字等于旧数值Q。如果“轨迹”包含全部query words，动作相同不足以推出原始轨迹字节/数值返回相同。应用时须：
- 严格满足原命题“返回不变”的字面前件；或
- 定义仅擦除新query数值/审计标签的图映射，并证明返回完成、当前公开X、选择动作、服务时长、budget/paid/held/P、任务输出、失败、费用及条件law在此映射下相同。

原common_clock_graph.py:193–207把choice标为离线symbolic ticket；234–241的query_return_function记录kind/X，并没有把未执行的真实score当已返回。固定模型logits若只是同一公开X的确定函数，且原X保留，就不新增隐藏信息。但仍必须核后续代码不把这些logits数值当Q/risk/P更新输入。该接合可以证明，当前尚未执行。

尤其不能把收费router/critic换成免费查表、删八Reader/四control，或改变时长/失败law。实际CPU/内存等物理账与模型中固定名义收费须分列。若改变了该服务图语义，需新评估，不能直接引用旧值。

## 5. actor角色需要明确provenance及消费路径

english384_head_export.py:63–72只接受task或八个critic-{action}-{side}角色；固定provenance已有objective_sha256字段。Reader字节格式不会自动使其分数成为calibrated Q。

未来可保持原格式，显式绑定新的action-ranking objective及仅供selector的consumer；若新增actor role字符串，必须有明确schema后继，直接传新字符串当前exporter会拒绝。稿件的角色区分要求正确，但尚未交付actor consumer。这里的八actor组件与本次joint96共享task head不同，不要求扩大当前源包。

## 6. 扰动界与工作计数

每侧输入坐标扰动≤D ticks时，未舍入变化≤||w||_1D/Q，两次RNE误差差≤1。因此两侧合计≤W_aD/Q+2；control不变，公共clip不扩张。两个动作的margin变化≤(W_a+W_b)D/Q+4，因此文中严格大于该界可保持原动作。

前件是扰动后输入仍在原数值域，controls/mask/合法时序不变；不覆盖分布迁移、新信息或服务故障。D=0时+4虽保守但不影响结论。

若恰240行：1920Reader×4×384=2,949,120投影乘法，240×4×32=30,720控制乘法，960最终分数，数量正确。原math单项工作帽可容纳；整体新outer的导出、I/O、H和失败前缀仍需预固定，不能从此表推出实际耗时。

## 最小建议

1. §6以raw-S精确可加证明替代可能暗示1–3tick逃逸的松界讨论。
2. §2明确当前tie→3；保留统一严格gap。
3. §3在应用时给query-logit擦除后的观测/状态同构，或完整满足不变返回前件。
4. 实施时绑定actor-ranking objective与实际consumer，避免把行为头当数值critic。

以上不改joint96参数、数据、原控制器、费用、风险门或预算；独立审阅待与后续实际原件一起持久化。
