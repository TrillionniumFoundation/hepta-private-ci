# 规范化字值 law 的严格误差界

## 1. 固定数值语义

本验证不运行原浮点科学程序。每个有限 binary64 输入先通过 big-endian 16 位 hex word 解码成精确 Fraction，保持该字值代表的实数。已保存 risk 表是固定正有理数 r_b；它没有在验证中重新拟合或替换。外部函数是 `H(q)=-log(sum(q_b*r_b))/4`。

保存概率数组 a 的严格 law 定义为 `q_b=a_b/S`，`S=sum a_b`，所有和与除法均为精确有理运算。检查 a_b>0、S>0 与 sum(q)=1。旧 q 与 target product_q 都采用此规范化。target 名称表明其来源，不把舍入后的数组误报为严格 product 族。

投影的四个 sigmoid logits 由保存生成头系数和保存三维 features 的精确实数 affine 表达式定义。其四个 Bernoulli 的乘积严格非负且总和为 1；数值区间可由于依赖包围而宽于 1，这不改变解析上的规范化恒等式。另计算旧共享头同一实数表达式作为第二条基线，分开报告。

action logits 由旧 controller 系数与保存 root features 计算，五项 action law 是精确归一化 exponential；context law 为等权二原子。未从 action value 反推 policy。C0 raw weights 用精确和规范化。fees 采用原科学代码 float(Fraction) 的字值，并保留原位置。

由此，严格结果不是整个原 IEEE 执行图的数值误差，也不把保存风险字值当作原硬质量 score 经理想 exp 的无误差值。本 profile 在执行前已明确固定这些风险字值；原硬评分/exp 的误差和 encoder 上游均在本验证范围之外。

## 2. 每个终端的总变差下界

对上述已规范化 target law q_star 和投影 law q_hat，记 `TV=0.5*sum(abs(q_star-q_hat))`、`M_star=sum(q_star*r)`。由于两者严格总和为 1：

`M_hat <= M_star+(r_max-r_min)*TV`。

因此 `H_hat >= H_star-log(1+(r_max-r_min)*TV/M_star)/4`。脚本将右侧定义为 TV_lower_envelope。绝对值、正除法、加法和 log 均作向外区间包围；没有用中心值替代下端点。

额外保留规范化 target 与“保存边缘 p 字值的精确 product law”的精确 TV。这是解释不同概率表示的量，而不是把规范化数组暗中替换成另一个采样器。

## 3. C0 共同盒与整图比较

两原子 C0 满足 `(1+rho)y+kappa*y^3 = q*v_minus+p*v_plus-A*tanh((v_plus-v_minus)/d)^2`。子值偏导的分母 D=1+rho+3*kappa*y² 正，两个分子分别是 `q+2*A*tanh(Z)*sech²(Z)/d` 和 `p-2*A*tanh(Z)*sech²(Z)/d`。

共同盒 [-7/20,1] 的宽 L=27/20。固定 law 满足精确 Fraction 条件 `min(q,p)*d²-2*A*L>0` 及 rho,kappa,A>=0，故两个子值偏导在整个盒内为正。每次 strict_c0 调用重新检查这一条件及上下端点子值在盒内。

对区间子值，以全部下端点作 strict_c0.forward 得到根下界，以全部上端点作 forward 得到根上界。该包围依赖整个盒的单调性，而不是中心导数。action/context CE 用严格 exp/log 区间计算其规范化表达式；固定费用只作平移。

逐节点归纳得 `F(projected)>=F(TV_lower_envelope)`。本次将下包络根的下端点分别减去两种基线根的上端点，结果均严格为正。所有节点和具体根值保留，没有只报告最后一个正数。

## 4. 严格算术来源

基础算术使用 exact Fraction。非点区间固定向外投影到 2^-192 网格，点有理数保持精确。乘法取四角点，分母跨零则拒绝；绝对值跨零时下界取 0。

exp_point 将非负参数缩放至 [0,1/2]，计算固定 64 项 Taylor 和，用下一项及几何尾界包围余项，然后逐次向外平方。负参数取正区间倒数。log_point 将正数缩放至 [1,2)，用 `2*atanh((y-1)/(y+1))` 的固定 64 项级数和正尾界，再合并整数倍 log(2)。不调用浮点 exp/log。

strict_c0 用严格 exp 构造 tanh² 风险区间，结合共同盒给出的 score 范围，对上下 score 各作固定 192 次有理二分。最终多项式不等式、根区间、宽度及 exp API 输入/返回全部保留。参考函数已有返回字段原样保存；本报告只称为严格区间验证。

本轮直接复用 SHA c5bdcc79… 的 action_ce_intervals.py、f0eb790d… 的 strict_c0.py、55847cf8… 的 rational_intervals.py。run_once.py 只建立明确的概率律、边界包围和记录机制，不改变参考算法、容差或精度。

## 5. 完成状态与边界

五张图一次通过；80 次 C0 点调用是 5×8 个逻辑节点的上下端点。候选根约 0.8202774218358015，TV 下包络约 0.8202537136125703，两种基线均约 0.8202384452579123。严格有理差区间见 RESULT.json 和 README 的向外十进制展示。

这把此前普通 binary64 的 TV 正下界示例推进为本固定字值 profile 的严格结论。它不证明共享投影普遍提高每个终端；此前十二个终端低于 target、一个低于原终端的负结果继续保留，过松的统一 sup/logit/weighted-residual 界也未被删除。新采样器、训练 rollout、验证和部署费用尚未作真实硬件标定。

可采用的接口是固定 law/目标/费用，先取得终端误差下界、传播到根，再以候选根下界与旧根上界比较。若 encoder、event law、utility 系数或 action policy 发生改变，必须针对新的实际图重新建立范围，不能沿用本固定图结论。
