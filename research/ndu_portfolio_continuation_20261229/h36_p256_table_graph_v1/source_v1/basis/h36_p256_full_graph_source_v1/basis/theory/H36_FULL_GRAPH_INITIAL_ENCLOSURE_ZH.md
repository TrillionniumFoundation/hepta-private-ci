# H36完整政策图的仿射包络与有界细化

状态：THEORY_AND_INTERFACE_SOURCE_ONLY_PENDING_INDEPENDENT_REVIEW。本文给出从固定续程family走向完整有限图政策上界的实现路线；尚未实现新求解器、执行数值、读取私有owner或分派动作。所有“最优”均针对下述冻结、服务成功条件模型。

## 1. 原对象与新增目标

固定来源为H36 P256 source96包a0fb7a73cc3b3f2bf14faedb8f2163214840c7fa，ROOT接受4ebc694caed409453f5652e1af75daa7f984c26b。原图输入模块6ca71719b39b3af2073897ecc7913aa4adf66eb7验证2478状态、7844服务边、2415个TAIL入口和37层；原four_contract为2a81319695a53f1fccffd69c459e0a35b0b17ed3。原P256算术9342a2ba7e4b160cb9df1cb1219db237bdb73b94，原h/inverse为669b9c31dada89ce116612136a48e3f40387e729，原tree solver为ddcd7f372c5e8a67538e31d65bfdde720f3dc1f1。

既有producer为每个当前合法首步保留一条完整政策及其向外区间，输出conditional_frozen_family_gap。新增目标是同一完整声明图所有政策的上界；原family下界仍可用。旧binary64计划只能提供政策选择，不能充当向外值界。

服务动作使一个progress坐标增加1，未进入TAIL时slot等于progress之和。TAIL不可退出，包含36减实际slot次真实WAIT。已经处于TAIL时不能以较早的sum(progress)重新计算时长。每次服务或WAIT恰占一个时隙，cleanup/close只在终值计一次。

输入原件、质量目标、模型generation、完整费用及可行性保持同一版本。实际owner存在额外约束时，完整声明图可作为真实可行集的上包络提供上界，但图的低界政策须另证实际可行才能作为可执行候选。图中的动作不替代owner准入、pending、费用和确认。

## 2. 原隐式算子的实数包络

固定原IEEE-754参数并按精确有理数解释：
\[
h(u)=(1+\rho)u+\lambda\log\cosh u,\quad g=h^{-1},
\quad \rho=.02,\quad\lambda=.005.
\]
显示小数不替代记录字。原参数满足rho=4lambda>0。令
\[
a_-=1+\rho-\lambda>1,\qquad a_+=1+\rho.
\]
对u≤0，0≤log cosh(u)≤−u，所以a_+u≤h(u)≤a_-u。令u=g(y)，再除以正数，得到
\[
\boxed{y/a_-\le g(y)\le y/a_+\quad(y\le0).} \tag{1}
\]
h在全实数严格递增且两端无界；这里可用其数学逆。原程序的固定域门保持不变。

唯一成功后继的真实方差为0，一槽原NDU为
\[
T_c(v)=g(v-c),\qquad -4\le v\le0,\quad0\le c\le1/32.
\]
从(1)得
\[
(v-c)/a_-\le T_c(v)\le(v-c)/a_+. \tag{2}
\]
这包住原非线性目标；没有把它替换为线性折扣目标。出现随机失败或共同冲击时必须保留其真实风险备份，不能直接令方差为0。

### 原共同域

log cosh4<4，rho=4lambda且lambda>1/256，故
h(−4)<−4−4(rho−lambda)<−4−1/32。因此[−4−c,−c]位于h([−4,0])内，T_c保持[−4,0]。

新入口须逐项核真实terminal ticks和每条fee ticks，再作向外转换并检查整个转换区间。原graph_input只允许较宽fee字段，不能代替这里的c≤1/32。条件不满足时拒绝本入口，不放宽原inverse域门。

a_-、a_+精确落在原P256网格上，RHO/LAMBDA已是点区间。原div可对(2)向外舍入，不需要log、cosh、sqrt或新求根。与[−4,0]相交仅在上述不变域已经证明后合法。

## 3. 真实WAIT后缀的闭式界

固定progress的WAIT费c在整个TAIL内不变。n为真实剩余时隙，终值G∈[−4,0]。对a>1定义
\[
\Phi_n(G,c;a)=a^{-n}G-c\sum_{j=1}^n a^{-j}
=a^{-n}G-c(1-a^{-n})/(a-1).
\]
Phi_0=G。由T_c单调及(2)归纳，
\[
\Phi_n(G,c;a_-)\le T_c^n(G)\le\Phi_n(G,c;a_+). \tag{3}
\]
即使线性低界离开[−4,0]，归纳仍可用(1)在非正实数的数学扩展；程序不在域外调用原inverse。亦可在每轮已证不变域后截取有效界。

实现宜在同一Work内预计算两组n=0,…,36向外区间：
\[
P_0=1,\ S_0=0,\quad P_{n+1}=qP_n,\quad S_{n+1}=q(S_n+1),\quad q=1/a.
\]
于是Phi_n=P_nG−cS_n。两个q用原div求区间，所有mul/add/sub向外舍入；避免近数相减后除以a−1。无需为每个TAIL展开全部inverse调用。

G、c为输入区间时，低界取a_-组整个Phi区间的下端，高界取a_+组整个Phi区间的上端；n=0直接返回G。时钟、费用和终值仍取原记录，表的预计算不表示实际执行了WAIT。

## 4. 全部声明图政策的Bellman界

服务态p有n=36−sum(p)。n=0返回G_p；其余精确最优值满足
\[
V_p^*=\max\{T_{c_{\rm wait}(p)}^n(G_p),\
\max_{a\in A_{\rm service}(p)}g(V_{\operatorname{next}(p,a)}^*-c_a)\}. \tag{4}
\]
服务目录必须恰为原合同验证的完整合法目录，TAIL也必须合法。确定性Markov图的反向归纳取得最大值；历史依赖政策不能超过(4)。

终端上下界取原G区间。按层逆序，对服务动作取
\[
L_{p,a}=\downarrow[(L_{\rm child}-c_a^{hi})/a_-],\qquad
U_{p,a}=\uparrow[(U_{\rm child}-c_a^{lo})/a_+].
\]
TAIL用(3)，各动作可与已证的[−4,0]相交。令
\[
L_p=\max_aL_{p,a},\quad U_p=\max_aU_{p,a},\quad
\pi_p=\operatorname{firstargmax}_aL_{p,a}.
\]
同分按原动作顺序。所选服务动作接孩子的低界政策，TAIL接全部WAIT。由单调性反向归纳，
\[
L_p\le V_p(\pi)\le V_p^*\le U_p,\qquad
V_p^*-V_p(\pi)\le U_p-L_p. \tag{5}
\]
需保存完整政策及子版本；分数标签不是取得政策。共享节点具有同一后继、费用和终值，所以同一DAG反馈政策保持一致。

(5)覆盖全部声明图政策，不保证当前宽度足够小，也不覆盖图外动作、自然模型误差、未建模失败或跨模态语义。实际可行集是图政策的子集时U_p仍有效，低界政策须满足第1节的额外可行性条件。

## 5. 合并原family与有界细化

若原family保留同一目标、同一实际可行集中的完整政策及L_i，可取
\[
L_{\rm best}=\max\{L_p,\max_iL_i\},\qquad
\operatorname{gap}_{\rm full}=U_p-L_{\rm best}.
\]
L_p只有在其政策实际可行时进入可执行低界；最大低界对应的完整政策身份一并保存。图上界不能与不同目标、费用或旧binary64值拼接。

孩子最优值有[L_child,U_child]时，一次原horizon-one solve包住当前动作的最优后继值，并通过接孩子低界政策给出有效低界。返回区间与该动作已有包络相交；每条低界保留可行政策。孩子低界后来提高或改变所选政策时，旧原件保存当时子版本，不静默替换。

有效上界取最小，低界取最大，使节点U不增、L不减；变化沿父边传播。尚未传播只使旧父界较松，不使其无效。已有family低界持续有效。停止于声明gap容忍或同一预算/期限要求；不保证任意容忍在固定预算内达到。

共同g的单调性还给
\[
\max_a g(z_a)=g(\max_a z_a). \tag{6}
\]
这支持每个状态一次inverse的独立实现。原M4 solve仍逐动作backup，未经新源码核验不能声称已经节约。动作依赖profile/步长时不得直接用(6)。n步TAIL宏也不能冒作与服务动作共享的一槽预像。

## 6. 实现、费用和失败边界

新增模块应复用原完整输入验证、原Interval及同一个Work，不创建owner、adapter或模型。保留完整图、两个P/S表、全图动作界和政策、全部细化输入与原返回对象。初始包络只需两个37项表及随N+E线性增长的简单有向运算。

本文尚未提供逐行兑现的逻辑收费表、原件字节帽或CPU实测。原100M Work、绝对期限、字节限制和200000 inverse预留不自动改变；实现前须补齐有限收费和失败保存。所有graph/terminal/fee/type拒绝应先于受其影响的数值调用。已尝试工作不退款，后续节点不新建Work或重置时钟。

末次检查失败时保存临时界、已有政策和原返回对象，但不伪装成成功交付。无当前私有材料时保持未执行。真实采用需版本化controller与原pending/ack/恢复、完整费用；DENY_ALL不因本文自动变成dispatch。

## 7. 与已有研究的关系

output_allocation_envelope_v1的2053f840a833a32eadc561c424ac2fc36d89f193研究配置的参数梯度、约束乘子和学习误差；本文不重复它。既有H36 family证明固定若干续程的值；本稿新增所有声明图政策的初始上下界、取得低界政策与单调细化接口。完整图政策优化仍只是固定生成器和质量目标的子问题，权重更新需要新身份、校准及共同预算的真实质量比较。

尚未闭合：独立数学审阅、逻辑与原件容量合同、实现及普通测试、真实完整图执行、新目标owner采用和自然任务收益。
