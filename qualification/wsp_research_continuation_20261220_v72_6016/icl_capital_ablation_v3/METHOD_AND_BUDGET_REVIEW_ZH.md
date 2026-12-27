# 同一 2,688 标量支持上的八子集消融与固定梯度对照

## 状态与实验问题

这是一个已完成源码审阅、尚待真实云执行的 Qwen 实验。源闭包、机器协议与五项离线检查已经完成；**尚无目标模型或梯度臂质量结果**。本地没有 torch，不能把解析或数学检查写成实际训练通过。正常云执行时先运行单列成本的 CPU autograd 接口资格，再运行真实 Qwen 九臂比较。[协议](PROTOCOL_FROZEN.json)、[源码](source/icl_replay_worker.py)、[离线结果](qualification_v1/RESULT.json)

V2 固定作者补丁在四格式的主指标为 103、82、10、92 / 114；QA 的 82 个正确中，严格首行完整别名匹配为 26。这次要区分 gate、up、down 的单独贡献与交互，并比较同一支持上的一个预定梯度方案。使用已知支持和补丁，不重演作者 44 次历史搜索；不能声称完整发现成本匹配，也不代表最佳传统训练方案。[V2 原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/09b8b6a27c3d4c816a0cbe8bff95602bdf9a5bb1/qualification/wsp_research_continuation_20261220_v72_6016/icl_capital_replay_v2/artifacts/RESULT.json)

## 固定模型、数据和九臂

模型仍为 `Qwen/Qwen2.5-0.5B@060db6499f32faf8b98477b0a26969ef7d8b9987`；原 safetensors 988,097,824 B，SHA-256 `88c142557820ccad55bb59756bfcfcf891de9cc6202816bd346445188a0ed342`。加载后要求 494,032,768 个唯一 FP32 参数，逐张量规范摘要与 V2 的 `391f1d1d5d2e6930719cf3bd8f7c24799837b15403a725b3560179a500475ca1` 相同。使用同一 train16/dev30/test114 分割；训练仅用 train16，测试是已曝光的同 114 行。[冻结身份](PROTOCOL_FROZEN.json)

支持固定为第 14 层 unit4234：gate 行、up 行、down 列，每组 896 标量。三 bit 顺序为 `(gate,up,down)`，子集按 `000` 至 `111` 顺序执行，再运行 `adam32_lr001`。每臂都从原 FP32 权重开始，分别评估 `train`、`qa`、`arrow`、`word_answer` 四种 zero-shot 模板；`000`、`111`、梯度臂另做同 24 个 WikiText 窗口。每臂最后原字恢复，再生成主格式 114 行，与初始基线的 token 和原文本逐项比较。5,130 条保存序列包含重复条件与恢复检查，不是 5,130 个独立测试样本。

不增加 16-shot、train/dev 生成评估，不根据分数选择臂、模板或顺序。沿用原作者长度函数及原 160 项规范答案长度元数据，并硬性断言 V2 的 `max_new_tokens=8`；这不是新的 dev 正误调参。生成保留 batch32、贪心、left padding 和原作者评分。[生成复用资格](qualification_v1/RESULT.json)

## 真正相同的稀疏参数支持

设完整原参数为 \(w_0\)，指定坐标集合为 \(S\)，\(|S|=2688\)。三个可学习向量组成 \(s\)，初值为原切片。每次梯度 forward 的有效参数为

\[
w(s)_i=\begin{cases}s_j,&i=S_j,\\(w_0)_i,&i\notin S.\end{cases}
\]

实现用 out-of-place `index_copy` 替换三张量内的指定坐标，再用 `torch.func.functional_call` 调原模型。全部原模型参数保持 `requires_grad=False`，优化器只接收三个长度 896 的 FP32 叶向量。每个 forward/backward 后核对原参数与缓冲区对象绑定、版本、原参数无 `.grad`。训练后把向量写回同一原模型支持，再做真实生成与 PPL。[坐标实现](source/sparse_support.py)、[完整训练实现](source/icl_replay_worker.py)

实数计算下，若 \(P\) 为这些不重复坐标的注入矩阵，则 \(\nabla_s\mathcal L(w(s))=P^\mathsf T\nabla_w\mathcal L(w(s))\)。这是坐标参数化的链式法则，并非全局最优证明。机器执行使用 FP32 和 autograd；每步保存参数、裁剪前后梯度、Adam 双矩的原字，并核对功能初值与原模型、功能终值与实际写回模型的完整 teacher logits/loss 摘要相同。代码不把理想实数关系当作机器字节证明。

官方 `functional_call` 支持给定参数字典与原绑定语义；这里使用 `tie_weights=True, strict=False`，只替换三个完整张量，不新增持续挂载模型层。`index_copy` 为 out-of-place 复制，因此支持之外不做数值加减。[PyTorch 2.14 functional_call](https://docs.pytorch.org/docs/2.14/generated/torch.func.functional_call.html)、[index_copy](https://docs.pytorch.org/docs/2.14/generated/torch.Tensor.index_copy.html)

2,688 个优化器坐标并不代表只计算 2,688 个数。真实 Qwen 前向、下游反向和临时完整张量梯度仍有成本；34 次功能调用物化三个权重矩阵，对应 1,778,122,752 B 的完整矩阵复制量。GPU 峰值、实际 forward/backward/optimizer、同步墙钟及 CPU 时间全部计入，不把稀疏支持误写成稀疏计算量。

## 唯一固定梯度方案及目标 token

Adam 固定 32 步、学习率 0.01、betas `(0.9,0.999)`、epsilon `1e-8`、weight decay0，全局梯度 L2 clip1.0。`amsgrad/foreach/fused/maximize/capturable/differentiable/decoupled_weight_decay` 明确关闭。无 scheduler、早停、重启或学习率搜索；每步同 train16，累计 512 次训练样本呈现。此处只有一个事先声明的基线点，不能据其结果否定所有梯度训练。[协议](PROTOCOL_FROZEN.json)、[Adam 官方参数](https://docs.pytorch.org/docs/2.14/generated/torch.optim.Adam.html)

输入为原主模板 `Input: {x}\nOutput:`，目标是一个 ASCII 空格加第一个认可答案，不加入 EOS 或换行。分别分词 prompt 与完整 prompt+target，`add_special_tokens=False`，断言完整序列前缀 token 与 prompt token **完全相同**；若不一致就记录失败，不用字符长度猜 mask。prompt/right-padding labels 为 `-100`，只对真实答案 token 计算原模型的因果 shift 与交叉熵。损失是整个 batch 的答案 token 均值；不是国家等权均值，也不训练其他别名。完整输入、目标、labels、mask 都保存。

模型保持 eval、无 dropout；训练调用开梯度，`use_cache=False`，teacher 显式 right padding，生成仍为原 left padding。原作者宽松别名前缀评分保持主指标；严格首行别名全串、严格完整生成全串只作预定次级描述，不用于选臂。teacher CE 与生成正误不是相同目标，报告会保留这个差异。

## 回滚与支持外保护

活跃子集只允许开启 bit 对应切片变化。未选张量必须整体匹配原摘要；已选张量在只读副本里恢复原切片后，完整张量摘要必须等于原值。其余所有参数、缓冲区、别名关系必须不变。梯度臂允许相同三切片，实际改变的存储字数和 delta 范数如实报告，不预设每个坐标都改变，不做事后范数匹配。

每臂用原字覆盖恢复，随后完整哈希和 114 行 token/文本复核；最后再完整核验一次。成功路径 20 次全参数哈希：初始1、活跃9、恢复9、最终1，原字扫描 39,522,621,440 B；另有 15 次已选张量保护哈希，261,488,640 B。源和运行时映像哈希另计。失败路径最多 22 次完整哈希尝试，不无限重查。

`MODEL_STATES.jsonl` 每行≤131,072 B，正常18行，失败上界最多20行仍小于4MiB。生成四个分片各≤4MiB；`EDIT_SLICES.bin` 成功为215,040B，32步六类训练原字状态为2,064,384B。完整检查点不重复作为产物输出，摘要证据与真实切片证据明确区分。所有臂都恢复，不因分数提高部署权重；失败保留原异常、恢复异常和全部成本。

## 总预算与口径

| 项目 | 固定值或上界 | 推导/边界 |
|---|---:|---|
| 保存生成序列 / batch | 5,130 / 180 | `9×(4×114+114)` / `9×(4×4+4)` |
| 生成根模型 forward | ≤1,440 | 180 batch×8 token，EOS可更早结束 |
| PPL forward | 72 | 三臂各24窗，512 token/窗 |
| teacher forward | 36 | 原基线1+功能初值1+更新前32+功能终值1+写回终值1 |
| 目标总 forward / backward / optimizer | ≤1,548 / 32 / 32 | 分别记录开始、返回和失败 |
| CPU小型接口资格 | 3 forward、2 backward | 0 optimizer；合计全部模型≤1551前向/34反向 |
| 根模型输入 token槽 | ≤437,958 | `5130×71+72×512+36×16×64` |
| 根模型 forward 行 | ≤41,688 | `5130×8+72+36×16` |
| 传入 attention-mask 槽 | ≤2,807,064 | `5130×(8×64+28)+36×16×64`；PPL不传mask |
| 公共资源 GET | 19次；完成共1,000,510,922B | 每项一次；不含PyPI/控制面网络量 |
| 依赖安装 | 一次、≤100秒 | 原隔离no-deps/no-cache/only-binary/零重试 |
| 云预算 / 新工作 / 恢复 | 600 / 530 / 580秒 | 原正式public-ML档，不扩展科学预算 |
| worker supervisor | 585秒+5秒中断宽限 | V2原AST不变 |
| GPU allocated/reserved峰值观察门 | 10/12GiB | 操作边界及终态核验，不是瞬时硬隔离 |
| host RSS峰值观察门 | 12GiB | 先尝试恢复，最终超限仍拒绝成功 |
| 科学产物 | 32个，每个≤4MiB | worker合计≤24MiB，收集≤32MiB |

token槽含padding与缓存阶段实际传入内容；mask计数不是attention FLOP或完整注意力工作量。下载、安装、模型加载、完整矩阵物化、全参数/映像哈希、逐步证据和回滚均消耗实际墙钟。资源观察不保证不会OOM；若触及边界则保留失败前缀，不换较小模型补算。本轮要求 torch2.14.1+cu130、CUDA13.0、numpy2.4.6 与V2相同，依赖版本也逐项检查；provider更新时记录具体差异停止，不静默适配。

## 有限差分能说明什么

对固定样本、格式及子集 \(S\)，令 \(f(S)\) 为作者主指标的0/1正确性。预定分析

\[
d(S)=\sum_{T\subseteq S}(-1)^{|S|-|T|}f(T),\qquad
f(U)=\sum_{S\subseteq U}d(S)
\]

得到三单切片、三双切片和一三切片交互项。保存逐行整数差分，汇总分母114，全从已保存输出计算，无额外forward。生产分析代码已对全部256个八点布尔函数，与独立Möbius算法及每个子集的重建逐项核对。这证明的是分析算子有限正确性，不是模型质量。[资格源码](qualify_frozen_proposal_offline.py)、[结果](qualification_v1/RESULT.json)

正确率是离散非线性指标；非零交互只反映该支持、该补丁大小、该已曝光输入集上的组合行为。它不自动证明内部真实因果电路，更不证明Agent已理解所有权重。保留原始生成有助于判断差分是否来自别名、前缀判定或停止行为。

## 接下来的真实门

五项离线检查一次完成，外层1.266秒，目标forward/backward/provider调用均0。它们覆盖源/配置嵌入身份、原supervisor、原评分复用、预算算式和256布尔函数分析；实际CPU autograd接口资格及真正Qwen梯度仍待正常云任务执行。

root已完成完整源码/协议审阅，允许正常create-only暂存与plan；实际plan的source/profile/intent还需核对，之后才唯一execute。所有质量、PPL、梯度成本、实际权重与回滚结论都等待这次真实运行。首都任务仍不能代替Hepta状态、Reset、双通道、Belief、Continuation Q与NDU端到端目标，但能给出同支持编辑/训练的严格实验组件。
