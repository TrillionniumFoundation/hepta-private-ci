# 原因子聚合诊断：独立执行前源审

已完整只读 diagnose_factors.py、冻结协议和数学稿，并核复用 bounded_io.py 与此前已审原件 SHA 相同。没有执行 runner/helper、读取私有 adapter 内容、运行控制、SVD、模型或新矩阵运算。未发现阻止按固定协议做一次小型只读聚合的数学或源码问题；实际输入、资源、零分母与终态仍待执行回执。

## 身份

- 协议：ce72bc0c6db77b92c621715aa2aa48ca7b8033fe3bf55f6fac26ef23e7f5dff5。
- diagnose_factors.py：c0febbe465679e9ef7e7ca5f074ab71c49025b3d24bcf1f566bd00cec0eb3a27。
- bounded_io.py：70154e86fdb28b6ab6fa3f33c529ae51e5ebe5c2a43dd0383912725531c20e3d。
- MATHEMATICS_ZH.md：f5be49850dca3dbaa4c038e512acc13f4e9955d675720ce0a3adda9b8c453555。

两份源码和数学稿的实际摘要均与协议一致；本文件只新增，不改已冻源。candidate manifest 原 219,353 B 小于本阶段预声明 262,144 B cap，没有沿用之前过小读取门。

## 量与索引

F32 原值由复用 helper 精确解码为 Q149 整数。A 的索引 t*cols+j、B 的索引 i*rank+t 对应行主序 BA。N_A/N_B 的分母为 2^298，精确乘积各坐标为 Q298，所以 N_BA 分母为 2^596。比值 N_A N_B / N_BA 正好约掉共同尺度；没有漏掉 2^298 或错误地使用浮点 BA。

Frobenius 次乘性给 N_A N_B≥N_BA，源码用整数检查。存在 BA 且非零时返回约分有理数；BA=0 且两因子范数非零时明确 exact-cancellation/null；至少一个因子为零时单列 undefined，不将 0/0 记成 1 或 Infinity。parent ACT 缺失由原 exact tensor inventory 验证，独立记 ADAPTER_ABSENT，不补造一对零因子。

五组形状与原 adapter 合同一致：两份 W1 各 A[2,768]/B[4,2]、两份 head 各 A[1,768]/B[1,1]、child ACT A[1,64]/B[2,1]。rank 是因子宽度，不保证 BA 数学秩。静态计数独立核得因子标量 4,692、BA 标量 7,808、BA 标量乘法 13,952，与冻结协议及总计代码一致。范数平方、加法与摘要另计。

输入绑定 original_job、parent/child adapter、child manifest 四份完整 SHA/长度；读取后再核摘要。仅消费这两个 adapter 的原张量，不读取 base、历史32行、标签、logits或ACT状态。即使 shape相同，完整 tensor inventory和F32有限性仍需通过。

## 解释边界

该比值是因子乘积放大量的平方，不是谱条件数，也不是 native F32误差的已证上界。非零 rank1 外积严格比值1，不能由此证明其不存在 base 吸收、极端缩放或其他舍入问题。较大的 rank2 比值也不唯一解释实际分类错误。

BA 是各 adapter 对其 base 的自身实数增量，不是 child−parent，也不是含base的有效权重；本阶段明确不重新判原层/全局预算。没有病态/安全阈值、重新拟合、重平衡或候选选择。输出只允许聚合有理数、形状、摘要和计数，不发布原因子字节。

复用 helper 检查 self-cgroup、单CPU affinity、nice和OOM，协议为512MiB/CPU100%/nice15/60秒、一次标准库作业。原79个控制不会重跑。失败和所有undefined状态保留，缺少JSON时仍须保留外层stderr/终态，不通过提高资源或换checkpoint重试。本审查没有批准或执行部署；根代理负责原协议派发。
