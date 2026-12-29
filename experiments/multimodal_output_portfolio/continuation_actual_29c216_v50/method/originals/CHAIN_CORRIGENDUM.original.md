# C5 的切口与上游 DAG：避免同一路径计入两次

本附注保留已经冻结的 `post_attribution_method_v1/METHOD_ZH.md`（23,761 B / SHA256 `6e486ebf04a30f7bd3d78e917bec1837706294d7fc79d916099d04b464623755`）及其全部来源。没有修改任何实验或候选源码，没有运行函数，也没有读取实际 A/B/C。

## 必须限定的链式口径

原 C5 同时列出 t、ℓ、w、x、ν、c 的微分和初态项。如果将前面每个微分都理解成已包含初态传播的全参数微分，再把完整反向得到的初态 bar 加一次，就会重复计入同一路径。完整链式表达必须分为以下两个层次，不能混用。

**NDU 标量子图的切口：** 将 t、ℓ、w、x、ν、c 当作其独立输入，则

\[
dJ=\sum_l\bar t_l\,dt_l+\sum_n\bar\ell_n\,d\ell_n+
\sum_n(\bar w_n\,dw_n+\bar x_n\,dx_n+
\bar\nu_n\,d\nu_n+\bar c_n\,dc_n).
\]

这一步没有再加一个已经通过这些切口进入的完整初态项。

**实际生成 DAG：** 令每条运算为 zv=fv(zparents,θ)，用上面的切口 bars 作 seeds，逐边反传 λv。完整参数梯度为

\[
\nabla_\theta J=(\partial_\theta z_{\rm init})^T\lambda_{\rm init}
+\sum_{v\ne {\rm init}}
\left(\left.\partial_\theta f_v\right|_{z_{\rm parents}\;\rm fixed}\right)^T\lambda_v.
\]

每个局部参数偏导都固定该运算的父输入；父状态/carry/readout 路径只通过逐边 adjoint 返回一次。物理 transition、费用函数和输出 law 的显式参数路径在相应 fv 中保留。共享 θ 在 encoder、actor、generator 或多条边出现时，求和的是这些不同局部参数边的贡献。

当前 `gc_reverse` 的实现映射继续保持：state-dependent ψ 已在 native full_state bar 中，不再第二次加入；common readout/initial/input 依真实边传递；同列两行 shared W 梯度最终相加，context 权重不再重复除2。本附注不把条件 terminal 的零 dt 升级为真实硬 codec 导数，也不声明已有全 IEEE 可微扩展。

其余 CE/C0 局部式、费用位置、rollout 偏差、六个命题和 A/B/C 条件解释不变。本项是作者自行静审的数学表述更正，未归因于任何实际实验；后续主稿引用 C5 时应与本附注一起使用。
