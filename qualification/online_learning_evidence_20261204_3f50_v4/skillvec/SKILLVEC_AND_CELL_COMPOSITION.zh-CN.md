# SkillVec 对 Hepta 的价值：可复用更新与有条件的组合

本轮状态：官方论文与固定作者源码静态审阅；仅执行一份自行编写的精确代数检查。未导入或运行作者程序，未下载权重，未进行模型训练或推理。

## 1. 证据边界

官方主源：[SkillVec, arXiv:2612.02295v1](https://arxiv.org/abs/2612.02295v1)，2026-11-30。作者研究同一基底上的独立技能适配器，合成阶段无需联合再训练；技能适配器本身仍通过 LoRA 梯度训练。论文在所测技能组合上取得改进，也明确保留冲突技能、跨架构/版本迁移和更复杂推理技能的开放问题。不能把“独立训练后可以相加”扩大成“任意模型的长处可以无损相加”。[方法、训练与限制](https://arxiv.org/html/2612.02295v1)

作者仓库固定为 `Rituraj003/SkillVec@25c5993fc238acd9d03c87f7cd816edfc1f3dede`，tree `c404326b833b9192932507730d41d83e9a3131aa`，提交日期 2026-11-30 07:39:10Z。完整树元数据 63 条、50 个 blob。本次取回并全文审阅 11 文件、88,115 字节，逐正文重算 Git blob 和 SHA256；清单见 `SOURCE_IDENTITIES.json`。作者 README 给出与论文代码一致性的声明，本次未拿到全部对应运行凭据，不能把这些声明记为本项目复现 PASS。

## 2. 实际更新是什么

作者 `skill_vector.py` 从每个技能的多次 LoRA 训练取出更新，先保留共享输出子空间，再剔除对基底公共输入子空间的响应。记公共输入基为 P、技能输出基为 Q_s、该技能多次更新均值为 D_s，则

\[
C_s=Q_sQ_s^\top D_s(I-PP^\top),\qquad W=W_0+\sum_s C_s.
\]

实际实现通过小矩阵 QR/SVD 构造子空间，没有必要显式分配输出维度平方的大投影矩阵。`lora.py` 将 alpha/r 吸收入左因子；`combine.py` 通过拼接左右因子表达各更新的和。它检查模块集合和维度，适用的是共享坐标定义的更新，不是把不同架构的任意同形矩阵混起来。

[skill_vector.py](https://github.com/Rituraj003/SkillVec/blob/25c5993fc238acd9d03c87f7cd816edfc1f3dede/src/skillvec/skill_vector.py) · [lora.py](https://github.com/Rituraj003/SkillVec/blob/25c5993fc238acd9d03c87f7cd816edfc1f3dede/src/skillvec/lora.py) · [combine.py](https://github.com/Rituraj003/SkillVec/blob/25c5993fc238acd9d03c87f7cd816edfc1f3dede/src/skillvec/combine.py)

`common_inputs.py` 实际访问冻结基底的激活，并非从权重文件名猜出 P。它按模板槽位累计各线性模块的输入，结合工具对话的整体均值求正交基。作者参考方案包含 100 个指令回复和 1,000 个工具对话的两个截点；源码对缺少可见模板位置的普通渲染可能跳过，对工具渲染仍计算整体均值。可见的一次 TypeError fallback 可能再次调用网络，因此应记录实际模型调用，而非假设每条记录永远恰好一次前向。

[common_inputs.py](https://github.com/Rituraj003/SkillVec/blob/25c5993fc238acd9d03c87f7cd816edfc1f3dede/src/skillvec/common_inputs.py) · [plain_replies.py](https://github.com/Rituraj003/SkillVec/blob/25c5993fc238acd9d03c87f7cd816edfc1f3dede/scripts/reference/plain_replies.py)

## 3. 为什么这不是全程无 BP，也不能只报“合成秒数”

`train.py` 实际建立 PEFT LoRA 模型，启用梯度、梯度累积和 checkpointing，调用 Transformers Trainer 进行 assistant-token 交叉熵训练。它验证训练/验证分组不重叠、数据身份、tokenizer 资产和已保存适配器回读；这些检查有意义，但训练仍然存在。

公共输入 P 也有基底回复生成、激活统计及存储成本。技能合成可以复用同一 P，但基底/模板/输入解释改变后不能直接假设旧 P 仍有效。三次训练的共享方向平均额外消耗训练资源；它可能改善可靠性，不能在“无需再训练”的措辞中被省略。

[train.py](https://github.com/Rituraj003/SkillVec/blob/25c5993fc238acd9d03c87f7cd816edfc1f3dede/src/skillvec/train.py) · [models.py](https://github.com/Rituraj003/SkillVec/blob/25c5993fc238acd9d03c87f7cd816edfc1f3dede/src/skillvec/models.py)

对 Hepta，公平总账应区分：首次公共基底统计、多次技能学习、技能向量提取、联合保留测试、权重物化、部署推理、每个消费者的当前授权检查。增量复用很有价值，但只有实际发生的复用才能摊销前期开销。

## 4. 本次独立证明：保护公共子空间不足以保护其它技能

下面反例针对“只要投影过就一定可以无损相加”的普遍命题。它不否认论文所测数据上的正面结果，也没有用玩具模型替代真实效果评测。

输入空间为三维，公共方向 P=e_1。两个任务使用不同输入 x_1=e_2、x_2=e_3，目标分别为两个 one-hot 动作 y_1=(1,0)^T、y_2=(0,1)^T。基础更新为零，两个独立技能为

\[
C_1=\begin{bmatrix}0&1&3\\0&0&0\end{bmatrix},\qquad
C_2=\begin{bmatrix}0&0&0\\0&3&1\end{bmatrix}.
\]

两者都是秩一更新。选择 Q_1=(1,0)^T、Q_2=(0,1)^T，它们的输出方向甚至彼此正交。每个技能都满足 C_sP=0，也满足投影公式 C_s=Q_sQ_s^T C_s(I-PP^T)；取多份相同更新的训练结果均值亦满足这一代数形式。各自用于自己的任务时，C_1x_1=y_1、C_2x_2=y_2，误差为零。

然而合成后的结果为

\[
(C_1+C_2)x_1=(1,3)^T,\qquad
(C_1+C_2)x_2=(3,1)^T.
\]

两条任务的 argmax 都反转。两个任务总平方误差从零基底的 2 增至 18。所有展示的权重与输出数值都在 ±8 内，可以精确表示为 Q24；这不是由浮点误差造成，也没有给两个相同输入安排互相矛盾的标签。

原因非常具体：C_sP=0 只约束公共子空间；其它技能的输入不必属于 P。对旧技能真实特征集 X_t，要得到线性输出不变，仍需检验新增更新在这些特征上的作用 C_sX_t，而非只检查 C_sP。非线性多层网络还要考虑前层更新改变后层实际输入；旧基底下的静态投影不能自动给出整网不变证明。

如果有可靠的输入条件路由，x_1 只使用 C_1，x_2 只使用 C_2，这个反例可以被解开。但这里的路由是我们明确给定的数学规则，尚未学习、更不是免费获得的生产组件。它必须有可辨别的真实输入、正确任务归属、独立验收和预算；若所有输入早已被无序直方图压到同一等价类，路由本身也无法补回丢失的信息。

## 5. 可组合不等于容量与延迟不变

上述和在第2、3列的 2×2 子式为 -8，秩确为2，不能一般地压回秩1且保持全部数值。作者 `combine.add` 保留拼接因子，表达秩上限随技能数累加；6 份秩16向量给出秩上限96，实际代数秩可能更低。

若运行时保留因子，存储与算术成本随总秩增长。若提前物化到同形 dense 权重，部署矩阵形状可保持不变，但仍支付提取、折叠、写盘与联合验收成本；旧 dense 权重与历史更新的追溯也要另计。

实数相加的交换性也不等于有限精度位级一致。独立检查中，float32 的 `(2^24+1)+(-2^24)` 与 `(2^24-2^24)+1` 分别为0与1。作者实际 `materialize.py` 采用 float32 更新及加法再转回基底 dtype，而另一个 `merge_into_weights` helper 的转换顺序不同。应按真实部署路径测量，不把代数式当作所有执行路径的逐 bit 承诺。

[materialize.py](https://github.com/Rituraj003/SkillVec/blob/25c5993fc238acd9d03c87f7cd816edfc1f3dede/src/skillvec/materialize.py) · [combine.py](https://github.com/Rituraj003/SkillVec/blob/25c5993fc238acd9d03c87f7cd816edfc1f3dede/src/skillvec/combine.py)

## 6. 要接入去中心化 Cell，还缺哪些执行约束

这些是本次根据源码提出的 Hepta 集成条件，不是作者对生产协议的承诺。

**同基底身份必须可检验。** `models.py` 固定模型 revision 并检查架构/投影库存；但合成命令主要读取因子、模块与形状。`cmd_extract` 记录公共输入文件路径，未记录其正文字节 SHA；`cmd_add` 复制第一份适配器配置，没有把不同来源基底的全部正文字节身份进行相等比较。`materialize` 最终 receipt 记录基底路径和文件名，不能据此推导完整基底文件 SHA 已检查。研究者控制的正确目录可以满足假设；不可信远端上传不能仅靠同形矩阵满足它。

[cli.py](https://github.com/Rituraj003/SkillVec/blob/25c5993fc238acd9d03c87f7cd816edfc1f3dede/src/skillvec/cli.py) · [models.py](https://github.com/Rituraj003/SkillVec/blob/25c5993fc238acd9d03c87f7cd816edfc1f3dede/src/skillvec/models.py) · [materialize.py](https://github.com/Rituraj003/SkillVec/blob/25c5993fc238acd9d03c87f7cd816edfc1f3dede/src/skillvec/materialize.py)

Hepta 的兼容描述至少应绑定实际基底、编码器执行状态、tokenizer/模板、目标模块与坐标解释、P 的真实来源/正文、dtype与取整规则、任务/目标法则、授权消费者以及当前父版本。不能先相信调用者声称的摘要，再把比较字符串的成功当成真实模型绑定。

**独立训练不能省略联合验收。** 每个 Cell 的局部进步不足以证明合成改进。除了各技能保留，还需交叉任务、真实联合工具执行、OOD、成本和拒绝行为。新增用户数量、更新数量与新增有效信息不是同一个指标。相同轨迹换成新的表示、父版本或训练尝试，也不能自然得到新的 useful-work 信用。

**训练许可、合成许可和使用许可要分开。** 当前 Memory Replay 允许读取来源，不自动允许改任意模型；同样，复制一份已合成权重不保证消费者仍有当前使用许可。原始行、模型更新、部署、撤回与奖励必须分别关联实际拥有者，保留未知提交状态。

**源码可得不等于完整复现实验可得。** 此固定提交 README 明确列出尚未包含的工具测试保留行、100 个保留指令、排除服务器名单和部分数据构建流程。它们不能由随手抽样替代后继续宣称复现了原结果。本轮没有为这些缺口编造数据。

[README](https://github.com/Rituraj003/SkillVec/blob/25c5993fc238acd9d03c87f7cd816edfc1f3dede/README.md)

## 7. 本轮实际运行凭据

自编 `verify_projection_composition.py` 使用 Fraction 精确运算和标准库 float32 转换，一次完成22项检查。墙钟 0.0005795979959657416 秒、CPU 0.0005499859999999954 秒、进程峰值 RSS 9984 KiB；这些是本次极小代数检查的数值，不是任何训练或推理速度。

`SKILL_COMPOSITION_EXACT_RESULTS.json` 记录完整矩阵、输出、SSE、秩子式、浮点反例、脚本 SHA 与执行范围。没有运行作者测试、Torch、模型或 native Cell/HIA；也没有将本反例归纳为“所有 SkillVec 合成都失败”。本轮闭合了一个具体推论缺口：公共子空间保护与输出子空间一致性，不足以单独保证每个技能在合成后保留。
