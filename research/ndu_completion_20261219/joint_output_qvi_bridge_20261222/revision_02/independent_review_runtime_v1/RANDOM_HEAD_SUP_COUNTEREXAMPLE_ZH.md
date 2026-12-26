# 随机 head：两个独立 supremum 的反例

独立数学复核；候选、模型、exp/log 库函数、H、宿主和 ref 操作均为 0。以下 log 2 只定义一个精确正实数参数。

被审前身：HJB_QVI_BRIDGE_ZH.md，blob 55f1ee4a2d25370bca770aa3e434fd7254d1a4d6，34183 B，SHA256 d07b28ff18626f7c82d6a1fa16e53466f419a4bea1a31a31c3cc49d42dc6dd7e，第251–253行。一般(17a)及明确路径 sum(d_e)<=T 的(18)不受本反例影响。

## 固定 profile

T=1，L_eff=0，无显式J，真实terminal=0，epsilon=1。Poisson强度lambda=4 log 2；A={N_(1/4)>=1}，P(A)=P(A^c)=1/2。停止时刻sigma在A上为1/4，在A^c上为3/4。

driver f(u)=lambda max(-u,0)=sup_{gamma in [-1,0]} lambda gamma u。它Lipschitz，满足原跳比较门，且y斜率0。正伴随改变强度到lambda(1+gamma)，范围[0,lambda]。

gamma=-1直到1/4、之后为0时，Gamma_sigma在A上为0、在A^c上为2，非负且均值1。gamma=0时Gamma恒为1。

## 两个 supremum

真实停止算子B满足：

B(sigma)=sup_Gamma E[Gamma_sigma sigma]=3/4，
B(1-sigma)=sup_Gamma E[Gamma_sigma(1-sigma)]=1/2。

第一式由gamma=-1达到；第二式偏好早期事件，允许强度最大lambda，由gamma=0达到。故B(sigma)+B(1-sigma)=5/4，而B(1)=1。两个sup用了不同Gamma。

## 旧标量门不能给T epsilon

令真实continuation为0，数值child误差为e_child=1-sigma；这是剩余时间中的单位局部误差率，terminal误差0。定义单调head近似Bhat(x)=B(x)+3/4，其sup稳定常数仍为1，整盒局部误差eta_B=3/4。

它满足被审旧条件：
eta_B <= sup_Gamma E[integral_0^sigma Gamma_s epsilon ds]=3/4。
期望积分等于对应改变测度后的期望sigma；有限停止和有界系数保证该恒等式。

但根误差：
Bhat(e_child)-B(0)=1/2+3/4=5/4 > T epsilon=1。

每条实际路径sigma+(1-sigma)=1；问题不是路径超时，而是把两个独立sup当作同一次联合运输。

## 必要收紧

随机时长替代条件需要联合表示／联合支配：
|B(xi)-Bhat(xihat)| <= sup_Gamma E[
  Gamma_sigma |xi-xihat| + integral_t^sigma Gamma_s epsilon ds | F_t]，
两个项在同一Gamma内。该条件可由同一driver的逐时有界扰动及原线性化伴随式获得；两个独立标量不等式不足。

随后才可用真实child时刻及正时间加权包络推出总T epsilon。没有联合条件时，只用一般(17a)或真正可加路径d_e的(18)。

作者已接受此定位并承诺最小修订；最终关闭状态以独立读回新正文和合同为准，不能凭此承诺预填。
