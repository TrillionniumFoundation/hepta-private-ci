# 未决标签补全集合的精确含义

本附记澄清 Law V2 第5节及有理数校准实现中的集合定义。已发布正文与原独立审阅保持原字节；以下说明不改动统计覆盖、NDU 误差界或既有实际结果。

对于 n≥1 个已确认抽样，已揭示类别计数为 k=(k_1,...,k_K)，未决数量 m=n-Σ_i k_i。真正可能的完整经验分布构成离散集合

\[
D=\{(k+r)/n:r_i\in\mathbb Z_{\ge0},\ \sum_i r_i=m\}.
\]

推导中采用的连续集合是它的凸包：

\[
C=\operatorname{conv}(D)
 =\{s\in\Delta_K:s_i\ge k_i/n\}.
\]

证明如下。令 l=k/n、α=m/n。D⊆C。若 m=0，两集合都是单点 l；若 m>0，C 的顶点为 l+αe_i，对应全部未决标签均属于类别 i，因此每个顶点都在 D 内。故 C⊆conv(D)，等式成立。

公式

\[
d_{\mathrm{TV}}(q,C)=\sum_i(k_i/n-q_i)_+
\]

精确计算的是到连续凸包 C 的距离。它一般不等于到离散 D 的距离。例如 n=1、k=(0,0)、q=(1/2,1/2) 时，D={(1,0),(0,1)}，到 D 的距离为1/2，到 C 的距离为0。这是纸面反例，没有新增案例执行。

统计覆盖仍然有效：真实完整经验分布 \(\widehat p\) 属于 D⊆C。在已证明的事件 TV(p,\(\widehat p\))≤ε 上，必有 d_TV(p,C)≤ε。因此把离散补全替换为连续凸包得到保守外包络。该结论不要求缺失标签随机，也不允许把未确认是否发生的抽样计入 n。

由于 diam_TV(C)≤α，任意预测 q∈Δ_K 仍满足条件误差界

\[
\operatorname{TV}(p,q)\le
\min\{1,\varepsilon+\alpha+d_{\mathrm{TV}}(q,C)\}.
\]

当 d_TV(q,C)≤ε 时，成员条件仍给出 min(1,2ε+α)。基于这个外包络的稳健 NDU 下界、乐观上界及严格策略改进判据保持有效；外包络可能比使用离散 D 更保守。n=0 时 C=Δ_K 是明确的无数据约定，不使用除以零的经验分布。

适用原文：research/ndu_portfolio_continuation_20261229/theory_drafts_v1/law_constrained_ndu_training_v2/LAW_CONSTRAINED_NDU_TRAINING_V2_ZH.md，Git blob ae2c7420ad67ad4a83b8a425f5cb4f118e1e786e，SHA256 1190436ffdcf26e257107f4c28de362539901bd3e0691b0eed89c132307421fe。原审阅 Git blob 59230369ec0fe9c7f09d8d6877f21c69de7022f6。两者均已在提交 ecbec8d2b56780f706d6e0d5b44fc528086f6700 发布。
