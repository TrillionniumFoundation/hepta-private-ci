# NDU 上游研究与本次多模态控制的接合审计

日期：2026-12-14。本文依据直接读取的上游源文件及结果报告；不是重新运行上游实验。逐文件 Git blob、固定 commit、读取范围见同目录 UPSTREAM_NDU_SOURCE_INVENTORY.json。上游主线固定为 aa545e6186cf90dca7ad9caa807079ec60ab26d5，活跃 NDU-RL 分支 research/ndu-rl-adaptive-update-20261118 固定为 a9bb347c1f957faebfce0bca1f161de121d80f28。主线 README 中旧算法进度不能替代活跃分支的新确认结果。本次不改 NDU 原仓，也不改 Hepta 的论文溯源 registry。

## 1. 原理论已经给出什么，尚未给出什么

### 条件化的价值函数逼近

[Universal Preference Approximation 原稿](https://github.com/TrillionniumFoundation/NDU/blob/aa545e6186cf90dca7ad9caa807079ec60ab26d5/papers/Universal_Preference_Approximation/source/main.tex) 对固定控制问题，在状态/动作、动态规划、正则性和紧性假设成立时组织逐层价值逼近。真实 Bellman 算子非扩张，使总误差受离散误差与各层逼近误差之和控制；精确一步算子下离散误差为零，数值算子的收敛率仍须由该数值方案单独证明。

有两个不能跳过的条件。第一，矩条件并不自动给出状态的紧集不变性，Markov 充分状态和 DPP 也不能从 “encoder 已经输出一个向量” 推出。第二，神经网络产生的下一层近似函数需要进入算子的有效定义域；当前稿用真实紧函数族与有限个已产生近似函数的并集来处理，不能把无限维范数球当作紧集。

因此，它支持“在明确问题及正则条件下，可逼近 NDU 价值”，不支持“给出输入/输出边界就唯一求得全模型权重”，也没有给出 SGD 全局收敛、固定计算量下的逼近精度或训练优势。值的均匀逼近不保证导数逼近，例如 sin(nx)/n 一致趋于零而导数 cos(nx) 不趋于零。多模态训练所需的参数导数要有额外论证。

### 与一般 RL 的关系已更正

[NDU-RL 理论更正稿](https://github.com/TrillionniumFoundation/NDU/blob/aa545e6186cf90dca7ad9caa807079ec60ab26d5/papers/NDU_RL_NeurIPS/source/neurips2026_main.tex) 撤回了超出一般 RL 的严格分离主张。将内部效用状态纳入 S=(X,u)，将环境动作与神经/偏好控制合并为 q=(a,theta)，在相同可行控制、联合随机律和回报下可写成扩展状态控制问题。共享噪声引起的交叉协方差必须保留。真正需要验证的是这种结构是否改善估计、信用分配、计算和部署，而不是名称是否构成全新数学类别。

稿件也明确 P=∇_S V 与 BSDE 的 Z=B^T P 不是同一个对象。退化扩散例 dX=dW、du=0、终值 G=u 中，P=(0,1) 而 Z=0。给 u 人工加很小噪声再从 Z 反演会放大估计误差。不能把已知 BSDE Z 或终点当作所有状态敏感性，更不能直接当作神经参数梯度。

### 可学习性存在定理不是高效算法

[compact_neural_feedback.tex](https://github.com/TrillionniumFoundation/NDU/blob/aa545e6186cf90dca7ad9caa807079ec60ab26d5/papers/Neural_foundations__ECTA_/source/compact_neural_feedback.tex) 在紧参数集合、紧动作集合、一致 Lipschitz 反馈与系数及效用条件下，给出状态/效用解与 J(omega) 连续性、最优参数存在和有限网格逼近。有限覆盖的大小可以随维数指数增长；常数也没有针对当前 Hepta 参数化校准。含硬 argmax 的策略或触发/复位结构需要逐一检查条件，不能自动引用光滑反馈定理。这里仅完整审阅了该附录；ECTA 总文件的其他扩展不属于本文已验证结论。

## 2. NDU-RL 的实际语义应怎样接入

[SEMANTICS.md](https://github.com/TrillionniumFoundation/NDU/blob/a9bb347c1f957faebfce0bca1f161de121d80f28/NDU-RL/docs/SEMANTICS.md) 将随机回报、支付时间、持续时间与下一状态放在同一个联合原子内：
X=exp(-rho t_R)R-exp(-rho t_C)C+exp(-rho Delta)V(s')，
Q(s,a)=CE_eta(X|s,a)，V(s)=sum_a pi(a|s) Q(s,a)。

这最后一层对动作随机化取线性期望，不能悄悄替换成对动作和结果一起取 CE。我们的有限确定性 Bellman 最大化没有该随机化差别，但未来随机 actor 的训练必须先选定其中一种合同。保持 R、C、时间及 s' 的相关性同样必要；分别采样边际量会改变目标。

[SHARED_ACTOR.md](https://github.com/TrillionniumFoundation/NDU/blob/a9bb347c1f957faebfce0bca1f161de121d80f28/NDU-RL/docs/SHARED_ACTOR.md) 对共享参数策略给出风险扭曲占用加权的全部状态贡献，logit 层为
g_z(s,a)=w(s) pi(a|s)[Q(s,a)-V(s)]。
不能只用根节点梯度代替所有共享网络调用。文档的反例中，根局部方向预测收益约 +0.0022498，实际却约 -0.01677997；按完整共享梯度更新后，实际完整策略值变化约 +0.10551049。这些是上游报告的数值，不是本轮新实验。

对既定计算图的一阶导数，已求得的占用权重作为反向传播系数使用，不能再重复对该权重反传而误加项。若神经权重同时改变奖励、解码输出、转移律或观测律，还必须加入这些参数路径；只复制 actor 公式不完整。下一步应先在已有 73 节点神经树上验证固定策略的递归效用伴随，再逐步扩展策略和状态转移导数。

## 3. 最新实验证据并不支持跳过强基线

### 独立采用确认

[32-seed 确认报告](https://github.com/TrillionniumFoundation/NDU/blob/a9bb347c1f957faebfce0bca1f161de121d80f28/NDU-RL/docs/ADOPTION_CONFIRMATION_RESULTS_20261119.md) 与 [closeout](https://github.com/TrillionniumFoundation/NDU/blob/a9bb347c1f957faebfce0bca1f161de121d80f28/NDU-RL/docs/BLOCKER_CLOSEOUT_20261119.md) 报告 32 个外层 seed、每个 10 个 arm，共 320 个合规 arm。主候选 lazy_adaptive 对强比较组的净收益优势门为 0/8，通过质量非劣加至少 10% 完整 CPU 节约的门也为 0/8；只有 ordinary uniform_ht 在所列联合采用门中得到 1/8。不能把大量样本、神经前向次数或单一廉价代理算作独立训练 seed。

固定确认群体中 fitted-DP 的新值为 0.763784299788，穷举 oracle 为 0.766297998555，平均差约 0.002513698768，处于预先给定 0.01 容差内；这只界定该群体的近 oracle 基线，不是全未来请求的保证。lazy_adaptive 的 G 约 0.029102674，对 fitted-DP 约 0.256976，差约 -0.227873583，其报告的同时区间仍为负。80 个付费但未采用的更新各保留 -0.03 的分摊费用，没有把拒绝试验的代价抹去。

这对当前项目的启示是：从文档“算法已存在”可以复用严密的费用/采用账本，但不能引用为“直接权重编辑已优于反传或最强训练基线”的证据。

### 实际 Qwen 参数更新已经实现，证据范围仍有限

[REAL_QWEN_CONTINUATION_RESULTS.md](https://github.com/TrillionniumFoundation/NDU/blob/a9bb347c1f957faebfce0bca1f161de121d80f28/NDU-RL/docs/REAL_QWEN_CONTINUATION_RESULTS.md) 报告 Qwen2.5-0.5B-Instruct 上 24 个 Q/V rank-4 LoRA、270336 个可编辑坐标，四种方法各一个 SGD 更新，共 5 次反向调用。这不是完全没有真实模型的阶段，也不是无梯度训练。固定的 115 条终端路径、16 个隐状态对、765 个前向上下文仍是有限审计任务，并非开放式自然语言、多模态生成或逐工具步骤全递归风险问题。

该确认只有一个训练 seed。joint 方法净变化约 0.027983049104，Laplace 方法约 0.027908117652，差约 0.00007493145，不能据此声明多 seed 稳健胜出。目标约由 0.3377733531 升至 0.3657564022，但最终正确答案的概率仅由 **0.3739% 升至 0.4159%**，不是 37.39% 到 41.59%。主要改善来自读取字段，不能用整体目标上升代替最终任务完成。

这与本轮 Hepta 的负结果具有同一种需要警惕的结构：重建或局部审计代理上升，可以与联合语义完成率极低并存。两者的任务、尺度、费用单位不同，不能将数值直接横向排名。

## 4. 对本次实现路线的具体约束

1. **生成语义先成为可测对象。** 初始多模态输入变成状态并不意味着状态充分；既有固定模板诊断的 joint correct=0 使“全模态最优生成”尚无证据。末层直接 ridge 修复仅检验现有 features 中可读出的信号，所得直接解只对变换目标二次问题最优。保留每模态准确率、共同正确与共同错误，并继续保留旧代理便于追溯。

2. **控制与生成要分别验证，再联合训练。** 便宜控制器在新 IID 样本上改善费用调整效用，但 OOD 和语义不能由此保证。递归 oracle 已验证 Bellman 枚举相等；非固定结算时点引起的效用变化不能冒充新信息收益。固定策略伴随可建立真实递归效用到解码输出的导数通路，之后还需针对参数、策略、随机律与事件边界校验。

3. **费用必须是实际推理执行的费用。** 既有 critic 精确折叠与纯 decoder 延迟执行可独立减少实际图中的工作；所有比较器应得到同样优化。不要把离线 oracle 枚举费用删掉后宣称部署可行，也不能从 MAC 下降直接推出墙钟速度。模型选择、拒绝更新和评价费用同样保留。

4. **新信息价值与计算价值分开论证。** 给定完整输入，确定性中间计算不增加 Shannon 信息，但可帮助受限函数类的策略。免费完备信息 oracle 的 D-C 上界不排除付费计算优于廉价近似 B，因为 D-B=(D-C)+(C-B)。这里需要完整的基线、可用函数类及费用，而非一句“信息为零所以反馈无用”。

5. **HIA 承接已经明确的算子合同。** 有价值的首批接口是有限状态/费用账本、稳定 CE/log-sum-exp、固定策略伴随、三角求解与解码后处理。HIA 的可验证执行不能代替状态充分性、偏好识别、训练分布覆盖或生成质量证据。已有有限 Bellman/native fixtures 不等于全张量训练和完整多模态模型已经 HIA 原生化。

## 可关闭与继续开放的边界

已完成的是本次所列主要上游理论与活跃 RL 实验的版本核对，纠正了“没有真实模型实现”“NDU 严格不属于一般 RL”“UAT 已给出高效全局训练”这几类过度陈述。逐文件读取范围可复核。

继续开放的是：开放式媒体的充分状态与联合生成质量；递归目标全参数导数及事件机制；基于这些导数的训练改进；多独立训练 seed、相同完整成本的强基线胜出；OOD 校准和回退；HIA 的完整张量/训练执行。上述条件需要新证明和新试验，不因上游报告的存在而自动关闭。

SSRN 原摘要可访问，但本轮全文下载未成功；本文理论判断以已直接读到的固定 GitHub TeX 为依据。对正文所列上游数值只做报告审查，未宣称重新运行上游 GPU 实验或重新审计其模型权重。
