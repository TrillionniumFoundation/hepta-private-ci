# 85 参数 policy-only 更新接口：原 held-clock 环境与外部评分

## 1. 本次交付与已验证范围

候选源为 `policy_only_step.py` 与 `held_clock_features.py`。当前仅完成源码静读和 Git 对象冻结，尚未 AST/import/运行训练；这不是自然质量结果。原 147 参数 actor 固定于 `39a098712a83959c9484a92588299a60b7d1aa37`，affine partition utility 固定于 `a30362c156377ba8538e813210a15735d5bf9fc8`。两份旧源不改。

首个接合明确沿用原 held-clock count/gap rollout：每段观察 `(N_h,U_h)`，不将决策时点改成首次命中。已经通过独立窄门的 fixed-h first-hit score 是另一条动力学训练接口；它不替换本页的环境或旧证据。

四个 frozen sigmoid head 在本页只作四维输出特征。内部 `quality=0.55 mean+0.45 product` 被丢弃，不参与训练回报。外部 scorer 接收输出与调用者已有的固定 target；不得把 target 交给 actor。四维特征不是自然 text/audio/image/video 的生成结果，名字不能充当模态证据。

## 2. 冻结集合与共同 history

保留 147 维布局：
\[
\phi=\theta[42:127]\in\mathbb R^{85},\quad
\psi=(\theta[:42],\theta[127:])\in\mathbb R^{62}.
\]
源代码只给 \(\phi\) 建 leaf；\(\psi\) 克隆后拼回原布局。一次更新前后逐元素核 incumbent 与冻结坐标不变，候选单独返回。没有全参数 optimizer 或隐式更新。

给定完整观察 history \(H_k\) 及所选 action，encoded、barrier、gap、drift、sigma 和 duration 由固定 \(\psi,H_k\) 决定。因此
\[
\partial_\phi\log q_\psi(O_k\mid H_k,a_k)=0.
\]
duration 仍可随 \(\psi\)、voltage 和 history 改变；这里的零是条件于 history 对 \(\phi\) 的导数，不是其无条件分布不变。此前动作改变 history 分布的效应已由此前 policy scores 计入。

collector 保留实际每次 selected policy log probability、完整 state/event/ledger、budget 和 physical control time。原 16 维 policy features 仍使用剩余预算与 refinement index；不新增 time 特征或重写策略类。本页目标的折扣按固定 refinement index，物理时间不是实测 wall time，也没有新加 elapsed-time deadline。若目标改成时间相关费用/折扣，需要另定 state/特征和路径导数合同。

## 3. 固定目标与一次可执行更新

本页仅处理已声明的 cash-additive terminal entropic NDU 子类。固定环境、外部质量 \(Q\in[0,1]\)、费用、风险 \(\eta\)、中心 \(c\)、prompt 目标和可行支持。对完整实际轨迹，
\[
R=\gamma^\tau Q-\mathrm{discounted\_cost},\qquad
u_\eta(R)=-\operatorname{expm1}[-\eta(R-c)]/\eta .
\]
\(\eta=0\) 单列 \(u_0=R-c\)。相同固定 root 的总体 \(J=E[u_\eta(R)]\) 与 CE 同 argmax；\(J\) 的数值不是 CE。

共同观察坐标下，\(R\) 无 \(\phi\) 直接路径导数。固定支持、可交换微分及可积性成立时，
\[
\nabla_\phi J
 =E\!\left[u_\eta(R)\sum_{\text{实际 policy 调用 }k}
             \nabla_\phi\log\pi_\phi(a_k\mid H_k)\right]. \tag{1}
\]
物理 score 不加入，离散 action 不求路径导数。只有 policy 真正执行才有该项；抽到 STOP 的 policy log 计一次，forced terminal 没有虚构 STOP 因子。

接口按以下顺序执行：冻结本次 \(\phi_0,\psi\) → `collect(full_theta)` fresh on-policy rollout → `score(emissions,targets)` → 由费用重算 \(R\) → 在 \(\phi_0\) 处一次 LR 梯度 → 一次预声明 SGD ascent 候选。它返回原件/候选、每个 prompt 的 sample utility、外部 Q、净回报、梯度与完整 histories；`accepted=False` 固定返回。接受/回滚必须另用 fresh evaluation，不能凭训练 loss 自动接受。

`entropic_partition_utility` 的 degree-one law VJP 正好给式 (1)，这里 reward 已 detached；不另造物理 score 或另算一份 action score。没有合法政策调用时仍连上一条数学上恒零的 \(\phi\) 图，因此合法返回 85 维零梯度。非零调用却丢失 log-probability 图时拒绝。

数学无偏性是针对声明的理想条件 law。F64 categorical/bridge、exponential utility 与 autograd 的实际数值误差不因使用该接口而获得统一零偏差界；tiny-eta/溢出等仍沿用已冻结 utility 的拒绝合同，不静默换成 mean。

## 4. 三种 prompt 目标

- `fixed_prompt`：恰一个 prompt，完整条件轨迹独立采样。
- `joint_root`：共同全局 \(c,\eta\) 下的声明 prompt 混合；对逐 prompt utility 加权。若 prompts 是 fresh IID，则 prompt 才是跨组随机单元；组内 replicas 共享 prompt，不能无证按全部行数声称 prompt 泛化样本量。
- `average_conditional_ce`：\(\sum_x w_x CE_\eta(R\mid x)\)。\(\eta>0\) 时需
\[
G_x=\nabla J_x,\quad Z_{c,x}=E[e^{-\eta(R-c)}\mid x],\qquad
\nabla\sum_x w_x CE_x=\sum_x w_x G_x/Z_{c,x}. \tag{2}
\]

源在第三种模式使用调用者预先冻结、独立于当前 actor batch 的正 \(\widehat Z_x\)，并明确将其标为 inverse-normalizer 近似；给出的 forward \(\sum w_x\widehat J_x/\widehat Z_x\) 不是 CE 估计器。normalizer 不参与此次求导。独立性消除同批协方差，不能消除 \(E[1/\widehat Z]\neq1/Z\) 的偏差；无偏 Z 也不等于无偏 inverse。

若对所用 prompt 有 \(Z_x,\widehat Z_x\ge z_->0\)、\(|\widehat Z_x-Z_x|\le\epsilon_x\)，则条件于独立 normalizer，
\[
\left\|\sum_xw_x G_x/\widehat Z_x-\sum_xw_xG_x/Z_x\right\|
 \le \sum_x w_x\,\epsilon_x\|G_x\|/z_-^2. \tag{3}
\]
它需要真实误差/矩证据，接口没有默认 \(\epsilon_x=0\)。\(\eta=0\) 时三种目标在相同 prompt 权重下均为 mean reward，无 normalizer。

可另用已入仓的 root polynomial/distinct-index 方法求近似 conditional CE，但这不是本次最小实现。也不把本页 LR 更新改名为任意非线性 recursive NDU 的梯度。

## 5. continuation critic 可选接口

首轮式 (1) 不需要 critic。若以后使用 risk-matched continuation critic，令当前 action 采样前已支付的 root-unit reward 为 \(R_{\rm past}\)（含实际已付 policy fee），并定义
\(R=R_{\rm past}+\gamma^kR_{{\rm future},k}\)、
\(\eta_k=\eta_0\gamma^k\)、
\(K_k(H,a)=E[e^{-\eta_kR_{{\rm future},k}}\mid H,a]\)。
则
\[
\nabla J_{\eta_0}
 =-\eta_0^{-1}E\sum_k e^{-\eta_0R_{\rm past}}
       [K_k(H_k,a_k)-b_k(H_k)]\nabla\log\pi_\phi(a_k\mid H_k). \tag{4}
\]
\(b_k\) 对当前 action 条件独立；critic 应冻结、交叉拟合或另证其偏差。target、未观察未来、同批 action-dependent baseline 不能无证移进这个式子。初始化费与 STOP/emission 时点必须和式 (1) 的完整 return 相同。

## 6. 实际调用成本与 STOP

collector 从原 `fee_schedule` 和实际 trace 重组：
\[
C=f_{\rm init}+\sum_{\text{实际 decision }k}\gamma^k
  (f_{\rm policy}+1_{\rm refine}f_{a_k})
  +\gamma^\tau f_{\rm decoder}.
\]
初始先付 init 并预留 decoder；可决策时实际 policy 调用收费，即使它选择 STOP。H/预算 forced terminal 不调用、不收费；最后 emission 只付一次。独立 `static_stop` bypass 不调用 policy，因此没有 policy fee/score。ledger 支持源自固定整数 cost、H 与已观察 action，给定 history 对 \(\phi\) 不变。

此 collector 使用旧四-feature decoder，原内部 quality 的额外计算也确实仍由未改 actor 执行。声明的 logical work 不等于实测 CPU/GPU 时间/FLOPs；batch 共用 encoder 等真实调用计数单独保留。若换真实 MUNI renderer，必须在原预算 reserve/费用里容纳实际额外工作并重新准入，不能把新 renderer 免费接到旧账本。

## 7. 回调与文件身份的实际边界

`collect` 不接收 target；`score` 只收 detached emissions 与 targets，在 no-grad 中执行。代码验证 shape、有限值、Q 范围、成本、声明的 behavior theta 以及轨迹字段；它不能证明任意 Python callback 未通过闭包读 target、没有选样或用了正确 RNG。必须冻结来源、数据 split、采样器、scorer 及其真实调用日志。常量 blob 标识不是自动源码身份认证。

`histories` 的完整记录与 `batch_id` 只留证，不构成独立性证明；不能把旧 replay 标为 fresh rollout。未经 importance 修正不得对该批数据反复更新。新候选须与原 policy 和按实际成本执行的 static STOP 在新数据上比较；一次阴性或置信区间未能判定同样保留。

当前自然资产/标签/完整训练 bank 的阻断不因这两个模块消失。配套 `ONE_ROUND_PLAN_ZH.md` 给出的四-feature teacher 方案只用于验证真实采样→外部 target→policy 更新→fresh 比较这一训练闭环，不宣称自然模态质量或一般 NDU 全局最优。
