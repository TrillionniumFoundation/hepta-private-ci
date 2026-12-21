# 固定 sampler 的局部菜单修复候选

状态：**SOURCE ONLY**。只完成源文本投影、差异和 AST 检查；没有导入 Torch、执行新样例、加载模型或测量性能。原始 12 源、SOURCE_FREEZE、67 运行原件和已通过的原资格保持不变。

## 先区分设计与缺陷

原论文 §3.4 描述按负熵选择位置，并说明 position penalty 是软顺序约束，与强制逐块生成不同。官方 README 给出推理入口，没有规定 `block_size`、`step_ratio`、空块或 batch 的 Python API 合同。因此，全局并行填充是有依据的设计选择；不能仅因 `origin` 在第一个块循环中填完整个 MASK 区域就断言它错误。[1][2]

固定源 SHA256 `3e1abbc12290bce9073dc1345d9557578cae90df898282a751d9b2ba4699a216` 的第 542–553 行确实对全局 mask 操作。此候选保留 `origin` 的 block 数计算、全局 mask、随机 transfer 和原分支体，不把它转换成块内算法。

同一固定源的 confidence 分支第 592–596 行显式屏蔽块外 confidence，且按当前块的 mask 数确定配额。这是另一个明确局部菜单。实际 case 6 在第 593 行以 4 个 batch 展平候选与仅第 0 行的 2 个 block 标志相加，产生广播 RuntimeError。实际 case 7 在块内候选为 0 时仍执行 `max(k,1)`，把全为负无穷的候选送进 top-k；保存 trace 的两次改写是 block 0 / iteration 1 的 `[0,3]` 和 block 1 / iteration 1 的 `[0,5]`。这是相对该源码显式菜单的越界，不是对论文全局生成设计的批评。

## 新的、明确限定的菜单合同

对 batch 行 b、当前物理块 j，定义

`E[b,j] = {位置 u：u 在生成区的第 j 块，且本步前 x[b,u] 是 MASK}`。

本候选的非 origin 分支要求：

1. block 数由物理生成区宽度决定。预填 BOA 或 token 不缩短区间，也不把多行的 mask 总数当成单行宽度。
2. 若所有行的当前块均为空，不执行该块下一次 forward；转到下一物理块。
3. 每行分别计算 M=|E|。M=0 时 k=0、零写入；M>0 时保留原时间比例的整数规则，并限制 `1 <= k <= M`。不把其它行的剩余数量并入此行。
4. 只把当前行合法候选送入 top-k 或 multinomial。完成所有行的选位后，再统一写入该轮 canvas。非有限合法 confidence 抛错，此轮不先提交早先行。
5. prompt、其它行、块外位置和已非 MASK 位置不在选位集合。候选 token 本身仍可能是 MASK，因此局部合法并不保证最终完成。

在不改写 canvas 的观察 hook 下，第 4 点写入位置由 `mask_index.nonzero()` 的坐标选出，而选择索引又来自 E 的局部索引，故每次变化都属于对应 E。M=0 不进入任何选位函数。每一轮先收集所有行的 transfer 再 scatter，因此后续行选位失败不会只提交当前轮前半个 batch。这里不承诺任意外部 hook 的副作用可回滚。

`sample_tokens`、`top_p_logits`、`top_k_logits` 三个顶层函数 AST 完全不变。模型 forward、原 logits 位移、候选抽样公式、softmax、费用公式和原时间日程不重写。仍对全部剩余 MASK 提议 token；以后若接策略梯度，不能漏计那些未交付的随机 proposal。此次修复不声称已接入正确训练梯度。

## 兼容范围与未处理项

本次有限资格仅覆盖 entropy / maskgit_plus、batch 1–2、CFG=0、penalties=1、有限 logits、temperature=0、alg_temp 为 None 或 0.5，以及单样本 BOA。输入 prompt 不含 MASK；观察 hook 不改写每步 canvas，只有预声明初始化 hook 可预填生成区。

不宣称修复整个多模态 batch API：原 CFG 的 `[:1]` 路径、batch>1 的 BOA 定位、跨 batch repetition/position penalty、任意可变 hook 和其它算法都需要独立合同。本轮不能把这些未覆盖模式当成已合格部署。候选的改动对全部非 origin 分支生效，但实际资格仍只限上述两种算法。

局部压缩后 top-k 对并列值的索引顺序可能与旧的全长负无穷填充不同；batch 分开 multinomial 也定义了新的随机调用顺序。只对预声明可比较旧案例检查实际一致，不声称全域逐 RNG 或逐 token 等同。错误菜单上的旧行为不会成为新策略必须模仿的基准。

## 未完成输出与 STOP

`step_ratio=0` 在原代码中是合法计算路径：零次 forward、原样返回尚含 MASK 的 canvas。论文未把这个 Python 参数定义成错误输入。正的 steps 也不能保证完成：每块取整可得到零步，或模型仍选出 MASK。

`completion_contract.py` 只检查生成区是否还含 MASK；不修改 canvas、不调用生成器、不解码，也不把无 MASK 等同于词表有效或质量合格。`require_complete` 在 INCOMPLETE 时明确拒绝交付给要求完整输出的下游。需要预算 STOP 的上层，只能选择先前已独立验证可交付的输出；不能把新 MASK canvas 冒充该输出，也不能暗中补跑 forward。允许返回部分内容的 API 应显式返回 INCOMPLETE 和每行剩余数。

## 可核对的原件

- 原科学发布：[f7f630348e9f8c237b5b693fc71a9f2d60744739](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f7f630348e9f8c237b5b693fc71a9f2d60744739)。
- 原 outer manifest：`69fa2ce8d8c46bc4688276fdcf52f23729b54bcfd5120506417c72180cde302b`。
- 原 case 6：`979ed2d7c4772864209759052fb4c111d8edb08203adb9e3fe3c17b35cb11d08`。
- 原 case 7：`695371171b42cbfa460fabe7ac750439c361637a3ae1bf6228ed79e8d60b9c81`。
- 原 case 9：`f47e8cf7af769719ea5e8d7dce48c6ec097542734d1066e957725d1b1558a98c`。

## 一手来源

[1] Li et al., Omni-Diffusion, arXiv v1, §3.4 / §4.3：[固定论文版本](https://arxiv.org/html/2603.06577v1#S3.SS4)。本文只据其解释算法设计，不把论文描述扩张为未声明的 Python API。

[2] [作者官方仓库 README](https://github.com/MiG-NJU/Omni-Diffusion)，由原 VITA-MLLM 地址重定向；此页是动态文档，只作 API 文档覆盖范围观察。实现依据始终是上面固定 HF 字节，不能用当前 main 代替。

[3] [固定 HF 源入口](https://huggingface.co/lijiang/Omni-Diffusion/blob/2233ee1ae2aa2b63e00466197afdeea0ca9e0901/generation_utils.py)。网页检索入口返回不可读取，但本任务已保存的原始源经 SHA256 绑定并在一次真实资格中执行。
