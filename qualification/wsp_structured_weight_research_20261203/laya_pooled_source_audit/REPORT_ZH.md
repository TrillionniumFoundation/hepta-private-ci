# Laya ACT：已有 pooled 缓存能支持什么修复研究

## 结论

已有材料足够构造一个小型、固定的 ACT 头部表示消融，无需再次运行 321M 主干。两种表示各有完整 42 行：RAW 为 FEATURE_001–042，COMPACT 为 FEATURE_059–100。它们的行顺序、32/10 历史划分、原文件 SHA、六个 tensor 的布局和原 CACHE_PARITY_CHECKED 记录已逐一核对。这里执行的是字节与来源审计，新增 ACT 前向、主干前向、梯度、拟合和云请求均为零。

这尚不构成一个可部署修复。COMPACT 本身也不能预设能消除饱和：原日志首、末行的 COMPACT ACT logits 仍约为 [1228,-1470] 和 [1218,-1458]。旧正式十二臂实验虽然改变 PRICE 输入，ACT 汇报始终回用 RAW；不能把这批已保存的 COMPACT ACT 原输出冒充此前正式消融的收益。

## 真实计算路径

upstream_laya_common.py 的 DecisionModel.forward 先取得 encoder 最后隐状态，再加入 type_emb，并经过 typed Transformer head。pooled 明确等于 h[:,0].float()，并非所有 token 的均值。typed head 以 norm_first=True 创建，构造 TransformerEncoder 时没有额外的最终 norm。PRICE scorer 单独以 LayerNorm 开头；ACT 则直接拼接 pooled 的 768 维和四个置信摘要，进入 772→256→2 的 Linear/GELU/Linear。

四个摘要依次为最大 PRICE 概率、前两概率差、按 log(k) 归一化的熵、k/255。它们来自 detach 后的 PRICE logits。原 resident 两个 ACT 输出的含义是 ACT 与 ESCALATE，不能解释为买/卖、Call/Put 或金融收益。

已有 RAW 输入归因结果记录 pooled 范围 [-253.1319,222.4939]，其分组绝对贡献占比为 0.9998394208，10750/10752 个第一层预激活由 pooled 分组绝对贡献严格占优，最大 pooled 预激活贡献约为 1002.979。此处仅引用原已执行记录，未重新计算这些数字。它说明分支尺度高度不均衡，不能单独证明模型训练时的正确尺度，更不能证明加 LayerNorm 必然改善。

## 缓存和参数身份

原 study.py 先恢复 scorer-only parent，然后载入当前六 tensor incumbent，再为 RAW 与 COMPACT 各捕获 42 个 no-grad 单行和 16 个两行训练 batch。所有捕获早于十二个候选臂的编辑。故 original_act 指当前 incumbent ACT LoRA 的原输出，不是裸 base。

每个单行文件包含 act_input[1,772]、original_act[1,2]、original_price[1,7]、marker_mask[1,7]，以及 m/g[1,7,768]。本次确认两套 42 行逐行对应、七个 marker 均合法。全部 84 个完整文件同时匹配原 journal 和 ARTIFACT_MEMBERS；布局无空洞、重叠或尾随未记账字节。原 parity 记录的存在与字节绑定不等于本次重新执行了 parity，也不证明任意新 backend 与旧 backend 恒等。

原 checkpoint base_id、六 tensor incumbent 和真实 ACT 两层 slice 分别由 SOURCE_MANIFEST.json 绑定。全部原 tensor 与 row_id 的逐项索引保存在私有 CACHE_BINDINGS_PRIVATE.json，不放入安全发布子集。

## 适合的下一项固定诊断

建议先做五个预定义表示、同一 incumbent 头的诊断，不拟合任何权重：RAW 原输入、COMPACT 原完整输入、COMPACT pooled 加 RAW 四摘要、RAW pooled 的 TRAIN 统计缩放加 RAW 摘要、COMPACT pooled 的 TRAIN 统计缩放加 RAW 摘要。每个变体均报告全部 42 行；无基于十个历史行的选择。下一步草案保存在 NEXT_DIAGNOSTIC_DRAFT.json；它还不是获准执行协议。

为避免扫一串尺度来择优，缩放可固定为仅由前 32 行确定的一个二进制尺度。设 M 为全部 TRAIN pooled 坐标的精确均方，取最小整数 k≥0 满足 2^(-2k)M≤1，令 alpha=2^(-k)。此规则只抑制尺度，不放大，不看标签，也不根据 ACT 结果选择。它只是一个预定义结构假设，并非已证最优归一化。

最多需要 5×42=210 行两层 ACT 前向；两个原表示作为 replay 控制，另外三个为新反事实表示。主干运行数为零。原始缓存、原已固定来源的两层权重和现有 adapter 足够实现这一头部实验；若想更改 tokenizer、typed head、其他 token pooling 或重做整个 encoder 表示，则现有首 token 缓存不够。

## 必须保留的边界

- 改变 pooled 后，旧“固定 H、只准末层 P64 rank-one”不可达证明的前提不再成立；这是离开原保护域，不是推翻原证明。
- 固定 alpha 的 pooled 缩放，在实数层面等价于修改第一 ACT 层的 256×768=196608 个 pooled 权重，超出 resident 当前仅允许末层 128 个有效坐标的编辑许可域。输入相关归一化更不是一个固定末层权重改动。新增 profile、原生验证和端到端风险需另审。
- 同时做 pooled 与第一层的精确互逆缩放保留实数函数；正数 ACT temperature 也保留 argmax。这两类变换不能作为动作修复收益。
- 正确性目标必须固定。resident 的既有定义使用 frozen parent RAW 答案正确性；旧 study 的预测成本用对应当前 RAW 答案。二者不能混称。若 PRICE 也改成 COMPACT，则答案与正确性目标一起变化，需单独对照。
- 32 TRAIN 与 10 已消费历史行全是旧数据。即使表示实验改善成本，也不构成新市场泛化、NDU 或金融收益证据。除错误接受率和成本，还要报告 ACT 覆盖率、正确接受数、总是 ACT/总是 ESCALATE 基线，避免把全拒绝错误称为能力提高。

本次静态审计的完整输入 pins、逐行字节证据和工作边界见 RESULT.json、SOURCE_MANIFEST.json、CACHE_BINDINGS_PRIVATE.json。旧 ACT 输入归因是被引用的独立实验，原成本与未来表示实验应分别记录。
