# Late-message probe：纯存储数值复核

**348项检查全部通过，12个预先固定case全部覆盖。** 没有导入模型、运行forward、拟合head、执行BP、改参数或改case。源码固定于 `c3d7b50e646930d73610a40d5e8fc64e7b0cd4c1`；核对两个源文件hash、原父candidate seal和实际12个参数artifact身份。

16份输入除A取值外完全相同。A只在35..38步出现，B固定于16..19步，周期刷新最后发生在32步。所有父参数均保持预定本地输入归属与两条source→sink边，没有额外A通路。6个baseline和6个program index11（gain8/4、bias+12）均按预定顺序执行。

- 12/12份canonical stride8与独立复制scheduler的完整最终state，dtype、shape、字节全部相同。
- 12/12份周期sink state在16个A输入之间严格字节相同；对应source自身state确有变化。
- 事件后sink完整state与三维feature的响应都为12/12。下面每个数值是先对一个case取跨输入最大绝对差，再在12个case间取最小或最大。

| 可见量 | 最小case变化幅度 | 最大case变化幅度 |
|---|---:|---:|
| 完整sink state | 4.470348358e-8 | 2.831220627e-7 |
| 三维sink feature | 4.842877388e-8 | 2.071261406e-6 |

这些幅度很小。非零响应证明存储的可见量存在输入依赖，不证明可高精度解码、训练成功、映射可逆或有足够噪声裕度。feature变化由保存feature数组独立重算，未重新执行物理state→feature投影。

从输入marker独立重建事件：B在17步、A在36步额外刷新各自message；与周期刷新重合时不重复计数。每个输入的周期成本均为10条edge message×12 bytes=120 bytes；事件成本均为12条×12=144 bytes。这只是逻辑payload，未包含网络封装和延迟。

## 两个不同的下界

本有限输入集是等权 `A=±1/8,...,±1`，经验均值严格为0，方差严格为：

\[
\frac{\sum_{k=1}^{8}k^2}{8\cdot64}=\frac{51}{128}=0.3984375.
\]

对固定共享、只依赖相同sink观察的读出，其16点平均MSE至少51/128；不允许用样本ID、外部侧信道或逐样本权重编码A。连续 `A~Uniform[-1,1]` 且独立于sink全部观察Z时的条件方差下界是1/3，不能把两个分布的下界混用。事件刷新改变了可用观察，因此不能把不可见条件下的下界直接套到事件路径。

四种run的保存最终state均通过概率质量和非负性门槛，并位于记录的逐步最大/最小摘要内；未重演逐步轨迹。所有记录variation与保存数组精确匹配。原执行为24 canonical+24 custom forward batches，每批16输入，0head fit、0BP；完整wall 1.977643141秒，CPU user+system 1.869067秒。审计本身没有额外模型调用。

这闭合了一个限定明确的因果证据：未在deadline前通信的独立新值不能靠固定sink读出恢复，源自己的事件刷新可以在该fixture中建立可见依赖。它不证明通用event-driven WAN、在线学习或foundation model已经成立。完整输入/输出hash、348项检查与每个case幅度保存在 `LATE_MESSAGE_AUDIT.json`。
