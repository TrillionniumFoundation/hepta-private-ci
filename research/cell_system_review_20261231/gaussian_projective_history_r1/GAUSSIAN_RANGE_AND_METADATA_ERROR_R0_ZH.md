# Gaussian 元数据反演的源码级舍入界 R0

## 对象和结论

原源为 hia/gaussian_pairwise_frame.hepta，68,108 B，Git blob 4c21386b491a3f01dbed257f515b604cd71a163c，SHA256 522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4；原提交30df6ff1d77865ac88d18af1960e1534d3cfe036。配套独立静态证明 DYADIC_FLOOR_STATIC_REVIEW_R1.md 的原 blob 是98fcb20fc0330eeecbeda66e60d052038a85b091。

下述结论以原 add64、mul64、gp_div_normal 在涉及的正常数上实现正确 binary64 RNE 为前提。它不是这些 helper 或编译器的形式化验证。

令 u=2^-53，delta=2^-54，epsilon=2^-40，gamma(k)=ku/(1-ku)。2178项原pairwise树深至多12。节点两组先验权重在[2^-20,1]，每个emission字在[2^-11,1-2^-11]。保存的 h 与 hn=RN(1-h) 的精确和 S_h 满足 |S_h-1|<=delta，而非必然精确为1。

若codec接受的pairwise总和在1±epsilon内，保存字的精确总和A满足：
A_low=(1-epsilon)/(1+gamma(12))；
A_high=(1+epsilon)/(1-gamma(12))。

原一步实际normalizer被以下有理式夹住：
c_low=A_low*(1-gamma(2))*(1-delta)*2^-11*(1-u)*(1-gamma(12))；
c_high=A_high*(1+gamma(2))*(1+delta)*(1-2^-11)*(1+u)*(1+gamma(12))。
唯一控制检查2^-12<c_low<=c_high<1。入口t<=63的弱codec floor亦给出最小raw乘积至少2^-968>2^-1022，故正常数误差界没有循环借用结论。

## 正值界与一次编辑

配套R1逐步证明：seed质量至少2^-52，二次幂下界m经两乘一加预测仍至少m，乘emission后至少m*2^-11；除以小于1的normalizer不降低该界。因此真实未迁移状态在0<=t<=64满足：
mu_t>=2^(-52-11t)。

对逐字固定r_i in [1/4,4]的一次编辑，tau_i=RN(mu_i*r_i)，Rhat=pairwise(tau)，nu_i=RN(tau_i/Rhat)：
tau_i>=mu_floor/4，
Rhat<=4*A_high*(1+u)*(1+gamma(12))<8，
nu_i>=2^(-57-11t)。
它高于codec的2^(-64-14t)。真实来源须由原owner核验；任意可解析字节不自动具有真实seed的可达性。Bayesian prior语义另要求同一静态节点的两个隐符号使用相同比率。

归一化后的实际pairwise总和在
[(1-u)*(1-gamma(12))/(1+gamma(12)),
 (1+u)*(1+gamma(12))/(1-gamma(12))]
内，两端严格落入1±epsilon。若只有这一次编辑，此后继续原Observe到总cursor64，仍维持带固定5个指数位损失的归纳界。无界反复编辑未获资格。

## 从当前联合后验恢复末次metadata

“预测”在此专指最后一条保存观测之前的正观测概率，不是下一次未来forecast。t=0 seed单独处理。末次观测、ordered nodes、原联合后验和prior比率均需来源绑定，所有L_y严格为正。

把固定输入binary64字mu、r、L_y、L_1看作精确实数，定义：
tau_i=mu_i*r_i；
M=sum(tau_i)，D=sum(tau_i/L_yi)，J=sum(tau_i*L_1i/L_yi)。

理想随机核下末次条件因子c=M/D，观测前预测q=J/D。该消去只逆最后一次正emission，无须逆转移矩阵。对保存字所定义的exact raw lift，t>=2应使用
D_S=sum(tau_i/(L_yi*S_hi))，
c_raw=M/D_S，q_raw=J/D_S。
t=1预测恒等，取S=1。raw和归一化预测的意义必须由接口明确。

待实现的计算顺序固定：
1. tauhat_i=RN(mu_i*r_i)；
2. Mhat=pairwise(tauhat)；
3. Dhat=pairwise(RN(tauhat_i/L_yi))；
4. Jhat=pairwise(RN(RN(tauhat_i*L_1i)/L_yi))；
5. chat=RN(Mhat/Dhat)，qhat=RN(Jhat/Dhat)。

相对M、D、J的舍入界分别为gamma(13)、gamma(14)、gamma(15)。对a=13的conditional或a=15的pre-observation predictive，最终相对于M/D或J/D的比率在：
lower=(1-u)*(1-gamma(a))/(1+gamma(14))；
upper=(1+u)*(1+gamma(a))/(1-gamma(14))。

相对于exact raw lift，再放宽为[lower/(1+delta),upper/(1-delta)]。唯一有理控制逐个检查max(1-raw_lower,raw_upper-1)<2^-48。正值下界保证这些乘除/求和的正常数范围，无需用经验轨迹代替误差推导。

这是固定输入字的局部计算误差：新模型到r的生成误差、旧历史累积舍入、真实RNE历史可逆性、编译器语义、17584B完整帧编解码及owner采用须分别验收。由保存后验定义的exact lift不能恢复此前全部舍入丢失的bit。

## 唯一有理控制

prove_gaussian_positive_range_r0.py只用Fraction核对上述常数及65个cursor指数关系；不运行HIA、不产生新模型或轨迹。CPU5/6秒、AS128MiB、FSIZE1MiB、内部alarm10秒；GNU timeout15秒、TERM后2秒KILL，Python isolated模式。冻结输入执行前后逐字核对，保存原退出码/stdout/stderr/result；任何失败保留，不原地重跑。

本说明在运行前冻结；实际状态由另存RESULT_R0.json与外层闭合记录表示。新native、模型、编译器、owner和科学样本均为0。

