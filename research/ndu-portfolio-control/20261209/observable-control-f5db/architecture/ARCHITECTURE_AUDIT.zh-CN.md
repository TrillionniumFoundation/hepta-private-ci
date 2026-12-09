# 本次源码审阅：全模态 foundation model 与现有 Hepta 研究原型的距离

此记录来自实际源文件读取；不把所有树文件hash核对说成全部代码已语义深审。
主线读取基准 494689d10dde0883f9140b9ed6c42f1c97833fac（root另做当前远端确认）。
研究读取基准为 B388 numerical-v5保留source、当前B388报告与SOURCE_MANIFEST；末尾给逐文件SHA256。

## 主线架构

- hepta-neuron/multimodal_stem.rs 对已有Q24 feature向量做有界仿射投影，缺失mask和身份绑定明确；它本身不从原始语言、PCM、图片、视频学encoder。
- shared_encoder.rs 的SharedEncoderDriver接口和一次编码Arc共享可被真实driver接入；主线已读实现/测试里主要是Fake/Bad测试driver，接口的存在不证明模型接通。
- hepta-ndu/recursive.rs 的evaluate_recursive_utility是最多512事件的零噪声路径回推 U_k=project(instant_k+discount_k U_next)；没有条件分布求期望，也没有对动作取最优。
- modality_portfolio.rs 的MP1拥有预算、版本和latent摘要，比较外部提供五动作值；总351232 MACs，init3584，末端decoder预留330240，最多2 refine。它没有学习这五个Q值或执行神经forward。
- continuous_time.rs提供时间/checkpoint合同，不是使离散Hepta核自动满足semigroup的数值solver。
- covariance/conditional_moments可复用，但只对注册样本计算条件矩和解线性方程，不能证明条件law已经识别。

## actual sampled V3/numerical V5

- 真实小生成器，非只打分表：32维context与shared、4x32模态slots、含content/voltage/adaptation/event的持续Hepta状态，7动作shared/image/audio/video/text/verify/stop，真实PNG/WAV/APNG/text写出及读回。
- model.py固定image=3x16x16；audio=1024；video=4x3x16x16；text为两个categorical head(63,17)。它不是开放词表autoregressive语言decoder或长音视频codec大模型。
- 输入token embedding词表128。生成器的原text编码是token向量mean；controller full_public另有有序one-hot+length，不能混淆控制器有次序与内容生成器有次序。
- word-order研究已做可选linear_position pooling、11个GRID整片留一；不是本轮新发现。该低维加权平均仍会发生更长序列碰撞，不等于充分语言记忆。
- 原始模型image和audio encoder是flatten后线性+Tanh；video以同图像encoder后再fusion；四输出头是小dense MLP或affine。
- sampled core明确只接受CPU float64、显式或owner-owned RNG；现profile没有GPU fused kernel/半精度/多机并行训练接口。
- 每步末端reset不同于真实连续事件时刻reset；B388另有标量event-time研究，尚未给整耦合网络替代证据。
- Budget代码保证的是注册服务credits与STOP/delivery保留，physical_time_hard_bound=false，不能当作真实GPU latency上界。
- 新CommonPrimal接口修的是训练/推理模式造成数值接受域分叉；不自动补出大模型规模、序列语义、GPU效率或NDU训练质量。

## 现有证据应如何描述

旧主报告32端点退化是早先正式研究；最新BLOCKERS_B388/ DESIGN_AND_AUDIT后续8端点240更新低LR CV两seed已有joint risk下降，raw及高LR保留负结果。不能只引用旧失败当最新现状。
动态actor108分片480更新完成，但live状态相对完整历史或强固定STOP的joint优势未建立。
冻结输入程序/概率头在560条件集的组合优化正结果，不等于真实中间反馈有效，也不是自然开放输入泛化结论。
RR constrained NDU最新v1完成首30真实更新后因TorchVersion序列化失败，完整960更新未完成；v2另目录在继续，不应重复造修复。
纯数学STOP+positiveRR及joint NDU/risk gate已有对应新神经接线在另线程开发，避免重复覆盖。

## 促进原目标的实施次序

1. 共同primal law与显式梯度资格，保证被训练和被评价的是同一生成过程；当前本轮已经做独立profile及云资格。
2. 继续已存在RR constrained training v2和独立risk/NDU候选接纳，保留失败与未获确认状态。
3. 对同一公开信息集做fixed、root-conditioned、history-conditioned、true feedback四组比较，找到有可量化信息价值的真实任务；不把根路由收益算成中途反馈收益。
4. 升级encoder序列/时间记忆和跨模态codec，先保持Hepta核心与NDU评估可比较，再扩width/长序列。固定模板头可验证控制定理，无法承载开放语言目标。
5. 实现batch/GPU可重放核与原CPU reference对照，记录真实算时/内存/能耗；整个运行时成本进入global NDU。


## 新增内容摘要碰撞见证

令A、B为两个不同token，线性位置pooling按位置1,2,3,4加权再除以10。
ABBA中A位于1、4，B位于2、3；BAAB中A位于2、3，B位于1、4。
两序列对A、B的权重总和均为5，所以对任意embedding e(A),e(B)，
两者的摘要都恰为(e(A)+e(B))/2。相同的其他模态输入经此内容encoder
得到相同context与初始slots；它无法仅靠这个摘要辨认两种次序。

这不证明full_public整个控制器状态相同：full_public保留位置one-hot和长度，
所以其actor仍可看到两序列不同，并可能通过不同动作把次序信息送入内容过程。
见证针对linear_position内容摘要本身，不能扩张成整个agent不可区分或收益不可能。
下附exact_order_collision.py用Fraction验证每token精确系数，不运行NN也不声称模型收益。

## 实际读取源身份

```json
{
  "model.py": "dcc20924b31d5bae40609c67b464f0662c0e6c492ba8500e14326b09ec29555e",
  "model_v3.py": "edabac8d4050737483a87a13a47f0b76a5953c405866ac1c1d0236cf2e4fdc44",
  "sampled_model_v3.py": "6060de942efb9a459f95ad7ff99bf341942f5ec60fe4a627fb3ffe7be47b1980",
  "sampled_hepta_core_v3.py": "022ac6219a6bf566f7602a1dccf095ac486b3b112d62624d6da73c5000047c2f",
  "sampled_hepta_inference_v3.py": "7d0cc6eb490ab2e274e63c6987cd2af8abd4a224eb8291b3dff7777374e24697",
  "sampled_hepta_torch_logmass_v5.py": "a6a0e52efee1692cdc0beb598d71160f237ee00421cbfa730695847c2c9f6672",
  "budget_v3.py": "4f7c00459ba7fa6607f560d131184539277ada9252e1f53afbe746100382913a",
  "sampled_runtime_v3.py": "aa88876ae3937f58a54842886217b381079b3ebed9ad1a28e72bb3097f385788",
  "observable_codec_v3.py": "fbf7c0b0561d6cd0c38e606f3475b40f526e629dc8a17e1e7a02e090c512ca33"
}
```
