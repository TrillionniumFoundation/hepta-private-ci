# 固定只读资源与范围

科学运行和 readback 是两项不同 normal。科学源/资源/输出原门保持 R1；本消费者不启动科学。

readback 的 wall=300、CPU soft/hard=240/270、AS=3221225472，normal330秒；
输出 file8MiB/count32/total16MiB，所有原输出先保存再检查。新增 normal 身份报告与 causal 报告
在该相同上限内，不为新字段增加预算。whole ZIP 可读多次字节核验，但 typed 原图只逐逻辑 entry
validate/materialize/dense-expand 一次，causal 复用其中已保留中心小集合；不第二轮解码全图。
输出不复制大型 array/tape，保存对应 record pin 和逐字比较统计。

dense 展开和更完整的中心投影仍可能增加实际内存/耗时；没有运行基准，也没有 3GiB 或300秒
必足够保证。超限必须保持实际失败，不自动加时/增点/裁剪/重试。
这里不重算原数值，原 scope 不扩大为 hard codec 可微、全 IEEE 图导数或当前实验性能收益。
