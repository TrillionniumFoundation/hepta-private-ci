# 新 Gaussian/正核研究接口与范围

当前只有小型纯数学实现；没有把新 profile 接入旧 C0/RunStart，也没有创建 Gaussian 数值采样后端。

## 已实现

- exact_gaussian.Jet：最多8次的准确一元有理多项式；无有限差分。
- gaussian_polynomial：最多二维、空间次数≤8的 Gaussian 多项式矩；协方差可以是精确多项式，用 Wick 递推计算全部系数。它是可积多项式的符号算术，不替代任意网络积分。
- finite_entropy.exact_loss_law：最多8项非负归一有限 law，输入准确正指数损失与 τ；输出准确总矩、倾斜权重及已发表 log 区间。拒绝负权与非正损失。
- gibbs_gap：有限 law 下 τKL(Q||tilt) 的严格 log 区间，零概率正确跳过；违反绝对连续性拒绝。
- price_assembly：由 caller 提供的准确倾斜 Hessian 与梯度外积矩组装 h/2 和 hΣ 两种梯度。它明确不认证这些矩的 Gaussian/完整积分来源，不把输出当固定样本目标的精确梯度。

## 若未来接正式新 profile，必须绑定

1. 条件输入/可见状态和固定 context law；实际 b、C/Σ、h、τ 或原径向 H 的身份。
2. 积分语义是完整 Gaussian、正有限 quadrature 还是固定 Monte Carlo；三者不得共用成功标签。
3. 完整积分及其误差来源，或实际样本/权重/随机种子与全部输出。有限 ratio 后验误差不能凭源码忽略。
4. β、κ、ℓ及费用位置；控制域与资源预算事前固定。新 entropic 改变风险模型；新 inf–sup 正核保持小步 H、但引入额外博弈控制与成本。
5. 对 u 的可验证光滑/增长条件。硬质量只给有界可测时可用点态比较，不能直接用 PSD 弱梯度。
6. 梯度目标是完整期望，还是固定有限样本函数；若使用 Price 公式作为随机估计，需要另说明偏差、方差与归一化。
7. 共同 finite action/费用下的有限递推与导数，只是局部/有限模型合同，不授予共享神经网络全局最优或生产采纳。

## 运行与返回

固定 P01–P08 八案，一次本地子进程，≤60秒、256MiB地址空间、4MiB原始输出。每个请求先落盘，返回和 predicate 列表完整保存；发生异常则保留全部已完成前缀，不调精度或重跑。唯一 log helper 为 Stage471 的 robust_kl.py 原字，64项 atanh、192位向外端点；其它案只使用 Fraction、整数和有理多项式。

原始请求/START/终态/stdout/stderr、源前后、全部返回、归档逐成员SHA/CRC/EOF都在持久 workspace；随后做远端 create-only 镜像。八案是固定案例数，内部多个等式断言不计为额外独立实验。
