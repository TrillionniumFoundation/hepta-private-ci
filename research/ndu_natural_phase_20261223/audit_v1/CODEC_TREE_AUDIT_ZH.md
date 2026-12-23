# 实际媒体与有限输出树的独立读取接口

此实现先于自然 pilot 或训练结果编写。它不导入 producer、Torch、NumPy、原 codec 或原 tree，不读取真实 bank。源码依据固定为 `0da0c244afc878464e9e68d2667eeb763213cf32` 的 typed-v2 codec/tree；完整原文件 SHA 分别写入两个 helper 和 `CODEC_TREE_PROTOCOL.json`。原输入、实际 source closure 与外层归档身份由 driver 另行绑定。

## 接口和调用边界

`audit_codec.decode(mode, raw)` 返回 `(valid, values, status)`：其中 `values` 是原始整数 RGB 字节、PCM16 样本或 UTF-8 字节的 tuple。`quality(mode, decoded, target)` 的两个 decoded 参数均传入完整三元组，返回精确 Fraction。`feedback_words(mode, decoded)` 也接收完整三元组，返回 16 个 little-endian F64 的 128 字节。

`audit_tree.verify_tree(read_file, record, targets, *, mask_f32, context_index, target_sha256, shared_public)` 接收原字节读取函数、一个完整树 JSON 和四个独立解码的 target 三元组。`mask_f32` 必须是 bank reader 绑定的实际 16 字节四模态全 present mask。caller 还须从 bank 独立绑定上下文索引和四个 target SHA，不能从待核验树自身反向构造这些参数。

同一个八上下文 batch 共用一个 `shared_public` 字典。下一个 batch 必须重置字典，因为不同 checkpoint 的 actor 可以不同。返回的 73 个 `atoms` 按原叶顺序排列；拼接八份得到 584 原子、总整数质量 8192，交给独立 interval reader。`rational_metrics` 与 `exact_modal_quality` 是每个上下文按 1024 归一化的精确期望；上层取八份算术平均以匹配 producer 的整体 mixture 指标。CE 本身仍从全部原子共同计算，不能平均八个 CE。

## 媒体、反馈与质量

读取器解析 PNG 的 chunk 顺序、CRC、RGB8 尺寸、完整有界 zlib 流及 filter0 行；解析 WAV 的 mono PCM16/16000 头、总长度和全部 16000 样本；解析 AVI 的主头、stream 头、bitmap 头、四个 frame、索引 flags/offset/size，独立完成 bottom-up BGR 到 top-down RGB 的坐标转换。文本依原契约允许空串；超过 63 字节记为缺 EOS，非法 UTF-8 记为 invalid，而不是把无效输出从 law 中删除。

文本质量的编辑距离在 **UTF-8 字节** 上计算。数值模态的平方误差只用整数累加，最终分数为 Fraction，没有浮点质量容差。联合质量、路径费用和 Q32 rounding 也用精确有理数／整数重算。

反馈是实际 F64 运算结果，不能把数学实数均值直接声明为原字节。原 producer 对每个值先计算 `v/scale+shift`，再调用 Python float sum，最后除以 bucket 长度。Python 官方文档记载 3.12 改进了浮点求和；当前 CPython 主源码给出 Neumaier 补偿实现。此读取器显式实现该有限 binary64 加法次序，避免让审计主机的 builtin sum 版本悄悄决定输出；协议预先固定为 CPython 3.12/3.13 对应的有限输入 profile。全部 16 个保存的 F64 word 必须精确一致，不设结果驱动容差或自动改用另一种求和。

参考：[Python sum 文档](https://docs.python.org/3/library/functions.html#sum)、[CPython 浮点求和源码](https://github.com/python/cpython/blob/main/Python/bltinmodule.c)。这不是对任意 Python 实现或未来版本逐字节等价的承诺。外层实际环境绑定仍是必要条件；若产生不一致，保留失败，不能移动门槛。

## 树、质量与预算

每个策略节点包含五个真实保存的 F32 概率。读取器先按其表示值转成 Fraction，除以精确总和，然后独立重建 11 个 largest-remainder 配额，按 action index 处理平局，再给每个动作加 1，得到和为 16 的正整数 counts。

固定拓扑包含根 STOP、八个首动作／创新分支，各分支有一个 STOP 和八个二次精修叶。读取器检查全部 76 个 payload occurrence、9 个节点、8 个 branch、73 个叶的顺序、索引、路径、remaining budget 和质量。根 STOP 权重为 `64*k_STOP`；首精修后 STOP 为 `2*k_a*l_STOP`；二次精修叶为 `k_a*l_b`。这正好计入两次各自的二点 innovation，完整叶质量为 1024。

public history 的 digest 从原 F32 initial state、实际 mask、首 action 和首个实际输出字节的带长度前缀串重新计算。创新符号与 context ID 均不进入该 key。同一 batch 中相同 public history 必须有完全相同的 state words、policy words 和 counts。

叶效用按 `G=sum(q)/8+min(q)/2` 和深度费用 `(10,15,19)/64` 重算。Q32 使用独立 floor/remainder 判定的 nearest-even 舍入，包括负数半平局；逐叶误差界为 `2^-33`。

## 已执行的合成资格

`qualify_codec_tree.py` 的第一次运行完成 28 项标准库合成检查，原回执是 `CODEC_TREE_SYNTHETIC_FIRST_RUN.json`。没有读取真实 bank、真实自然输出或导入科学依赖。

完整树 fixture 使用五个相等的 F32 概率，对应 counts `(4,3,3,3,3)`；所有合成媒体恰好匹配合成 target。因此三个深度的手算质量分别为 192、156、676，总和 1024，期望深度 `377/256`、费用 `1069/4096`、质量 1、净收益 `3027/4096`。这些闭式量独立于读取器的拓扑构造，是完整树检查的外部算术对照。

其余检查覆盖 AVI 方向、UTF-8/EOS、CRC／长度／索引拒绝、精确质量、显式反馈与当前 CPython builtin 的合成对照、整数概率平局、正负 Q32 半平局，以及 count、费用、Q32、payload pointer、public digest、target 身份、budget、bool 冒充 integer、额外字段、原字节变化和共享 public history 冲突的拒绝。

## 仍只属于保存记录的事实

head tensor 没有保存，因此读取器只能核其 digest 格式，不能复原神经 head、argmax 或原连续 head 到媒体的 rounding。它也不重放 encoder、phase、initial/advance、softmax 或 autograd，不能从状态 SHA 推出内部计算正确。

源码接口排除了 target 参数，完整日志和 bank access 记录可核对既有声明；仅靠媒体结果仍不能独立重演“实际执行从未读取目标”、真实函数调用次数、RNG 次数或墙钟。返回对象将这些项目明确列为 `recorded_only`。本独立读包工作不构成新的训练、性能或总体泛化实验。
