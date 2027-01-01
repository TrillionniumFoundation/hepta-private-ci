# 固定 NDU profile：输出组合目标与隐式价值的精确连接

## 原实现

实际训练源 training_law.py 固定 delta=1、rho=0.02、lambda=0.005、beta=0.1、rate=0。training_implicit_ndu.py 的根方程为
\[
H(U)=F(Y),\quad H(u)=c\,u+\ell\log\cosh u,\quad
F(Y)=E[Y]-\beta(\sqrt{1+\operatorname{Var}(Y)}-1).
\]
其中 c 使用源代码先计算的 binary64 常数 1.0+0.02 的精确实数解释，ell 使用 binary64 的 0.005。原报告 denominator 是 H'(U)，不是把 F 除以该数即可得到 U；它出现在隐式微分中。

## 等价性与误差

令 m=c-ell>0，M=c+ell。任意实数 u 均有
\[
m\le H'(u)=c+\ell\tanh u\le M,\qquad
H''(u)=\ell\operatorname{sech}^2u\ge0.
\]
H 是从实数到实数的严格递增双射，逆函数递增且凹。固定相同 profile 的任意可行策略集合满足
\[
\arg\max_\pi H^{-1}(F_\pi)=\arg\max_\pi F_\pi.
\]
因此当前两输出求解器用 F 的精确导数二分，得到同一个隐式 NDU 最优组合权重；若 F(w) 凹，U(w) 也凹。该连接不要求再求一次超越函数的精确根。

若已知 F 的最优性误差不超过 e，则
\[
0\le U^\star-U(\widehat w)\le e/m.
\]
若相对比较策略的 F 改善下界 L>=0，则
\[
U_{\rm new}-U_{\rm old}\ge L/M.
\]
L<0 时，安全下界改用 L/m。原机器报告的 U 是浮点求根结果；上述不等式针对固定 profile 的数学函数，而原 residual 诊断不自动成为向外舍入的 U 区间。

## 费用位置与适用范围

若确定的额外执行费用以相同收益单位计入原 rate 或终值均值，则先比较 F_new-F_old-cost，再应用 H 的单调变换。不能在没有单位与模型约定时，直接把秒数、MAC 数或货币金额从 U 减去。

profile 必须对全部候选保持相同。若同时改变 c、ell、delta 或收益定义，F 的排序不再自动等于 U 的排序。例如 ell=0 时，F0=-1,c0=2 给 U0=-1/2；F1=-9/10,c1=11/10 给 U1=-9/11，虽然 F1>F0，隐式价值反而下降。该解析反例不使用实际训练结果选参。

本证明闭合当前固定 profile 的数学连接。真实物理费用、部署分布及按动作改变的动态 profile，仍需要相应控制状态、统一终值目标和单独的验证。

## 已有实际落点

实际唯一更新的训练见证支持 F 改善下界 0.0016402920946691996；重居中辅助均值、保持原辅助尺度后，下界提高到 0.0016404190543514191。两者都是保存 binary64 终值的精确有理计算后供阅读的十进制显示。

实际四路由开发实验用 validation 选定 image=final、speech=initial，再固定评价 test。相对全旧分支，test 的 F 改善下界为 0.002804388281355515，对应固定 profile 数学 U 改善下界至少 0.0027359885671761125。这里只比较已保存的分支预测，没有新增模型前向，也没有宣称新盲测、物理净收益或同时多模态语义生成已经完成。

来源定位：training_implicit_ndu.py 为 6473 B / b74950b89cdd5c33861a2c9a80058d53cc1acd85b141270022c54376c145aa7f；training_law.py 为 5339 B / ee7afe662a652da78a572a2f752867a5b3e1c7cf82e86c9a978aa596baefe45f。两份原字均在已发布的 context_one_update/ORIGINAL_TRANSPORT_SOURCE.complete.json 内。
