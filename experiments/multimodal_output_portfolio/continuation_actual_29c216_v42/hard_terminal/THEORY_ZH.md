# 固定硬终端伴随的边界与可训练的有限输出律

状态：新独立证明与源码；没有执行模型、codec、目标读取、数值核或资格。
原 equal-five、J-priority、NDU-only 三臂的源、步长、费用、目标和接受规则均不改变。
本稿所有“导数”均指明示的实数表达式，不是量化、argmax 或 IEEE 程序的导数。
来源见 SOURCE_MAP_ZH.md 与 metadata/SOURCE_IDENTITIES.json；实际运行状态不由本稿预填。

## 1. 正确的断言范围

把生成器、encoder 和控制器参数合记为 θ。将真实图写成

\[
 V(\theta)=B(K(\theta),G(\theta);\nu),\qquad
 g_{\rm held}=\partial_\theta B(K(\theta),G(\theta_0);\nu)|_{\theta_0}.
\]

G 是完整序列化、解码后得到的硬回报，K 是其余实际状态、控制、事件律和费用字段。
ν 是外部固定的偏好**函数**；固定函数不等于其在变化状态上的数值不变。
“held”只删除 G 的变化路径，不能把非零 g_held 自动解释成生成质量梯度。
也不能由 g_held 缺项推出任何有限权重编辑都不可能改变硬质量。

**命题 1（严格 codec cell）。** 固定有限图、support、预算分支、生成长度和停止分支。
若所有选中字节的 argmax 有严格正间隔、所有数值 round 输入严格远离半整数，且
precodec 图连续，则存在 θ₀ 的邻域，所有 payload 和 G 完全不变。若其余实函数可微且
隐式根分母不为零，g_held 等于该邻域内 V 的真实局部导数。

证明：有限个严格不等式由连续性在共同邻域保持；codec 每一离散输出遂保持。
此时 dG=0，普通链式法则给结论。边界上不能套用此证明；有限步越过边界也不受它保护。
本仓 natural400_media.compose 的文本长度来自原 observation，当前替换窗口不生成 EOS；
不要把其它 codec.emit 的 EOS 分支当作当前 compose 已实现的可变长度模型。

## 2. 当前真实 GC 深度一图中的零路径

下面是可逐行核查的结构命题，不是对尚未返回的实际五列数值作预测。

**命题 2。** 在当前 GC/58b6 的 hard_provider 中，若五个终端 derivative 均为 None，
且原整块费用、active support、duration 与 graph structure 固定，则实表达式的直接
T/I/A/V 八生成参数块、drive、gain 和 flow-duration 的 held 终端路径为零。
共享 encoder 投影 W 的总 held 梯度不必为零。

证明：gh_terminal.hard_provider 返回五个 None；gc_contract.scaled(None,seed)
返回完整 raw/output/state 零种子。gc_active_reverse 的实际五列 raw-flow VJP 遂无非零
终端种子；它回到候选、readout、parent 的量均为零。物理 trace VJP 的 child-state 种子
也为零，所以 drive 路径为零。Stop 同理。当前 critic 的数值输入是 root 的16维 readout、
4维 missing 和2维 budget，不消费 common generated raw/output；kernel 与 C0 的 ψ
消费 root state/encoded，亦不消费生成器输出。owner 身份参与一致性校验，不是数值导数。
因此不存在绕回直接生成参数的另一路。反之，encoder 可改变 root initialization、readout、
critic law、event law、ψ，故其总 held 梯度不必为零。

限定：多步 controller 若真消费先前 generated raw，或费用随生成参数改变，上述零路径
证明不适用；应重新枚举依赖。源码算出的 F64 字仍由实际读回判定，命题不冒充字级测试。

## 3. 三个独立有理反例

取合法 NDU 子模型 κ=A=0、固定费用0，y=G/(1+ρ)。硬函数只是明确的有限阈值例子。

1. ρ=1/20，G(θ)=1{θ≥0}。θ₀=−1/4 的 held 梯度为0，但 θ₁=1/4 使 y 从0升至20/21。
2. 固定偏好映射 ρ(θ)=1/10−θ/20，G(θ)=1{θ<0}。θ₀=−1/4 时 held 梯度为
   G/[20(1+ρ)²]>0；θ₁=1/4 越过硬边界后 y=0，真实值下降。
3. 同一偏好映射，G 在 θ<0 为1/4，在 θ≥0 为3/4。held 梯度仍正，跨界后的真实值却上升。

三例说明缺失硬回报路径影响**证据能力**，不是一个“所有有限改进都不可能”的定理。
例2还区分固定偏好映射与固定偏好数值，不允许以共同训练 ν 自增来充当能力提升。

## 4. CE 的回报路径与概率路径

取固定有限 support、η>0，logits ℓ，p_i=e^{ℓ_i}/Σe^{ℓ_j}，

\[
 C=-\eta^{-1}\log\sum_i p_i e^{-\eta u_i},\qquad
 w_i={p_i e^{-\eta u_i}\over\sum_jp_j e^{-\eta u_j}}.
\]

完整微分为

\[
 dC=\sum_iw_i\,du_i+\sum_i{p_i-w_i\over\eta}\,d\ell_i
       +{E_w[u]-C\over\eta}\,d\eta. \tag{1}
\]

若用条件概率 score 表示，固定 η 时同式为

\[
 dC=E_w[du]+E_p\!\left[{1-e^{-\eta(u-C)}\over\eta}\,d\log p\right]. \tag{2}
\]

证明：先微分 log-sum-exp，再用 d log p_i=dℓ_i−Σp_jdℓ_j；E_p[d log p]=0。
当 η→0 且极限可交换，第二项趋向普通 expected-return advantage；η=4 时不相同。
用 u_i 乘普通 REINFORCE score 会求出另一个目标的梯度。

若保留原 raw log mass，R=−logΣe^{ℓ_i−ηu_i}/η=C−log Z/η，Z=Σe^{ℓ_i}，则

\[
 dR=dC-\eta^{-1}d\log Z+\eta^{-2}\log Z\,d\eta. \tag{3}
\]

raw 的 logit bar 是 −w/η，normalized 的是 (p−w)/η。当前数字消费者 normalized J
与旧 runtime raw-log J 不能被标成相同 IEEE 标量。新文本局部 CE 明确 normalized；
若其余原 raw action/context log words 在所限参数族内固定，raw-mass 差是常数，
此特例只保证相应实数值变化的比较一致，不保证两次 F64 实现逐字相同。

两个 exact hard Fraction 相等时，新库直接用 CE(p,(c,c))=c 的恒等式与精确零 law bar；
不计算 F64 raw-zero 后再clip。相异回报的原 gc_cells 返回若越出共同盒则保留并拒绝。

## 5. 递归权重不是普通路径 REINFORCE

在有限无环计算图中给每个 scalar node v 定义真实反向种子 λ_v=∂V_root/∂V_v。
局部归一 CE 的 law 参数贡献是 λ_v 乘式(1)的第二项；payoff 贡献是 λ_v w_i。
同一参数在多个节点、policy 与 value 两路出现时必须求和。λ_v 由当前完整图计算，
不是抽样频率；反向中将它用作当前点的链式系数，不是再对 λ_v 另求一次导数。

例如同一 law 的两层 CE 可在相同温度和正确条件归一时展开 posterior 的乘积；
但 C0 插在中间时，乘积还含 C0 的非线性 child 敏感度，通常不能压成一个普通 trajectory
return 的 REINFORCE 权重。

固定 p、正 span d=x_+−x_-、a>0，C0 满足

\[
 ay+\kappa y^3=(1-p)u_-+pu_+-A\tanh^2z,\quad z=(u_+-u_-)/d,
\]

令 D=a+3κy²>0、R'(z)=2tanh(z)sech²(z)，则

\[
 y_{u_-}={(1-p)+A R'(z)/d\over D},\quad
 y_{u_+}={p-A R'(z)/d\over D}. \tag{4}
\]

所以局部 law score 在 root 的权重会包含式(4)。共同盒宽 R 下
min(p,1−p)d²≥2AR 是充分非负门；它不是对所有原图自动成立的无条件断言。
若标准化 increment 随 p 变化，d_p 和风险项的链也必须加上；不能只取固定 span 的偏导。
费用在 inverse 外，fee bar 为 −λ，不乘1/D。固定支持但共享 actor/value 时，
全 Jacobian 可有负项，局部正性定理只能用于已满足相应独立/单调条件的比较。

**命题 3（局部到根）。** 固定所有其它参数与外层 law；祖先算子在共同盒中对 child
单调。若每个叶值增加，则 root 弱增加；若一条可达路径的叶增量为正，且该路径所有
ancestor child 灵敏度有严格正下界，则 root 严格增加。
证明：逐层比较；严格结论沿该路径使用平均值积分。不能从一个叶的改进直接推出
共享参数改变所有叶、law、偏好和费用之后的根改进。

## 6. 最小真正可训练的输出律

新 profile 只在每个原 terminal node 的第一个原 missing 文本位置使用两个 ASCII 结果。
在任何新 target body 读取之前，按实际94类 logits 选 top2（同分取较小ASCII），固定其
support。其后不因 trial 或目标重选 support。实际结果由原 compose/serialize/decode/
visible-check/quality 产生；仅将该位置的94类窗口换成明确 one-hot 来强制指定字节。
其它 output 原字保留。它是**新的生成概率律**，不是原 argmax 的梯度或语义等价改名。

新族只训练 T_bias 的 slot0，共94词；T_weight、其它 bias slot、I/A/V、drive、critic、
encoder W、physical、kernel、gain、duration、ν 均固定，原参数盒±4不变。
每节点的两个当前 logits 给 p，实际两个回报为 G_0,G_1，生成风险终端定义为
U=CE_η(p,G)，η=4。五列分别使用真实 joint 和四个真实 gross quality。

**命题 4（本受限族的真实回报路径）。** 若 graph/support 保持、所有非指定窗口输出
在该族内保持，则强制两种字节后的完整 payload 和 G_i 均不随这94个 bias 改变。
因此式(1)的 logit 项是此新有限生成律的完整实数导数，不缺 hard-codec 项。
若 G_1>G_0 且两概率正，w_1<p_1，故增加第二个 logit 的局部导数严格为正。

当前真实源给出不变性理由：T bias slot0 只改对应94窗；固定 readout 的不同 slot 不混合；
root physical/critic/event 不读取该 generated window；active raw-flow 按模态逐点混合。
仍须新端点逐字检验非指定窗口、其它 owner/状态/law/费用，不能把推导当实际比对已完成。
实际 F64 logits 是新端点词，原 text affine VJP 是其明示实表达式的条件导数；
式(4)的隐式 VJP 亦不证明 libm、二分、round 或硬输出程序可微。
数学命题以精确 G 与概率为前提；源码继承的数值 CE/VJP 使用其保留的 payoff/law 词。
概率路径在数学依赖上完整，不等于其数值误差为零或已得到统一 Jacobian 界。

接线：将每列 (p−w)/η 放到该节点两个 text output 坐标，其余 raw/state/output 坐标为0，
由既有 gc_reverse 的同图五列 VJP 回传至 T bias。**不反传 one-hot forcing 操作。**
非训练参数可计算诊断 bar，但 proposal 必须只消费94个允许坐标。
多个叶共享参数时梯度可能冲突或抵消；非零/正增益是结果，不能硬编码通过。

## 7. 固定支持、Monte Carlo 与更广训练的限制

完整两结果枚举给出本有限律的精确 sums。给定正 factors f_i=e^{-ηG_i}，
用有限样本 Σf_i score_i/Σf_i 的自归一比值通常有偏；不能称无偏 LR。
如果 log normalizer 与正确 payoff/law 已独立精确已知，则单独 score 期望的抽样性质
另按式(2)审计。support 参数化、top-k 切换、停止/可见性变化都需新分支/边界处理。

把本族扩大到 encoder、T_weight 或 numeric generator 后，另一些实际 G_i 会改变；
式(1)中 Σw_i dG_i 重新出现，硬阈值仍不可微。本两结果律没有解决全 foundation
encoder 训练；原实际 R 只覆盖 fixed towers 的共享投影 W。可扩大随机输出支持，
但必须给出可归一概率、实际完整回报和预算，不能将一次 teacher/target 评分放入在线输入。

## 8. 控制充分性与同信息限制

有限预算模型的状态 S(h) 若要支持同目标 Bellman 控制，至少须满足：同 S 的历史具有
相同可行动作/预算/停止、费用与偏好，且给定每个动作的下一 S 与回报的联合条件律相同。
此条件下对剩余步数归纳，存在只依赖 S 的最优策略；反之，400state 或22feature的维数
本身不构成充分性证明。encoder 从公开观测产生初态，不会凭空提供未知 target 信息。

反例：两历史有相同部署信息，却分别有两动作表(1,0)、(0,1)。同 owner、support、
features **和相同 inverse_temperature** 产生同一 p。两行均值至少一行≤1/2；
负指数 CE≤均值，因此至少一行相对各自确定最优的 regret≥1/2。
新的 raw/预算输入可解除某些可见混淆，却不能自动消除 target-belief 的不可辨识性。

## 9. 从期待值到真实生成轨迹仍有条件

当前 gc_forward 全枚举每行8 children，每 child16 physical ticks；N2共256ticks。
root common 四块先实际运行。C0 reference h=1、physical16·DT、flow duration=1
在源中明确为三种不同 clock，不能未经校准等同。原 mm4_fees 的固定 PRICE=1/2000、
四 modal units=1、critic=1，是冻结规范 tariff，不是测量运行成本；
deployment_sampling_implemented=false。离线全部枚举账与所选路径 tariff 必须分账。

要声称期待目标等于可部署路径的递归效用，新增 sampler 必须逐项匹配：

* 每个选择仅消费当时可见信息；actor law、conditional event law、输出 law 都正确归一。
* branch 的 sign/noise draw、16ticks 的实际转移、cache/raw/output carry 与被评分子图同律；
  自适应退出/失败/预算耗尽若发生，必须在模型与完整记录中使用同一分支规则。
* 明示 physical、C0、flow 与部署 clock 的映射；无法匹配时只称离散 decision profile。
* common sunk cost、一次 selected whole-block cost、输出采样与序列化新开销分别预定；
  不能按概率/gain 减少已经全枚举的实际工作，也不能在 inverse 两侧重复收费。
* target 只作部署外评价；不能用已枚举全部硬回报的 oracle 当在线策略已实现。

因此只 sample soft_policy 不足以闭合整套推理。新局部输出律也不自动补齐其余 sampler。

## 10. 原目标与可选约束

外部偏好 ν 合法表达用户风险/成本时，J上升而某H下降可能是合理取舍，不单独反驳NDU。
原硬 joint=(mean(q)+min(q))/2。q^A=(3/5,3/5,3/5,3/5) 给3/5；
q^B=(9/10,1/2,9/10,9/10) 给13/20，但 I质量下降。全局J与逐项H-floor的规范要求不同。
本新族以全局J为主要目标，四H全部报告；任何floor臂需另预声明，不能看结果后添加。

## 11. 此包的实际出口

source/text_law_bridge.py 是可调用的 GC terminal/codec 边界库，明确需要新的36bundle/
144payload封存及来源准入；不能借旧18/72 gate。source/law_algebra.py 与
source/law_qualification.py 给六组有限有理反例/恒等式；它们不调用 model、codec、native。
source/bias_proposal.py 实际复用原完整11块 proposal，只允许94个首槽bias改变；
全图/target/normal来源准入与两个新硬端点不由这个小函数替代。
本文和源码尚未运行。PROTOCOL_ZH.md 固定算术资格与后续唯一两端点实验的前置输入、
收费、矩阵和失败语义；缺完整 outer/resource admission 时不得启动生成实验。
