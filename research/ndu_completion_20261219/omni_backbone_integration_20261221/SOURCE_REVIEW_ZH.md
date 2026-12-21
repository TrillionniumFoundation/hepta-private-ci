# 从公开多模态骨干接入全局 NDU：实际采样律与完整梯度

## 当前结论与固定来源

Hepta 可以把多模态骨干作为条件生成核，再训练全局 NDU 的生成与资源决策。接入点必须包括实际采样过程。现有文字/小图像实验仍是有限模型；本文没有加载新的大模型、生成音视频或取得新质量结果。

| 候选 | 正式论文与模态 | 本次实际观察 | 实现用途 |
|---|---|---|---|
| NExT-OMNI | ICLR 2026；文字、图像、视频、音频 | 已读正式论文方法；论文给出的 ritzz-ai/Next-OMNI 地址在 API 读取返回404，尚未取得作者checkpoint | 四模态统一生成的设计参照 |
| Omni-Diffusion | ICML 2026；文字、图像、语音 | 原VITA-MLLM地址重定向到MiG-NJU；固定代码可取；作者HF页列四个权重分片、页面总量约16.1GB | 可核验的三模态接入候选，视频需另接合法核 |
| NExT-GPT | ICML 2024；文字、图像、视频、音频 | 已取固定README；其中旧版权重链接存在，新代码对应nextgpt-v1.5-7b的下载链接为空 | 模块化四模态参照，仍需核对权重与源码匹配 |

可用性只描述读取时观察，不推断所有镜像都不可用。Omni-Diffusion代码固定为c4f4625f84197a72d556ea00f10e5b2775524252，树775485743673c98b40c3ef49560875814017b6c1；NExT-GPT固定为60d618b067ee4cb0d70e7075ae79852780b34fc2。HF权重是另一独立版本，不能假定它自动对应Git提交。[1–3]

## 1. 从实际代码确定控制粒度

Omni-Diffusion的sample_tokens、_sample与run_infer源码显示：循环以完整混合序列调用骨干，再选择写入位置。origin分支先抽是否转移；其他分支先提出所有mask位置的候选，再以已抽token概率、间隔或负熵选择位置。选择可为top-k或加权无放回抽样。公开入口实际传temperature=0，候选因而取最大概率token；采样异常也可能回退argmax。现有histories保留写入后的序列，名为all_logit的列表保存最大logit索引，不能恢复全部候选概率。diffusion_generate带no_grad。[1]

这些事实不意味着原推理实现有错。它们意味着新训练目标需要自己的完整返回合同，不能仅凭最终token恢复随机生成律，也不能直接依赖该推理入口得到联合训练的梯度。

## 2. 提议、选择与写入的联合核

令H为实际历史，包括输入表示、各模态值、mask、预算、缓存和骨干版本。一次可执行动作定义为

\[
Z\sim g_\theta(\cdot\mid H),\qquad
I\sim\kappa_{\theta,\phi}(\cdot\mid H,Z),\qquad
H^+=T_\theta(H,Z,I).
\]

Z包含该步骤实际抽取的全部候选；I包含实际位置选择及必要的顺序。确定映射不附加虚构的随机score。下式条件于固定输入 x 和与参数无关的初始外源随机量 u₀。确定编码初态 H₀=hθ(x,u₀) 的链式依赖仍保留在各条件核和收益中。若初始随机量本身服从参数相关的密度 ρθ，完整轨迹律还须乘 ρθ，S2 还须包含 ∇logρθ；若采用初态重参数化，则按该计算图保留其直接导数而不重复添加同一随机量的 score。整条扩展轨迹的条件 law 为

\[
p_{\theta,\phi}(\omega\mid x,u_0)
=\prod_k g_\theta(Z_k\mid H_k)
\kappa_{\theta,\phi}(I_k\mid H_k,Z_k).
\tag{S1}
\]

在固定支持、可微并允许交换微分与积分的条件下，原仿射NDU所对应的路径净收益F满足

\[
\nabla J=\mathbb E\left[\nabla F+
F\sum_k\{\nabla\log g_\theta(Z_k\mid H_k)
+\nabla\log\kappa_{\theta,\phi}(I_k\mid H_k,Z_k)\}\right].
\tag{S2}
\]

证明是对S1乘积求导，再对Fp求导并积分。对归一化law同样求导得到完整score均值零。离散历史按固定实现中的已发生结果保持，连续表示的参数依赖保留在条件核及F的直接导数中。这是已有随机计算图方法在具体接口上的应用，不主张一般score方法首创。

S1以已实现的Z、I路径为固定积分变量，S2的直接导数也在这些随机结果固定时计算。不能对同一随机变量同时加入一份重参数化导数和一份score导数而重复计算；若改用基础噪声重参数化，应按新的计算图重新推导。

可预测基线只能依赖相应选择之前的信息：g 的基线在提出 Z 前可测；κ 的基线可以依赖已经提出的 Z，但须在选择 I 前可测。若省略某候选的 score，必须证明其收益加权贡献 E[F S_omitted]=0，或使用正确条件分解、条件平均或精确边缘 law 的导数。在给定合法信息后它既不影响选择也不影响未来收益，是一种充分情形，不是任意删除潜变量的许可证。正确边缘化要对遗漏路径求和并微分其和，不能把写入 token 原本的提议概率当成边缘选择概率。没有出现在最终文件中，并不能证明它对目标梯度无贡献。非线性递归NDU还需微分其递归值；连续时间可训练速率另需等待生存项，不能用S2替代这些新增推导。

## 3. 只记录选中token会产生偏差：解析反例

独立提出两个Bernoulli(θ)候选Y₁、Y₂，写入较大者，平手取第一项。收益F=max(Y₁,Y₂)，0<θ<1。直接计算

\[
J=1-(1-\theta)^2=2\theta-\theta^2,\qquad J'=2-2\theta.
\]

完整score是两个Bernoulli score之和，代入S2恢复该导数。如果只记最终选中token，成功路径被错误地赋予score 1/θ，则

\[
\mathbb E[F S_{\rm selected}]=(2\theta-\theta^2)/\theta=2-\theta.
\]

偏差正好为θ；θ=1/2时真实导数1，错误估计1.5。未写入候选仍改变选择事件，扩大样本数不能消除这种偏差。该反例不声称所有置信度模式都存在相同遗漏；例如负熵选择在给定logits后可以不依赖候选token的抽样结果，仍应按实际条件独立关系判断。

## 4. 无放回选择必须改变分母

给定正权重wᵢ，保留有序选择I=(i₁,…,iₖ)。加权无放回选择的数学law为

\[
\kappa(I)=\prod_{r=1}^k
\frac{w_{i_r}}{\sum_{j\notin\{i_1,\ldots,i_{r-1}\}}w_j},
\tag{S3}
\]
\[
\nabla\log\kappa(I)=\sum_{r=1}^k\left[
\nabla\log w_{i_r}-
\nabla\log\sum_{j\notin\{i_1,\ldots,i_{r-1}\}}w_j\right].
\tag{S4}
\]

分母随已选择集合改变。只保存无序集合时，其概率需要对允许顺序求和；记录真实顺序可以直接用扩展law。具体库的浮点及随机数实现仍须资格核对，S3不是该实现已经通过的证明。

取三个权重(θ,1,1)，抽两个不同位置，收益为位置1是否被选中。排除位置1只有两条有序路径，故

\[
J(\theta)=1-\frac{2}{(\theta+2)(\theta+1)},\qquad
J'(\theta)=\frac{2(2\theta+3)}{(\theta+2)^2(\theta+1)^2}.
\]

θ=1时正确导数为5/18。把两次选择误当独立且都用原总权重作分母，会产生score N₁−2/3，收益加权期望变成2/9。这是law错误，不是方差问题。

确定top-k与argmax采用另一个合同：严格排序不变的局部区域可以按固定分支求导，跨排序边界不能声称同一光滑公式。对连续潜变量，仅在有限访问点观察到严格 margin，不能排除整体支持上随参数移动的选择边界，也不能据此交换微分与积分；还须验证相应支配与边界条件。完全确定的离散token选择也不会自动提供非零无偏score梯度。可训练随机核与代理目标必须明确区分。

## 5. Merton式输出组合应落到实际动作

预算配置应针对可以实际执行的动作：骨干前向、一个block更新、某个decoder、评价或交付。共享骨干一次前向可能同时产生许多位置的logits；按最终写入token数线性分摊这项共同成本，会把没有省掉的计算误算为节省。

动作需要返回候选变化、联合概率合同、已付费用与剩余交付责任。成本核区分预处理、骨干、选择、codec、后处理、冷启动和排队，模型FLOP不能替代完整实测费用。若改变一个模态会改变其他模态logits，四个独立扩散时钟就不是自动成立的联合核。

先定义共同状态与合法动作，再做动态规划、actor–critic或完整轨迹梯度。只有额外的线性收益、二次目标和相应协方差结构，才可能推导出Merton式闭式配置；多模态骨干本身不提供这些假设。

## 6. 实现次序

第一阶段固定checkpoint做动作级推理接入，保持原采样语义及codec版本，记录完整计费窗口并核对交付和缓存有效性。确定sampler可以用于此阶段，但不能据此报告联合生成器的无偏梯度。

第二阶段建立可微训练路径，分别记录token、位置、转移、等待和停止的实际概率。连续计算保留梯度，离散选择用完整score或已证明的条件平均；回退不能静默混入同一law。最终推理核与训练核的差异需单列评估。

第三阶段验证跨模态一致性、任务质量、完整交付率、费用和尾延迟，并与固定预算、逐模态预算、强共享骨干固定策略、仅训控制器比较。当前359行已用开发集不能承担新的未见泛化结论。

HIA先承接类型化动作与预算合同、固定数值转换、调度停止及有等价依据的共享计算。大型backbone、codec、GPU核和反向训练仍需分别实现与测量；控制器能编译到HIA，不等于这些部分已被替代。

## 一手来源

[1] [Omni-Diffusion固定采样源码](https://github.com/MiG-NJU/Omni-Diffusion/blob/c4f4625f84197a72d556ea00f10e5b2775524252/omni_diffusion/models/dream/generation_utils.py)；[固定推理入口](https://github.com/MiG-NJU/Omni-Diffusion/blob/c4f4625f84197a72d556ea00f10e5b2775524252/tools/inference.py)。

[2] [Omni-Diffusion正式ICML2026论文](https://proceedings.mlr.press/v306/li26dv.html)；[作者权重清单](https://huggingface.co/lijiang/Omni-Diffusion/tree/main)，本次只观察清单，未下载权重。

[3] [NExT-OMNI正式ICLR2026论文](https://proceedings.iclr.cc/paper_files/paper/2026/file/ee60f53717bd9c2abdcca66dfbec65da-Paper-Conference.pdf)；[NExT-GPT固定README](https://github.com/NExT-GPT/NExT-GPT/blob/60d618b067ee4cb0d70e7075ae79852780b34fc2/README.md)。

S1–S4及两个反例是本文直接列出的解析推导。目前没有新增可执行数值检查或大模型实验。
