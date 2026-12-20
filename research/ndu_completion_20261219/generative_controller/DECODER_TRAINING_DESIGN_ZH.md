# Decoder 参数更新的下一层实现

此设计接续 `continuation_theory/TRAINABLE_MASKED_NDU_GRADIENT_ZH.md`。当前已完成的实际优化对象是 continuation critic；这里要新增可改变生成分布的 decoder 参数更新。本文仍是开发设计，执行用的完整 PLAN、源身份、原件容量和验收结果将另行冻结，尚未启动训练。

## 1. 固定一个可核对的参数子空间

第一步在 Qwen3-0.6B 的输出线性层加入低秩增量，保持基础模型和词嵌入冻结。固定模型配置的 hidden size 为 1024、vocabulary size 为 151936，且原始输出权重与词嵌入绑定；Transformers 4.51.3 的实现把 decoder 的最后隐状态传给 `lm_head`。[固定配置](https://huggingface.co/Qwen/Qwen3-0.6B/raw/c1899de289a04d12100db370d81485cdf75e47ca/config.json)与[固定版本实现](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/models/qwen3/modeling_qwen3.py)提供这些接口依据。

采用独立的 \(BAh\) 增量，不改写或合并基础张量，避免输出头改动意外改变输入 embedding。A 以固定种子非零初始化，B 初始为零。优化器只接收 A、B；执行记录保存完整形状、dtype、参数数量、初始及更新后的 adapter 身份。该阶段明确是 decoder 输出层的参数训练，并不据此宣称 transformer 全参数或 encoder 已训练。

冻结 transformer 的条件隐状态允许对采样路径保存隐状态后回放输出头梯度：给定同一 token 前缀，隐状态不依赖 A、B，路径概率对 A、B 的导数由输出头直接计算。保存采样时实际使用的隐状态、合法 token IDs、选定 token、log probability、参数版本和终端评价，避免用不同的 teacher-forcing 数值路径冒充同一次 on-policy 概率。采用的 head 算术应单独固定；零增量基线也必须使用相同算术。

## 2. 训练分布与推理对照

训练使用完整 FSA 合法支持上的固定温度 softmax，关闭 top-k/top-p 等会随参数改变支持的截断。FSA、tokenizer 与终止规则沿用经真实 tokenizer 准入后的准确版本；所有合法概率的有限性和浮点下溢都要检查。结构可行性由 FSA 维护，学习目标负责缺失内容的质量。

每个 NDU 更新先从 32 条训练输入的均匀分布独立选取 x，再在同一个参数版本下采样两条独立轨迹。两条路径完成后才允许更新；选样 RNG 与两条采样 RNG 分开记录。使用

\[
\widehat L=\tfrac12\operatorname{stopgrad}(w_1-w_2)
             (\log p_\theta(z_1\mid x)-\log p_\theta(z_2\mid x)),
\quad
w_i=\exp[-(q_i-\eta n_i)]
\]

的梯度最小化全局指数矩，其中 \(\kappa=1\)、\(\eta=1/256\)，n 含终端 EOS。质量 q 复用已冻结的原始 byte 编辑质量；不清洗、不投影、不修改参考答案。两条路径相同、质量差为零、梯度为零都必须完整保留。

这里 `stopgrad` 的用途是实现固定终端评价的 score 梯度；它不能使相关路径自动独立。相同 seed 的两次输出不能代替训练配对。测试时可以给不同方法使用事前固定的配对种子，因为那是比较设计，不是 T3 梯度的独立性前提。

## 3. 先把比较对象固定

比较需要共同的监督 warm start，并保留原始零增量模型。随后从同一 warm checkpoint 分出三个分支：保持不更新、继续监督、全局指数 NDU 更新。继续监督与 NDU 使用相同的训练输入选择序列和事前固定的名义更新预算；实际采样、forward、backward 和 wall time 分别报告，不能把相同更新数称为相同计算量。

监督项使用完整合法支持上的目标路径对数似然。固定 tokenizer 对真实目标的编码必须先经过 FSA 回放、whole-output 字节验证和终端 EOS 检查；不存在可验证路径时在训练前失败，不能临时换成字节级标签或修改任务。监督路径长度与随机采样长度不同属于真实方法差异，应报告。

超参数、保存 checkpoint 的时点、校准选择和最终停止规则在源码运行前写入独立 PLAN。若执行资源不允许全部声明分支完成，应保存不完整记录而非删去成本或只汇报最有利的分支。校准只能使用 calibration 标签；封存测试标签始终由独立评分接口持有。

## 4. 参数与成本的原件关系

每个更新应保留选中训练输入、两条原始 token 路径、全部终端质量与费用、同参数回放概率差、loss、梯度范数、优化器设置、实际参数身份和异常情况。原始/暖启动/各分支所有声明的 checkpoint 必须保存；未保存的中间参数只能称有身份日志，不能声称已有完整逐步重放原件。

采样和概率回放须明确使用同一精度、设备、温度、合法支持及有效参数。浮点差异阈值必须由实现前的数值契约固定；不在看见结果后更改。模型下载、CPU/tokenizer 验证、基础权重检查、预填充、采样、头回放、反向、更新、checkpoint 和 provider 生命周期均入账。

实际执行优先沿用 heptaruntime 的 Colab/Kaggle 通道。先完成真实 tokenizer 和当前 constrained96 的准入修复，再冻结此训练层的源与有限运行预算。基础模型失败、参数未变化、任务分数未提升和 NDU 未胜过继续监督都属于应保留的结果。

## 5. 后续扩展的明确接口

输出头训练闭合后，可把相同全局目标传到后续 transformer adapter，再到真实多模态 encoder；每一层分别报告被更新的参数范围。音频、图像、视频还需要各自的可观测轨迹概率或可微路径、模态任务评价和时间对齐，不能把文本梯度公式直接写成四模态训练已实现。

HIA 可承接固定形状的低秩矩阵算子、合法支持、状态与预算更新，以及已冻结小控制器。其数值一致性和实际运行性能需要独立原件核对；语言替换本身不解决终端质量、信息丢失或概率估计误差。
