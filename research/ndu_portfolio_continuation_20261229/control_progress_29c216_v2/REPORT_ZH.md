# NDU 动态输出组合：控制证明、精确伴随实际与仓库增量

## 本版结果

这条路线可以成为训练与推理的共同控制框架：encoder 形成请求初态，Hepta 生成动力学产生联合后继，控制器在资源、时钟、持久输出和 reset fuel 的约束下选择 Flow、Reset、Stop，以递归 NDU 评价整条输出过程。

本版完成了三项具体交付：

- **完整控制问题的条件证明。** 最终正文 0b884591051446ee9f449b80cd91fb7641b110bb 已由作者、根和独立审阅者全文核对，覆盖有限图最优反馈、循环 Bellman 唯一性、残差与策略界、精确策略改进以及共享 actor 可实现性。
- **可执行精确伴随参考。** 两份标准库 Python 源共697行，已推到独立验证分支及 [PR #8896](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8896)，处理同 fuel Flow、严格降 fuel 的 unit Reset、Stop、重复 child 和多层初始种子。
- **真实 CI 通过及完整原件。** [固定 scope job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52856842502/job/163628173381) 在 head ca737b447adb213bd9fda30a44eae1e97eb67341 上通过：8图、21次记录内求解、44拒绝、415断言；源码前后 SHA256 相同。独立审阅核对了完整日志、完整结果、原方程与源身份。

整个 PR 尚未通过全部仓库门。本版没有新大模型训练收益、HIA 性能或自然条件律校准结果；各项证据范围分别登记，旧失败和未完成工作原样保留。

## 1. 固定仓库审计

| 固定范围 | 新增 | 旧文件变化 | 全文语义结论 |
|---|---:|---:|---|
| fc449899 → ecbec8d2 | 6文件、3目录、75,627 B | 修改、删除、mode/type变化均0 | 新 law-constrained 训练 V2 理论和独审，既有训练实现未变 |
| ecbec8d2 → f1ed9b47 | 9文件、5目录、41,628 B | 修改、删除、mode/type变化均0 | 精确有限联合 belief 核，3份Python共315行；没有新实际 runner 或执行结果 |

两段分别核对19个、16个完整 direct tree，均无截断。固定 f1ed 的库存是39,841路径，其中34,376 blob、5,465 tree，来自旧完整库存加逐层证明的增量。这不是对34,376份文件全部重新完成全文语义审阅的声明。完整语义读集、树和原返回随两个审计包保存。

main 的 canonical 227 映射仍为53同字、174缺路径、0不同字，依据是旧完整叶映射和本轮覆盖子树未变。研究分支已另行恢复94件原字、达到227/227；不能将研究分支的恢复结果写成 main 已恢复。

之后直接观察到 main 为31c959d1f5e25e6bd8399aba1e321dad7fbd489d，其相对 f1ed 的五提交、十文件增量另在审阅。本版完整固定审计截止仍是 f1ed。

新增 belief 核实现给定有限联合模型的精确 Bayes 代数，区分预测、正支持更新和支持不匹配。原八件来源仍缺两件冻结工具，28案例仍为计划；没有接实际 encoder、critic、NDU、owner 或 HIA。它不能使旧训练或状态充分性自动获得新实际资格。

## 2. 原有训练做到哪里

固定 fc449 调用链已更新 input projection、HCSN recurrent body、decoder 和相应 context head。底层 implicit backward 已有 value、logit、rate 三条导数；上层冻结经验概率和 rate 时，仅训练 value 路径是合法固定目标，并非漏概率导数。

结构上的距离是：当前将64图像和64语音经验原子汇成一次 pooled NDU 根，两模态模型仍分离；还没有每请求内的动态四模态控制图。context head 不能仅改名成为 actor。解冻128请求的 logits 会重加权外部任务，不等于学习请求内的条件生成 law。

旧实际仍是24次更新、384次反传。共同 beta=0.1 指标下，NDU两臂的点指标没有优于各自 mean 对照。语音结果分开保留：原结构最终 MSE 较初始恶化；context 结构较自己的初始改善，但两者最终均未胜过所留的 silence 对照。本版没有删除这些不利记录，也没有把开发中用过的数据称为全新未见测试集。

因此下一步需要同时检验求解器正确性与真实内容收益：新控制结构必须接真实生成状态和条件 law，并以固定任务分布、内容评分、费用与预算评价候选自己的输出。

## 3. 新规范模型与最优控制

目标身份为 ndu.output-control.finite-h-fuel.Gplus-gamma.fixed-mu.v1。

状态包括初态之后持续演化的四模态 latent、cell记忆、原始和已提交输出、可见历史、资源余额、时钟、剩余 Flow 次数 n 与 reset fuel k。encoder 初值不替代后续历史，也不自动证明 latent 的 Markov 充分性。

\[
S(s)=g(s)-c_{\rm stop}(s),
\]

\[
R_z[V](s)=V_{n,k'}(R_z(s))-c_{\rm reset}(s,z),\quad k'<k,
\]

\[
F_a[V](s)=-c_{\rm pre}(s,a)+\gamma G^+_{h,\beta}
\left(p_{s,a},(V_{n-1,k}(s_i)-c_{{\rm post},i})_i\right),
\quad\gamma=(1+\rho h)^{-1}.
\]

\[
V^*_{n,k}=\max\{S,\max_z R_z[V^*],\max_a F_a[V^*]\}.
\]

外部任务测度 mu 固定，setup费只付一次。随机后置费用留在对应 atom 内，通常不能以期望费用移到风险层外。Reset 即时付费、严格降 fuel，不恢复时间、已花预算、已提交输出或已付费用。

\[
G^+_{h,\beta}(p,v)=
\min_{\substack{q\ge0,\ \sum q_i=1,\ \tau\ge0\\
\sum_{p_i>0}(q_i-p_i)^2/p_i+h\tau^2\le h\beta^2\\
p_i=0\Rightarrow q_i=0}}
(q^\top v+h\beta-h\tau).
\]

该算子在全值空间单调、现金可加、凹，且有 sup范数1-Lipschitz性。q 是风险评价权重，物理生成仍使用联合名义 law p。

新 Gplus-gamma、旧 pooled H inverse 与 main V2 的 clip/H inverse 分别登记。main V2 原 h=1 的收缩界是 \((1+\rho-\lambda)^{-1}\)；一般 h 的 H_h 必须另定义，不能混入旧实际。

有限 N、K 下每条边严格降低 rank \(n(K+1)+k\)，逆序归纳给唯一值及可取得的非预见最优反馈。压缩状态仍需信息充分性条件。

允许循环时，在共同闭域逐动作不变、Flow单调且统一Lipschitz常数 \(\kappa<1\)、unit Reset严格降fuel的条件下，令
\[
c=(1-\kappa)^{-1},\quad w_i={\rm fuel}_i+c,\quad C=K+c.
\]
Bellman与每个固定策略映射在加权sup范数下收缩。真实残差与greedy缺口给出
\[
\|V^*-v\|_\infty\le C\|Tv-v\|_\infty,\qquad
0\le V^*-V^\pi\le C(2\epsilon+\sigma).
\]
证明只比较域内实际数组。精确策略评价和受保护greedy可以单调改进；近似greedy的误差界自身不保证每步改善。

值表与共享actor分开处理。若actor实际读取mask，按(feature,mask)检查共同最优动作；严格feature-only则必须跨所有对应mask检查共同合法最优动作。共享线性scores仍须完整有限不等式可行性。未来质量、最佳动作标签不能加入部署特征。

此值定理允许lower-fuel Flow；本次伴随实现仅准同fuel Flow。较宽定理没有被写成较宽实现已通过。

## 4. 精确伴随与真实测试

固定可微分支中，Flow的child系数为 \(\gamma q_i\)，重复child求和；Reset系数为1。以A记局部系数、nu记固定根种子：
\[
\lambda=(I-A^\top)^{-1}\nu,\qquad DJ=\lambda^\top b.
\]

b必须来自真实encoder、状态、law、费用和共享参数的完整局部路径。value种子q与law种子psi不同；softmax种子为 \(p_i(\psi_i-E_p\psi)\)。不能在b中反传完整child网络后，又沿A计算同一链。

参考按fuel逆序传播，每层统一截断n项，核真实全图
\[
r=\nu+A^\top\widehat\lambda-\widehat\lambda.
\]
已证明
\[
\|\lambda-\widehat\lambda\|_1\le C\|r\|_1,\qquad
\|r\|_1\le\kappa^n.
\]
其算术操作量为 \(O(nE_F+E_R+N)\)；排序、大整数位成本、外部模型反传和参数维数成本另计。

实际CI使用Ubuntu 24.04 ARM和Python3.12.3，覆盖重复边、多层种子、Reset链、同层循环、零Flow与稀疏fuel。独立dense Gauss-Jordan既核原方程，也核primal/adjoint关系。零Flow的 \(n=2147483647\) 案例确实跳过迭代，没有运行二十一亿轮。

21为正例数组记录的solve数；源码另有两次合法setup solve、十次无效solve调用，不能把它们称为训练次数。44负例保存完整输入与拒绝原因；415断言不包括随后仓库自身scope/fan-in测试。

完整job日志、完整JSON、源码前后hash和独立实际peer均已保全。artifact ZIP下载工具成功，但其central directory/CRC尚未独立核验；完整数学输出已另存Git，不依赖14天artifact期限。

## 5. Merton、训练方式与HIA

固定联合p、每atom payoff随份额alpha仿射、非空紧凸份额域、凸下半连续费用时，完整Gplus目标凹并取得最大值。若signed权重在整个域一致合法，可进一步得到带完整协方差Q的平方根风险闭式。逐点删除非法份额不自动留下凸域，离散mask之并也不自动凸。

真实四模态有各自raw结构、decoder、缓存和不可撤销提交。计算份额u与同时exposure alpha须分别进入实际转移；四个分数加权或抽签选kernel不能替代联合后继。非线性critic的Itô二阶项不可省略。

训练应区分真实生成器/encoder的同目标梯度、条件law预测器的校准、critic/actor的控制值与策略拟合。预测Q的utility升高不证明物理P改善。候选应以自己的同目标下界严格超过旧策略自己的上界，或实际重评分；最优表上界、代理loss与梯度吻合均不足以替代。

HIA可用于实现有明确数值语义的forward、风险backup、稀疏伴随、状态和资源控制。已审源具备整数Core、特定SSE2 binary64算术和固定小形状GEMM等基础；当前公开服务和native接口仍不覆盖通用Gplus、全部primitive VJP、GPU训练或完整四模态模型。语言不能补足状态充分性、law校准、神经非凸全局最优或内容质量证据。

## 6. 下一实验与未闭合项

新固定规格已经具体到两请求、四坐标、两次Flow、一次Reset、共享参数进入初态/law/exposure、相关费用和完整history树。纸面上限564节点；本版没有把这些未来计算写成已经执行。

负质量分数与折扣存在需要单列的建模效应：确定性no-op Flow相对即时Stop的差为
\[
(\gamma-1)S-c_{\rm pre}
\]
（此诊断后置费用为0）。S<0且时间费小时，纯等待可能有利。后继将同时记录原始质量、费用与总效用，不能把折扣收益称为生成质量提升。

| 项目 | 本版状态 | 尚缺 |
|---|---|---|
| Bellman与策略界 | 条件证明全文复核 | 真实状态与可执行策略满足条件 |
| 稀疏精确伴随 | 小图源码和CI实际通过 | 模型完整VJP、浮点/native等价、规模性能 |
| 完整Gplus动态控制器 | 实现规格已完成 | 新源码、独立reader、全部动作与own实际 |
| Gplus连续极限 | 新作者稿与独审推进 | 全文修订关闭；完整PDE/BSDE及边界收敛另证 |
| 四模态联合训练 | 未闭合 | 同请求数据/转移、校准、真实内容收益和基线 |
| Colab/Kaggle | 连接受阻 | HeptaRuntime请求审计与有效云会话 |
| 原CP53及旧归档 | 未闭合 | 本地执行器恢复、旧原件剩余读取 |
| 整仓CI | 未全绿 | 旧拼写/Windows路径失败及其余失败逐项核查 |

本地exec-server的最新只读探测仍为502；HeptaRuntime的effective_config返回“request audit unavailable; dispatch refused”。本版没有绕过审计或把GitHub CPU自检称为Colab/Kaggle作业。连接恢复后继续原输入和原件读取，不用新运行覆盖旧未观测执行。

本版没有创建小时续研任务，也没有创建无人复核的长实验来替代推导。所有通过均绑定已列的条件、固定源码与实际原文；没有宣称已经连续运行20小时或全部原目标blocker关闭。
