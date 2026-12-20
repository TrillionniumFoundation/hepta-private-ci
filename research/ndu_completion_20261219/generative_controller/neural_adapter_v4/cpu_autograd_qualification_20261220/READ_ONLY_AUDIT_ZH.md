# v4 生产函数的真实 autograd 资格：只读审计与独立 CPU 检查方案

## 结论与原件身份

冻结 v4 的静态梯度链没有发现本轮需要修改生产代码的错误，但仍有一项明确的实证缺口：原 `LOCAL_CHECKS.json` 写明 `actual_torch_gates_executed_locally=false`，七项已通过检查没有执行真实 Torch autograd。原 Colab 请求的历史执行/业务效果仍未完全可观察，不能从缺少结果推出“绝对未执行”，也不能据此声称原 `tensor_checks.verify()` 已通过。本目录只准备一个独立的 CPU 函数资格，结果必须另行命名。

本轮逐字读取的生产基准为提交 [918a6b0d6fa21008e44ad83b87f4c161dd3dad43](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/918a6b0d6fa21008e44ad83b87f4c161dd3dad43/research/ndu_completion_20261219/generative_controller/neural_adapter_v4)，训练 bundle 为 100,415 字节、SHA256 `e5aaefe5feccaf40b48d37f61f81ae8e3fb18b820c086ccb5026fe33cf9df0d1`。审阅包括 `policy.py`、`objectives.py`、`tensor_checks.py`、`test_protocol.py`、`cloud_runtime.py`、`cloud_support.py`、`LOCAL_CHECKS.json`、冻结 PLAN 与 BUNDLE_MANIFEST。

`PRODUCTION_MODULES.json` 从该训练 bundle 的 AST 字符串常量提取 `mask_fsa`、`adapter`、`objectives`、`policy` 四个完整原模块。每个模块的字节长度与 SHA256 均与原 BUNDLE_MANIFEST 一致。提取没有运行 bundle、没有提取训练标签、没有导入原 main 或云 runtime。资格脚本会再次检查完整 payload 和逐模块 SHA；它不改写任何原函数。

## 静态审计结果

### 可训练参数与冻结状态

`install_head` 先冻结模型全部原参数，再把原输出头包在新的 rank-4 模块中。只有 `lm_head.A`、`lm_head.B` 保持 `requires_grad=True`，模型及 backbone 处于 `eval()`。A 以固定 CPU generator 小随机初始化，B 为精确零，因此初始输出保持原 base logits，同时 B 可以取得非零梯度；两矩阵同时零初始化的死锁没有出现。原 head 如果与输入 embedding 共享底层参数，冻结遍历仍覆盖原参数；本次有限 CPU 模型不会据此宣称已验证 Qwen 的共享参数布局。

运行源在训练前后分别计算冻结参数字节身份，在每个更新和评估输出后检查冻结参数对象/版本、backbone eval 状态和所有原参数 `.grad is None`。这些是已写入冻结源的检查，并不等于当前已有执行通过回执。

### 条件 logits、dtype 和路径概率

每步 backbone 前向在 `no_grad()` 内，最后 hidden 被 `detach().clone()`；base head logits 也被 detach。原模型/hidden 使用 float16，A/B 与低秩修正使用 float32，完整合法集上的 `log_softmax` 使用 float64。梯度最终回传到 float32 A/B。`legal_logits` 对所有合法竞争 token 建图，而不是只给被选 token 加梯度。

采样使用 `logits.detach().double()`，随后保存同一份 live logits。八条路径全部固定之后，`committed_path_logq` 从这些 live logits 重算合法 log-softmax，并逐项要求与实际采样 log-probability 在 `1e-12` 内相符。因此 score 梯度无需通过离散 token 选择作 pathwise 反传；更早参数对后续离散前缀分布的影响由完整联合路径 score 表达。正概率/有限值检查会在合法概率数值下溢为零时失败，不把失去支撑的采样静默当成原目标。

`teacher_path_logq` 和采样 score 都对完整路径逐 token 求和，包含最终 EOS，不除以 token 数或缺字数。两个 EOS 均在合法终止集内；规范 NLL 指定其中一个 EOS，仍须保留它对全部终止竞争项的 normalizer。NLL 是一个规范 token 路径的条件 NLL，不能自动等同于聚合同字节文本全部分词路径后的 byte-marginal NLL。FSA 的局部合法 softmax 也不是未经证明的精确 Qwen Doob 条件律。

### 序列重建与 padding

当前生产代码是 batch size 1、无 padding 的增量前向。首步输入完整 prompt，后续每步仅输入上一个生成 token，attention mask 的长度按 token 个数增长。FSA 字节位置由 token payload 的字节数另行推进，多字节 token 不应让 token attention 长度跳跃。最后 EOS 被预测并计分，不再作为下一步输入。本轮静态检查中两种计数没有混用。

这种全一 attention mask 对当前无 padding 的单轨迹有效，并不构成未来批处理/padded batch 的资格。真实 Qwen `past_key_values` 的版本/后端行为仍需原模型门或单独资格；有限 CPU cache 只能核对生产函数的调用、重建与梯度接口，不能替代 Qwen KV-cache 实现。

32 条规范 teacher 路径只缓存冻结 backbone 的常量特征。继续 NLL 时重用这些常量是合法的，因为输出头参数不会改变给定 token 前缀下的冻结 hidden。NDU 每一步仍从当步参数重新采样，不复用旧参数轨迹当作新的 on-policy 采样。

### 两种递归效用近似、分组与优化器

固定八条路径的 self-normalized 系数为 `(W_i/sum W - 1/8)/rho`，`rho=2`，属于有限组数的有偏比率估计。M 臂系数 `(W_i-mean W)/7` 与完整 leave-one-out baseline 的 `(W_i-mean_{j!=i} W_j)/8` 等价；没有额外除以 rho 或再除八。两种系数均 detach。所有奖励相同的分支返回精确零系数。

采样结构是四个独立抽取的 context 组，每组两条条件独立路径；不能把它写成八个独立 context。M 的原始 score 无偏性质是在声明的联合 context/rollout 抽样律下成立；冻结的一次 seed/schedule 和有限 16 步本身不提供全 32 例目标的确定性收敛或全局最优证明。组内 LOO 伙伴不破坏无偏性，因为条件于共享 context，另一条路径的权重与该路径 score 独立，且条件 score 均值为零。

三个继续分支都从同一 warm 参数开始，使用独立新建 Adam，不继承 warm 动量；学习率、betas、epsilon、weight decay 和 clip 规则一致。已有分支内部的 Adam 动量仍可能让后来零梯度步产生参数移动，原 PLAN/回执已明确保留该区别。无偏声明只覆盖 clip 前原始 M 梯度，不能延伸为 clip/Adam 后更新无偏，也不能从两臂某一步方向相同断言算法相同。56 次更新、256 条采样、32 条 teacher 路径是冻结协议工作量，不是当前已完成训练的证据。

## 新 CPU 检查实际要关闭的缺口

`check_autograd.py` 使用原 rank-4 head、`frozen_feature`、`canonical_features`、`teacher_path_logq`、`rollout`、`committed_path_logq`、`risk_surrogate`、`make_optimizer` 和 `update`。只有冻结特征模型与 tokenizer binding 是明确标记的合成 fixture：词表 12、hidden 3、A/B 总计 60 个标量坐标，backbone float16、adapter float32、normalizer float64。

四条固定路径包含多字节 token、两种 EOS、长度三与长度五的 token 路径以及相同输出字节的不同分段。八条固定 seed 的实际生产 sampler 路径进一步检查“采样使用的 logits”和之后 score 的计算图。独立参考以 Python 标量运算计算所有合法 logits、完整 normalizer 和 A/B 导数；它不调用 Torch/autograd 或生产 score/系数函数。中央差分仅用于该独立实数有限模型，避免把 float32 参数量化噪声误当成导数错误。

另一个二 context、每 context 二结果的小模型完整穷举 `8^4=4096` 个联合四组批次。每个批次确实调用原生产 surrogate；批次概率作为 detach 的数值权重求期望。M 原始 autograd 期望梯度与独立精确 M 目标导数及其中央差分比较；SN 只与它自己的有限批期望比较，并报告相对 `grad(log M/2)` 的偏差，不能为了获得相等而对其概率权重再求导。

优化器资格分别检查两个常奖励 fresh-Adam 情形、普通 NLL 第一步和预先固定的放大 NLL 数值 fixture，以覆盖非零更新与 clipping。放大 fixture 只是 `update` 数值边界检查，不是新训练臂或原实验超参数修改。所有 tolerance、seed、fixtures 和失败规则在执行前固定。

## 环境与待保留的边界

本地两个 Python 没有 Torch。对已配置 Desktop、ai395、ROG、mac/main 的默认/PATH 和常见 venv/conda 根所做的有限只读元数据检查也未找到 Torch；这不是全盘不存在结论。Desktop 的独立 preflight 观测约 140.8 GB 可用空间、Python 3.12.3、venv/ensurepip 与 pip 24.0。根代理已授权在全新独立目录安装官方 CPU wheel `torch==2.14.1`，以及原函数哈希所必需的 `numpy==2.4.6`，不改系统或共享环境、不安装 CUDA/torchvision、不下载模型。

安装记录与资格执行分开保留。新资格要求实际 Torch 版本与预先保留绑定一致，并要求 `torch.version.cuda is None`，不能把 CUDA build 隐藏 GPU 后冒充 CPU wheel；更不能把 CPU 函数通过写成原 `2.14.1+cu130`/T4 门通过。源码与协议先外部发布，再进行唯一新 CPU 资格执行。失败和未知中断照实保留，不改 tolerance、不挑 seed、不覆盖原结果。

即使新 CPU 资格最终通过，原完整 `tensor_checks.verify()`、真实 tokenizer admission、随机 Qwen gate、公有 Qwen 权重的实际训练、四份 adapter checkpoint 和 384 次评估仍需各自独立证据。这个检查关闭的是“生产函数的有限 autograd 图尚无实测”缺口，不是全模态模型、encoder、全局最优或原云执行的闭合。
