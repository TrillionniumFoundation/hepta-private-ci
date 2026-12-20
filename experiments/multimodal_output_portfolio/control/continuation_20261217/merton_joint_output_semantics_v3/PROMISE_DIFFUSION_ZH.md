### 4.5 固定承诺扩散下的交叉项

第4.2节的等式承诺允许研究一个明确的连续模型：假设实际滤过具有所需 Brownian 表示，所选质量承诺是有界真鞅且有
\(dK=\Xi\,dW\)。这里 \(K\in[0,1]^M\)，\(\Xi\in\mathbb R^{M\times r}\)，z与K使用同一个 r 维 Brownian 噪声，\(S\in\mathbb R^{d\times r}\)。这些是附加模型条件；有限树等价性本身不证明一般质量过程具有纯 Brownian 表示。

令 \(V=V(t,z,B,K)\) 足够光滑，在一个给定状态固定承诺扩散控制 \(\Xi\)。联合二次变差给
\[
\Gamma(V)=\|V_zS^\top\pi+\Xi^\top\nabla_KV\|^2.
\]
二阶生成器相应为
\[
\tfrac12V_{zz}\pi^\top\Sigma\pi+
\pi^\top S\Xi^\top\nabla_KV_z+
\tfrac12\operatorname{tr}(\Xi\Xi^\top D^2_{KK}V).
\]
代入与第4.4节相同的阶段收益和确定性预算成本，π的 Hamiltonian 系数变成
\[
b_{\rm eff}^{K}=V_z\mu-\ell-V_Bd+
S\Xi^\top\big(\nabla_KV_z-2\alpha V_z\nabla_KV\big),
\qquad
M_{\rm eff}=Q+V_BC+(2\alpha V_z^2-V_{zz})\Sigma.
\]
因此在固定 \(\Xi\)、独立给定的非空闭凸π可行域、\(M_{\rm eff}\succ0\) 下，第4.4节的完成平方与投影结论仍成立，改用 \(b_{\rm eff}^{K}\)。不含π的承诺项为
\(\tfrac12\operatorname{tr}(\Xi\Xi^\top D^2_{KK}V)-\alpha\|\Xi^\top\nabla_KV\|^2\)。

若同时优化 \(\Xi\)，上述“不含π”项会参与联合优化，交叉项也不能删去；必须给出满足单位盒、终端承诺和真实信息限制的联合可行控制域。不能任意裁剪 K：裁剪通常改变鞅性质及生成器。在纯连续鞅模型中，某分量到达0或1后必须保持该边界值，扩散选择须与之相容。存在 emission/reset 或质量观察跳跃时，还需加入相应的承诺跳跃、联合生成器和风险项。

这完成了固定 \(\Xi\) 子问题的系数推导；一般增广随机目标问题仍需要自身的可行域、边界、比较原理与近似收敛分析。
