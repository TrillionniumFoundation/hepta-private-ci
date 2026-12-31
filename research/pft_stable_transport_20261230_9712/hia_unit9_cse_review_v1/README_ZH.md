# HIA Unit9 CSE：独立审阅发布

固定候选是 b188da78200efecb4a4c2cd8b67f44b1ed94e0e1。本目录完整保存独立 peer 的报告、读取身份和逐节点关系记录，以及 root 的接收范围。当前可关闭的是这份固定 Core 的基本块内复用语义审阅；新原生资格与速度优势尚无已读完成证据。

## 审阅所得

全部1227个原节点对应985个保留节点和242个复用节点。复用只使用同块更早保留的SSA定义；220个const、22个usize checked mul被复用。88个word load、64个word store、3个buffer.len和2个call的原顺序保留。首个相同乘法仍保留，所以源码层没有隐藏新的溢出拒绝路径。完整类型、属性、控制流和返回映射见独立记录。

product必经部分的正确数量为28个const、0个mul；4个乘法复用位于条件low块。在全非零32×32输入及固定默认emitter假设下，必经部分减少473088次SSA求值、946176条指令序列。此前1216512的计数已由候选作者更正。新文件408018 B大于原165750 B，节点更少不等于文本更小。

## 性能证据

旧完成版本的完整native路径/最佳Python中位数比仍为3.0708288881与3.1238138636，均表示native较慢。新候选的76次native、44次bigint Gram、1次build是计划量，本目录不把它们记成已执行。静态节点减少19.72%不能换算成速度提升，帧预测也不等于新二进制观测。

现有并发作者拥有CSE执行路径；本次审阅没有另起编译、资格或benchmark。固定官方工具链仍为Hepta 4fd4ea8cb57663b5e5b43c10bc6ed4767c3fcb05。本peer并未读取全部55份编译器源闭包或私有OS成本回执，因此没有全后端精化、总费用或所有错误场景完备的结论。

## 与参数场编辑的连接

当前原语有明确的odd53、shift0..123、bitlen≤124、最多32行和33列等输入域。把实际128×44特征接入，必须先核域，再拼接完整Gram并完成秩/共同对偶/参数恢复及F32残差。另行推导的4个物理行块、每块AB/AC/BC三个列并集，共12次调用，是数学接线方案；本候选尚未实现或测量这条完整路径。

HIA可承载可审阅的原生算术；它不增加端点所含的权重识别信息，也不使有限拟合保护自动推广到未见前缀。本次只读与静态审阅结果完整保留，原负性能不变。

## 文件

- INDEPENDENT_CSE_REVIEW_V1_ZH.md：完整独立报告。
- READ_IDENTITIES_AND_SCOPE_V1.json：44个新增路径及承接原件的身份、范围。
- STATIC_SOURCE_RECONCILIATION_V1.json：逐节点关系、工作量与配对费用记录。
- PUBLIC_DELIVERY_MANIFEST_V1.json：peer原始交付清单。
- ROOT_REVIEW_V1.json：root审阅与未关闭事项。
- PUBLIC_MANIFEST_V1.json：本次发布内容身份。

[固定候选提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b188da78200efecb4a4c2cd8b67f44b1ed94e0e1)
