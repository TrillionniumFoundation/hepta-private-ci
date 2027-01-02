# 有限方向MM轮询：纸面自核与执行边界

对象：MM_POSITIVE_POLL_STATIONARITY_ZH.md。状态为解析自核，不是一次候选、训练或数值资格运行。

1. 精确松弛分解。
Delta J=G1-G0+A1-A0；
L=l1-u0-Abar0-q。
相减后得到(G1-l1)+(u0-G0)+A1+(Abar0-A0)+q。全部非负。
这里新A1是必须保留的量；只扣旧Abar0能证明下界可靠，却不能省掉新gap来证明误差精度。

2. kappa系数。
基点eta/尺度误差分别c_eta alpha、c_lambda alpha；单位候选位移给新点误差(L_mu+c_eta)alpha、(L_lambda+c_lambda)alpha。
所以B=b[(L_mu+c_eta)^2+delta(L_lambda+c_lambda)^2]/(2m_lambda)，kappa=a+B+e。
e指两完整区间宽之和加有向扣减；点估值绝对误差通常对应两倍宽。没有把同一误差无条件少算一半。

3. 最大化方向的符号。
L-smooth下界为Delta J>=alpha g·d-L_grad alpha²/2。
失败加oracle精度给Delta J<=(tau+kappa)alpha²，故g·d<=(tau+kappa+L_grad/2)alpha。
正生成cosine measure选最大正投影，因此是全梯度上界，不是负梯度或需要BP的更新方向。

4. 无限过程的量词。
必须是无限多个完成迭代；异常/UNKNOWN无限等待不满足。
仅有限次失败会使alpha最终为正常数，tau>0使每次后继成功有统一正增益，与目标上界矛盾。
紧性只在“失败点有聚点”处使用。结论限失败子列；未宣称全参数序列收敛或所有成功点都驻点。
若改用局部常数kappa_k/L_k/mu_k，单有alpha_k->0还不够，必须实际证明
alpha_k(tau+kappa_k+L_k/2)/mu_k ->0。
统一常数和mu_bar>0是正文采用的简单充分条件。

5. 固定profile反例复算。
Y=-1+theta、b=1/4、delta=1、eta=-1/4、lambda=1。
旧Y0=-1，A0=((-3/4)^2)/8=9/128。
G(alpha)-G(0)=alpha-[(alpha-3/4)^2-9/16]/8
=19alpha/16-alpha²/8。
alpha<=1/32时，L+<=19/512-9/128=-17/512<0；L-更小。
真实Delta J+=alpha、grad J=1。因此无限缩步仍停非驻点，严格证出缺少二阶精度前件的后果，不是说原gate错误接受。

6. 量化及尺度域。
原固定S损失上界35/(16S)要求S按alpha^-2增长才能统一保证e_q alpha²。
u64域、lambda<=64、有限FP参数步长、256bit/8192ops等原入口都不能为渐近证明静默放宽。
本文没有修改任一旧入口或宣称旧门已满足新要求。

7. 真实成本。
候选运行成本属于Y时必须在同一目标内。失败试探已付搜索成本若也属于总目标，则状态并非只theta，失败不再保持完整状态；不能直接套正文质量函数的单调性。
完整失败所需全部方向预算、共同law/版本和数值误差需真实准入。未测试、拒绝、无预算或UNKNOWN不补成失败。

8. 当前状态。
只有完整推导、解析反例和后继接口设计。没有构造新的训练owner，没有模型/优化器/HIA/CI调用，没有读取新test、重选权重或改普通refs。
参考旧源只作公式与范围来源：根两级稿9d508c602352efb6c8b352a1e2b1934793b34ef9；固定HIA/MM源码包1adf4fbb625cf4afeaa0363ebce01de2959c51a5；已交完整独审5f8d1cdd222df6193ffe4fd82de0ff12be90183c。
