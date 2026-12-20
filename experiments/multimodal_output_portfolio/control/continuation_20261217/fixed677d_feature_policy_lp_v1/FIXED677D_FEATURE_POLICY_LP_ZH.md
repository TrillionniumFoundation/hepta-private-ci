# 固定 677d：按实际 actor 输入收紧公开历史 LP

## 1. 结论与固定范围

本稿是 public-LP v1 的独立加强版，不改正文 3f26c003ecdcfe0d1599a4c59582eb2316082b94 或矩阵 65a2eaf2c33de1966550cf7c0e3637001e1339d6。只固定原八个训练 context、677d 权重中的生成器/encoder/flow/head、memory route、codec、两步机会核、费用和原 32 有理 κ；神经子类只准改 policy_w/b 共 115 个 F32 词。并行新 decoder 不属于这个问题。

独立 saved-data reader 从原 failed59 XZ/ZIP 读取八个 train_candidate 树、八个完整 payload bundle 和实际 M/T 原件；不导入或执行它们。3847 项纯字节/整数/Fraction 检查通过：72 决策发生恰有 **40 个完整 actor 输入组**、**64 个完整公开历史组**。每 context 的根独立，四个首动作的 ± sibling 分别同 actor 输入；只有 text ± 的完整公开历史相同。没有跨 context、跨首动作或跨剩余预算的额外 feature 合并。

在原 360 变量、112 等式上追加 image/audio/video 三类 sibling 的 120 条等式，得 360 变量、232 等式、392 不等式。保留原 584 叶的质量、Q32 reward、机会概率、原 κ 和所有正动作下限。消元后为每根 25 变量、5 个 feature 节点，全八根 200 变量、40 flow 等式、232 不等式。这些是行数，不能误称全为线性独立行。

## 2. 源码证明的依赖集合

实际 M=281650ab9c84f747bf87d44b771c5837e12ae51b，799 行；T=ae8ae423f7811f6b896e9da2039fe07a426b9b0f，474 行，均与原 archive 所存字节/SHA/Git 全同。相关完整函数/调用块 M:34–104、T:25–62、362–448 已静读，既有整源审阅不在此重复冒领。

M.policy(h,remaining,mask) 的表达式是：
\[
x=\operatorname{cat}(h,\,[remaining/2,(2-remaining)/2],\,mask),\quad
p_\phi(x)=\operatorname{softmax}(1.5\tanh(W_\phi x+b_\phi)).
\tag{1}
\]
M.linear 只取指定 prefix 的两个参数；此处只读 policy_w/b。policy 不读 innovation、raw payload、public-history key、context/target ID、encoder memory c、其他参数或 RNG；没有 dropout/训练模式分支。初始化器中的 RNG 不在这个调用内。T.node 将该 p 与固定合法菜单交给原 exact-Fraction Hamilton count 函数，排序 ties 按动作编号。

严格说 completed_modalities 不是式(1)的输入；它在 T.legal_actions 中影响 STOP。当前八树的 request mask 均为 F32 四个 1、72 个 complete 均为四个 true、legal 均为 [0,1,2,3,4]。所以 ROOT 的 (h words,remaining,complete) 分组，在本域等价于完整 22 词 actor 输入加合法菜单。本 reader 实际构造并逐字比较 88-byte x，而非只比较摘要或把 completion 当 mask。

固定生成器后，T 对每个动作/机会路径调用相同 initial/head/advance；其计算不读取 policy 参数。改变 φ 只改路径概率，不改这些规范节点的 h/bytes/complete/legal/叶 payoff。故保存特征相等不只是当前 φ 的偶然相等，而是此 actor-only 类的固定输入约束。还需固定已声明的、无隐藏调用状态的算子/后端语义；不据同源承诺跨设备/后端 F32 逐字相同。当前 sibling 的保存 p 原词、normalized rational p 和 counts 也独立全等。

## 3. 类包含与额外等式

令 Π_public,cont 为原完整公开历史、每动作 π≥1/16 的连续策略类；Π_feature,cont 再要求相同完整输入和合法菜单共用 π。令 Π_feature,16 为该类中原 D16 正 count 表，Π_NN 为上述固定生成器的实际共享 actor 子类。四类均过滤同一原 32 floor，则
\[
\Pi_{\rm NN}\subseteq\Pi_{\rm feature,16}\subseteq
\Pi_{\rm feature,cont}\subseteq\Pi_{\rm public,cont}.
\tag{2}
\]
每个 NN 必给相同输入相同 p/count；feature 是 frozen public history 的确定函数，故 feature 表可拉回 public history 表。后一个包含不反向：非 text sibling 的 raw history 真不同，公开表原本可以分别决策。独立特征表仍不保证由同一 115 参数实现，最优 LP/表不等于共享 NN 最优。

记 x_a 为根动作 occupancy，u_{a,s,b} 为原首分支到达并选 b 的条件联合概率。相同首动作下
\[
reach(a,-)=reach(a,+)=x_a/2>0.
\]
因此 sibling 共用 π **等价于**
\[
u_{a,-,b}=u_{a,+,b}\quad(a=0,1,2,3;\ b=0,\dots,4).
\tag{3}
\]
原 text a=0 的 40 条已在 public 矩阵；新增 a=1,2,3 共 8×3×5=120 条。等式不改变任何 raw-history 身份。

这里可线性化的关键是碰撞均在同一首动作的等机会 sibling。若另一任务把不同父动作、不同深度或不同隐藏 root 的压缩 feature 合并，reach 比可能依赖策略，必须另证固定比例或使用正确耦合约束；不能从“相同 h”直接推广任意 occupancy 相等，更不能随意独立分八个 hidden context。


## 4. 25 变量消元与完整 lifting

对每根保留 x_b=u_{0,b}，再令
\[
w_{ab}=u_{a,-,b}+u_{a,+,b}=2u_{a,-,b}.
\tag{4}
\]
它是“首动作 a、第二动作 b”的联合概率，不是任一 sibling 的 occupancy，也不是条件 π。五个节点的流与 min-mass 为
\[
\sum_bx_b=1,\quad \sum_bw_{ab}=x_a,\quad
x_b\ge1/16,\quad w_{ab}\ge x_a/16.
\tag{5}
\]
每根 5+4×5=25 变量；5 flow；25 min-mass+4 quality 行。反向 lift 是 u_root=x、u_{a,s,b}=w_ab/2。它使所有 feature/public alias 恒为零，原两条 sibling flow 都等于相应新 flow 的 1/2，原 child min-mass 也等于新行的 1/2。根行和 floor RHS 不缩放。

73 条叶仍逐条保留：
\[
P(STOP)=x_4,\quad P(a,s,STOP)=w_{a4}/2,\quad
P(a,s,b,t)=w_{ab}/4.
\tag{6}
\]
因此首机会权重被整合一次，末机会权重也只计一次。质量行使用原有理 q 的这些权重；exp-cost 行使用各叶固定 Q32 reward 的 exp 系数，不能先平均 reward 再 exp。全局先验 1/8 仍在目标中，条件质量行不乘 1/8。

令 e_l=exp(-(R_Q,l−a0))，其中 a0 为原 v1 共同中心。每根的新成本系数为：x4 对应 e_STOP；w_a4 对应两首机会 STOP 的 e 均值；w_ab(b<4) 对应四个 (s,t) 末叶 e 的均值。同样把 e 换成 q_m 即得四个 quality 行。任何可行 reduced 解 lift 后与 raw 强化矩阵具有逐叶相同 law、相同 floor 和同一 CE；反向以式(4)压缩也成立。

本次完整保存两张符号矩阵：raw 360/232/392 与 reduced 200/40/232。reader 逐项核全原等式、child min-mass、32 quality RHS、360 个 baseline lift 及 584 个叶概率的保持。未计算任何 exp/log 系数。当前 baseline 是可行 witness，原 24 非 audio ties/8 audio 正 slack 原字继承，不重设 κ。

## 5. 对 NN 上界的方向与限制

固定相同 Q32、η=1、费用和质量可行类时，
\[
C^*_{\rm public}\le C^*_{\rm feature}\le C^*_{\rm NN},\qquad
J^*_{\rm NN}\le J^*_{\rm feature}\le J^*_{\rm public}.
\tag{7}
\]
因此 feature 最优 CE 是理论上不松于 public 最优 CE 的 NN 上界。有限 dual 证据数值未必优于先前某个证据；可以保留所有已独立验证的有效上界并取其最小值。没有求解器或 dual 数值，就不能填出实际 tightening/gap。

32 原有理 floor 是在候选自身完整 law 下核。量化仅作用在 reward/CE；未量化 actor-only 改善上界仍须按原证明加两侧合计 2^-32，不能用此项改接受门。一个更好的 feature primal 仍不是 NN 可实现候选；整数 count、共享权重、actual F32 及最终真实门保持分层。没有新 policy/权重、开发集选参或总体提升结论。

## 6. 可复用的条件 DP / 原矩阵 dual lifting

本节只核 runtime 的后续提案代数，不执行 DP 或产生新界。对五个有理 action cost v，局部连续菜单的精确最小值是
\[
t(v)=\min_{\pi_b\ge1/16,\ \sum\pi=1}\sum_b\pi_bv_b
      =\frac{\sum_bv_b+11\min_bv_b}{16}.
\tag{8}
\]
设某根的 quality 乘子 λ_m≥0，先对每个真实叶构造 modified cost e^-_l−Σ_mλ_mq_lm；e^- 必须是同一共同中心下的严格 exp 下端。对末机会按 1/2 平均，得到各 first sibling 的五向量 v_-,v_+。feature 共享动作要求先平均向量 \bar v=(v_-+v_+)/2，再取 t(\bar v)。不能先分别最小化再平均。

在原 45 变量体系中，child flow 行是 Σ_bu_sb−x_a/2=0，child min-mass 行是 u_sb−x_a/32≥0，新增 alias 行按 u_+b−u_-b=0 定向。取
\[
h=\min_b\bar v_b,\quad y_-=y_+=h,\quad
\alpha_{-,b}=\alpha_{+,b}=\bar v_b-h\ge0,\quad
z_b=(v_{+,b}-v_{-,b})/2.
\tag{9}
\]
其中 y、z 是自由等式乘子，α 是非负 min-mass 乘子。两个 child 列分别是 h+α_b−z_b=v_-b 和 h+α_b+z_b=v_+b。它们在根 a 列贡献
\[
-(y_-+y_+)/2-\sum_b(\alpha_{-,b}+\alpha_{+,b})/32=-t(\bar v).
\tag{10}
\]
根的五 action cost 为四个 t(\bar v_a) 和根 STOP modified cost；再按同样 t 分配 root flow/min-mass 乘子。含原 quality λ 后，每个对偶列恰等原 lower-cost 系数，单根目标下界为 λ·κ+t(v_root)。全局条件成本下界最后平均 1/8；等价地把全体单根 dual 乘子除8再放入全局矩阵，不能重复缩放。

原 public v1 只有 text sibling 必须共享；非 text 应分别 t(v_s) 后按 1/2 平均。t 是单调凹函数，t((v_-+v_+)/2)≥(t(v_-)+t(v_+))/2，所以同一 λ、同一系数的 feature 下界不低于该 public 构造的下界。λ=0 已给有效 floor-relaxed 下界，但不产生满足 floor 的 primal。有限非零 λ 菜单、误差/位长/总工作预算需另冻；任何提议都必须在选定原矩阵独立逐列检验，不能用此代数替代实际证据检查。

## 7. 可复核原件与尚未执行部分

输入固定为原 failed59 XZ（3,961,184 B，SHA256 27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130），解包 ZIP 23,360,175 B、SHA256 ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67；manifest 517e156e99424ebc154893fcdf105968db73d5c2 的 complete=false 如实保留。这里补的是已落盘训练前缀的纯数据数学核，不改旧进程失败。checkpoint 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8 是该 manifest 的 proposed 字节身份；不由本稿重新运行模型证明。

本次 reader 172 行，0facdf38e034b243d2ede17f7dc67e4cc2576a31，11,097 B。完整检查记录 db974da8de12c15a3f90497f735e3118f8071187，331,028 B；其中 3,847 条通过，含八树/八 bundle/M/T 各 member SHA、608 个 raw payload SHA、完整 raw key、40/64 分组、原矩阵 baseline、增加行与消元重构。读取未执行模型、codec、exp/log、optimizer、AST，未读取 dev，不生成权重。

两张矩阵为 FEATURE_RAW_MATRIX.json = 6ac5ddb9c48a6a62870afe7edf0d375ca18a0473（687,794 B），FEATURE_REDUCED_MATRIX.json = 3e715a50f5b3b20341d7819be28a0581fd1ea8b3（543,058 B）。它们保留原叶 Q32 reward 和 exp 符号项，exponential_coefficients_computed=false、optimizer_executed=false。完整原 public 矩阵在读后逐字不变；XZ 在读后再次 SHA 相同。

本稿只新增这一固定生成器、当前有限训练树上的 feature relaxation。公众信息集、物理机会核、费用/终止、Q32 center、原有理 κ 或生成器若变化，须另建问题并重新验证。没有当前 feature-LP 最优值、改善大小、NN 参数可实现性、开发集或总体保证。未来有界求界器应分别标 public/feature 域，并在各自冻结矩阵验证 dual；旧 v1 数据与结论继续独立保存。
