# 未知联合转移 law：CE 统计误差与策略损失

解析方法增量，没有新增样本、模型 forward、拟合或质量结果。接续 ndu_profile_bridge_v1、budget_potential_v1 与 proper CE critic；旧有限固定目录不重新标作 iid 数据。

## 1. 要估计的量

固定当前状态s、动作a、encoder/生成器/偏好/observer版本及child。一次真实联合转移保留(r,D,C,S')，构造
\[
X=r+D\widehat V_{\rm child}(S').
\]
global_entropic_discounted_v1 的child另用eta D；recursive_preference_entropic_v1使用真实P'。C、D、生成结果及P'的相关性保留在同一样本。为当前backup估计一维X的law即可，无须先拟合全部联合密度；state充分性、正确条件抽样与child身份仍不可省略。

冻结的物理/失败合同须给出确定支持[a,b]，L=b-a有限；样本最小/最大值不是支持证明。预算、超时与失败逐条记账；预先规定的失败效用要进入样本。删失败或裁剪收益会改变目标。

## 2. 确定性的CDF到CE界

P、Q均支持于[a,b]，且sup_x|F_P-F_Q|<=epsilon，0<=epsilon<=1，则
\[
|\mathrm{CE}_\gamma(P)-\mathrm{CE}_\gamma(Q)|\le {\cal B}_\gamma(L,\epsilon),
\quad {\cal B}_0=L\epsilon,
\]
\[
{\cal B}_\gamma=\gamma^{-1}\log[1+\epsilon(e^{\gamma L}-1)]\quad(\gamma>0).
\]
L=0时为0；0<=B_gamma<=L，gamma趋零时连续到L epsilon。

证明：h(x)=exp(-gamma x)，Stieltjes分部积分及两law总质量相同给
\[
|E_Ph-E_Qh|\le\epsilon\int_a^b|h'(x)|dx
=\epsilon(e^{-\gamma a}-e^{-\gamma b}).
\]
两moment均>=exp(-gamma b)，所以较大与较小之比<=1+epsilon(exp(gamma L)-1)。取log除gamma即得；gamma0对h(x)=x积分。包含原子law，不要求CDF连续。

同一个固定X的同一CDF带对全部gamma同时给此界；但Profile A改变eta会改变child eta D，从而改变X_eta的law。有限risk-grid须将各child版本计入union；连续参数域另需函数类统一界，不能直接沿用单一CDF。

## 3. 有限样本与条件抽样

固定目标law的n个未加权iid样本，经验CDF F_n满足经典DKW–Massart界
\[
\Pr(\|F_n-F\|_\infty>\epsilon)\le2e^{-2n\epsilon^2}.
\]
来源：[P. Massart, Annals of Probability 18(3),1269–1283,1990](https://doi.org/10.1214/aop/1176990746)。使用已有不等式；前节与后续控制映射直接推导，不声称发明DKW。

预先登记J个state/action/child/risk单元，分配alpha_j>0、sum alpha_j<=alpha<1，n_j>=1，取
\[
\epsilon_j=\min\{1,\sqrt{\log(2/\alpha_j)/(2n_j)}\}.
\]
union给至少1-alpha的同时事件：每单元真实/经验CE之差<=B_gamma_j(L_j,epsilon_j)。平方根>=1时用CDF距离天然<=1。不同单元允许共同随机数，但每单元内仍须iid；同一轨迹相邻latent不是独立样本。重要性加权、重采样或w(C,D)须另给有效浓缩界，不能直接套普通经验CDF。

可分层条件抽样：先固定child与既有数据sigma-field，再取得本层条件iid新样本，使用事先固定alpha_j及样本计划；条件概率经全期望与union控制。同批拟合child、选风险/动作集或选停止时点，须另证分割/交叉拟合/自适应统一界。反复查看固定n区间再自行停止不保留原覆盖。

J须覆盖全部声称单元。有限状态可达域可登记；连续latent的有限测试点不覆盖未见state。模型、observer、child更改会改变law，旧区间不能直接沿用。

## 4. 合并拟合、统计与数值误差

真实backup记T_h^a Vhat_(h-1)，经验精确CE记That_h^a Vhat_(h-1)。声称域内若
\[
|\widehat Q_h-\widehat T_h^a\widehat V_{h-1}|\le\kappa_h,\quad
|\widehat T_h^a\widehat V_{h-1}-T_h^a\widehat V_{h-1}|\le s_h,
\]
另计实现误差nu_h，则逐动作残差delta_h<=kappa_h+s_h+nu_h。s_h取该层B_gamma上界。proper convex优化的gradient/ridge界只约束经验优化误差，不能自动给全域kappa_h，不能替代ridge偏差、函数类与law误差。

同一profile、合法集和0<=D<=beta<=1时，Bellman是beta Lipschitz。令Vhat_h=max_a Qhat_h，pi_h取同一head最大化动作。分别对最优值和实际greedy策略后向归纳，每一步使用selected-action残差：
\[
0\le V_H^*-V_H^\pi
\le2\left(\sum_{j=0}^{H-1}\beta^j\delta_{H-j}+\beta^HE_0\right).
\]
在同时事件上成立；E0为共同terminal误差。必须覆盖所有涉及动作及可达child域。只有训练/单点残差时，不得报告全局策略保证。

## 5. 当前动作区间

每个合法动作形成覆盖同一child下真实backup的[L_a,U_a]。不可支配集
\[
{\cal A}_{\rm viable}=\{a:U_a\ge\max_bL_b\}.
\]
仅当L_a>max_(b!=a)U_b时，才严格确定当前backup的唯一最优动作。重叠时用预定合法fallback，或在预先冻结的追加抽样计划内收集信息；不能抹去误差。

所选a的当前backup regret<=max_bU_b-L_a；比较真实最优后续仍须child误差传播。HIA可执行向外量化后的区间比较与预算gate；统计条件、law和量化误差不能由整数类型自动保证。observer和抽样计入费用；区间变窄不自动说明固定NDU或端到端效率提高。

## 6. Potential与负尾

正确potential使当前state每个X~=P(s)+X。真实/经验CE均加P(s)，绝对误差、支持宽度、CDF距离和B_gamma完全不变。指数值域改善不能冒充统计样本复杂度改善。global eta D是目标自身的递推，不允许为缩小区间事后改风险。

P0恒为0；P1以p取-L、以1-p取0。n次全0在P1下概率(1-p)^n，此观察与P0相同，但
\[
\mathrm{CE}_\gamma(P_1)
=-\gamma^{-1}\log[1+p(e^{\gamma L}-1)],\quad \mathrm{CE}_\gamma(P_0)=0.
\]
p=1/n时未见负尾概率趋e^-1，高gamma L仍可能产生很大效用差。相同观察不能排除该law；覆盖两law的方法必须保留不确定性。数值tol=2e-12不能替代统计误差。

等分alpha/J、要求单backup误差0<t<L，本界的充分条件为
\[
n\ge\frac{\log(2J/\alpha)}2
\left[\frac{e^{\gamma L}-1}{e^{\gamma t}-1}\right]^2
\]
（gamma>0）；gamma0为log(2J/alpha)L^2/(2t^2)。这是本界的充分样本数，不是全部结构化生成器的必要复杂度。

## 7. 实现合同与尚需的事实

sampler保存完整joint atom、profile/child/model/observer、独立样本身份、失败和费用；controller先保证物理可行。保留原始X和支持依据，使用稳定CE；分别列经验拟合、统计、数值误差。固定样本数/alpha及状态范围后输出动作区间，保留无法判定与不利结果。

本稿完成统计误差到CE及有限控制传播的解析连接。真实条件抽样、state充分性、外部媒体质量和连续state覆盖仍需实证/证明。旧8图、新8图固定seed目录及确定性oracle均不重新解释为新iid证据。
