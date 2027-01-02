# 同费用整段算子：保留原 NDU 的精确选择与 copy/CV 可检验条件

## 1. 用途和边界

这是 NONCHAIN_GENERATOR_COST_AND_PARETO_ZH.md 的后继有限推导，服务于已有 copy_last 与 clipped_constant_velocity 的整段候选。两函数已在 video_prediction_v2/source/patch_models.py 中存在（Git blob 5cc92c815dad2eb0e10495e2363f1908c6f86846）。本稿不改变 R4/R5，不构造新的真实 train bank，不读取在线 future target，也不报告真实条件策略收益。

仓库关键词去重检索和相关 source-only reset/cost 稿阅读未发现这里针对同费用 copy/CV 目录的具体实现；这只是本次读取范围，不是“全仓绝无相似数学”的声明。一般 H^{-1} 单调性是已有基础。本稿的增量是把它约束到实际候选的收费/信息合同，给出无需 H 逆或浮点 sqrt 的有限律精确排序原语，并明确条件质量必须观测哪些配对统计量。

## 2. 一个可直接实施的同费用条件定理

设所有 route 在同一已知 context 下使用同一有限 atom 权重、同一个固定八槽时钟，在 terminal 之前不再接收随机信息。route r 的原终值向量为 G_r，包含原 image 项、视频损失、缺帧惩罚及原网格 floor。各 route 的每个槽位费用逐项相同，记 c_0,...,c_7；H_k 的定义和合法域也相同。定义

B_r = Phi_p(G_r)，
F_7(x)=H_7^{-1}(x-c_7)，
F_k(x)=H_k^{-1}(F_(k+1)(x)-c_k)，k=6,...,0。

则 V_r=F_0(B_r)。若所有逆函数严格递增，

argmax_r V_r = argmax_r B_r。                         (1)

证明只需严格递增函数复合保持大小与并列。若外层 setup 的费用和函数共同，式 (1)仍成立。这里保留了原八个未缩放 NDU inverse 层，没有把任务 clock 删掉；只是排序不必给每个候选都重复求逆。

这要求逐槽费用相同，而不仅是总费用相同。例如两层 H(u)=2u、同一 terminal g，总费用均为 c；首层收费得 g/4-c/2，末层收费得 g/4-c/4，值不同。该小例只说明时间资格，不能借“总成本一样”套式 (1)。

copy/CV 的 dense MAC、neural calls、event 和输出字节可以在声明的同 cadence 中相同，但 CV 有额外真实逐像素算术与 clamp。只有在新版本明确将这些有界工作纳入同一个固定收费项，记录实际 host/IO、通过真实 quote/admission，且没有 route 相关随机耗时节点时，才满足本定理。若产生不同费用或不同 clock，必须使用一般递推。当前没有完成该 owner 资格。

## 3. 两个 Phi 值的精确有理排序

取 beta≥0，mu_r=E G_r，s_r=Var G_r。原有限律可用原 binary64 beta 的精确分数，以及网格整数终值和有理权重，精确取得这些量：

B_r=mu_r-beta(sqrt(1+s_r)-1)。

比较 A、B。beta=0 或 s_A=s_B 时直接比较均值。否则不失一般性令 a=1+s_A>b=1+s_B，d=(mu_A-mu_B)/beta。交换 A/B 时最终符号取反。

- 若 d≤0，则 B_A<B_B。
- 若 d>0，令 e=a-b-d²。e≤0 时 B_A>B_B。
- 若 d>0 且 e>0，则 B_A-B_B 的符号等于
  4d²b-e² 的符号。

证明：需要比较 d 与 sqrt(a)-sqrt(b)。在 d>0 时，等价于比较 sqrt(a) 与 d+sqrt(b)。平方后比较 e 与 2d sqrt(b)；若 e>0 才再次平方。所有两边的符号已经确定，因此不会引入假解。最后一步只涉及有理运算。相等给出真实代数并列，应按预声明 route identity 打破并列，而不是由浮点误差任选。

exact_phi_compare.js 实现此原语，输入为有界 canonical 十进制整数分子/分母字符串，拒绝负方差、负 beta 和不合法分母。它没有读取、模型、H inverse、浮点 sqrt 或 owner 能力。它也不认证 law 来源；外围仍须完整验证 objective、概率、atom、成本、时钟和版本。

EXACT_PHI_COMPARISON_ALGEBRA.json 记录本次 9 个确定代数案例及 3 个非法输入拒绝。精确并列使用 sqrt(4)-sqrt(1)=1；两个非平方案例分别用 (7/5)²<2<(3/2)² 取得独立已知次序；并列两侧使用精确 10^-12 扰动。全部通过，0 模型或 H 逆。夹具 beta=1/10 是明示有理测试值；实际 profile 的 binary64 beta 须按原 word 精确提升，不能偷换成 1/10。

## 4. 这能省什么，不能省什么

若有 N 个已验证同费用 route，可先精确构造各自 mu/s 并排序，仅对选中 route 计算原八个生成 inverse 和共同 setup inverse。这样从 8N+1 个 H 根变成 9 个；没有求值的 route 不生成虚假的高精度 value。

如果每个 H 根仍按既有 283 次 residual 计费，根部分差额为 2264(N-1) ticks。N=2 时为 2264 ticks，即 setup 报价减少 2.264e-7 utility 单位；这不是净 J 改善，后者仍须通过共同外层 H。N=1 时没有节省。全部有理矩、比较和验证工作必须另行计量，或预先明确由固定 base 覆盖。这个会计差额不证明实际 wall-clock 加速。

新 selector 必须有新的 source/objective/response 身份；不能在旧 R4 response 里改 N 或 root count。由于 setup 费用变化，完整净值的比较还需要共同外层 H 的范围和费用合同。恢复时可用已提交的有界 paired witness 重做矩和代数排序，不再求 H；witness 来源仍依赖初次完整合法 bank 校验，而不是对子集直接宣称全库 membership。

若 route 后来获得不同的观测、停止或随机 duration，式 (1)不再直接适用；必须回到完整 observer 树。这不是一般动态 portfolio 的闭式解。

## 5. Copy 与 CV 为什么是真实的非链式候选

设已知最后帧为 C，上一帧为 P，原 CV 算子给出

A_k=clip(C+k(C-P),0,1)，k=1,...,4。

它们都只使用已知 past，且输出不再以另一个网络的混合帧推进状态。两条四帧完整序列通常不同，并非“同一个前缀多做一步”的嵌套关系。

对任意实际输出向量，把 d_k=A_k-C、future Y_k-C=R_k，逐像素数 n=3072。在精确实数评价中，

MSE(A_k,Y_k)-MSE(C,Y_k)
= (||d_k||²-2<d_k,R_k>)/n。                           (2)

d_k 是已知输入的函数；R_k 是未知 future。在线不能通过读取 R_k 来选择动作。式 (2)揭示了最小预测任务：需要从合法 train 信息估计未来残差沿已知运动方向的条件投影，而不是把 past motion 大直接等同于“CV 更好”。

两条 terminal 回报差 D=G_A-G_C 的均值可由这些投影的条件均值取得；但 NDU 的风险项还依赖

Var(G_A)=Var(G_C)+2 Cov(G_C,D)+Var(D)。                (3)

仅拟合平均帧误差或只给一个 motion 标量，不足以给出式 (3)。必须保留配对返回或有明示误差的联合条件矩。原网格 floor 会打破式 (2)的纯线性形式；实际有限评价应按各 atom 原样 floor，再直接求矩，或明确保留不超过一网格的奖励误差。机器 MSE 的舍入也不能被实数恒等式自动消除。

## 6. 一个合法输入结构上的可证交叉，不是实际数据收益

可以用既有算子证明“交叉并非逻辑上不可能”，但这不等于训练库中已经有交叉。

考虑 RGB 像素常值的已知 past：上一帧为 uint8 0，最后帧为 uint8 85。按原 float32 /255 规则，令 a=11184811/33554432，即原 85/255 的 float32 值。copy 序列为 (a,a,a,a)。CV 序列为 (2a,1,1,1)：2a 正好是 170/255 的 float32 值；3a=1+2^-25 在 float32 加法后为 1，其余更大的值经 clamp 为 1。

因此，两条完整序列都可作为合法的 uint8 future target 序列：一条为 (85,85,85,85)，另一条为 (170,255,255,255)。令未来取 copy 序列的概率为 q，取 CV 序列的概率为 1-q。无论同一机器评分的交叉 loss 具体最后舍入为何，交换 prediction 和 target 后平方误差相同；自有序列误差为零。因此在共同 image 项及相同 floor 下，两 route 的 terminal law 是

G_C=(g_good,g_bad)，
G_A=(g_bad,g_good)，g_good>g_bad，

共享权重 (q,1-q)，且方差完全相同。于是

Phi(G_A)-Phi(G_C)=(1-2q)(g_good-g_bad)。               (4)

q<1/2 时 CV 胜，q>1/2 时 copy 胜，q=1/2 时并列。这个构造使用原质量形式，不需要事后改价格；但它仍只是支持可实现性的代数例。没有采样真实 query，没有把任何未来目标暴露给在线控制器，也没有证明真实 train capture 的条件 q 跨越 1/2。

尤其不能在同一个已知 past 下凭空给 generated image 一个能预测未知 future 的信号。若要从条件 q(X) 变化获得实际收益，必须有真实、合法可观察的 context 特征及配对训练证据；若增加中途观察，则需另付费并按其实际信息时钟更新。固定输入下的确定 image 不是免费新增随机未来信息。

## 7. 最小接口与进入实验前的条件

下一版可先限制为两个同输出长度的整段 route，使用固定初始 cell 与 train-only paired returns。接口至少包含：

| 项 | 需要明确的内容 |
| --- | --- |
| route identity | copy/CV 函数版本、float dtype、clip/归一化语义、四帧次序 |
| information | 完整已知 past 的绑定、允许的特征、当前可见内容，禁止 query future |
| finite law | 相同 capture 顺序、配对 terminal rewards、self-exclusion、固定权重、空支持拒绝 |
| price and clock | 八槽及 cleanup、非神经操作费用覆盖、真实 host/IO、共同或不同的 setup |
| exact selector | 原 beta word、矩的精确分数、精确比较中间量、固定 tie-break、所选九根身份链 |
| owner/restore | 新版本 admission、四成员 freshness、所选状态/输出的原子提交、无重算恢复 |

只有读取新结果前冻结这些内容，才可以收集 train paired law。旧 test 已经被历史报告使用，不能拿来选择新路由后再称为新确认。若真实 law 仍只有统一最优 route，保存这个负结果；若交叉只出现在无支持或不可靠 cell，也不得宣称 conditional law 已经校准。

本稿闭合的是同费用有限候选精确排序的数学与小型代数核。真实非链式目录、内容条件标定和 generated-output feedback 的实证仍是下一步，不由这个代数核自动获得。

