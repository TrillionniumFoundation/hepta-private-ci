# Unit9 全路径成本：可复用部分与必须计入部分

本文只读取已经完成的源码与样本，没有再次运行编码、Gram 或 native benchmark。原定完整路径比较使用 including_serialization_wall_ns；原计时范围不会追溯改写。

## 当前计时的实际边界

run_unit9.py 的 timed_algorithm 从 helper 调用前启动计时，经共同 encode_wide_record 后结束。输入文件读取、SHA/source header 准入与 ELF 载入在外层；各阶段外层成本已记录。native 路径内部依次包括：

| 阶段 | 当前调用点 | 当前是否计入 native 完整计时 | 保持记录合同时的约束 |
|---|---|---|---|
| 原 integer rows 验证与 odd53/shift 编码 | bridge.encode_rows | 是 | 冷输入必须验证、精确编码；缓存必须绑定原数据与域 |
| 两个守卫 allocation、填充、payload 复制 | GuardedInvoker.invoke | 是 | 两块存活且不重叠；每次初始状态、全部外侧字节可验证 |
| ctypes + wrapper + Core | function(...) | 是，另有一个合并窗口 | 现有计时不能单独归因到 ctypes/ABI |
| 输入/输出完整快照与 guard 比较 | .raw 与切片比较 | 是 | 原记录保留全部 allocation 字节与前后约束 |
| 九 limb 解码、signed zero/unused/top/range/diagonal 检查 | decode_workspace | 是 | 逐值语义和拒绝门都须保留 |
| wide JSON 编码 | encode_wide_record | 是，三算法共同 | 必须仍得到同一规范字节 |
| allocation 文件、journal、结果 SHA | flush_new/event/外层 | 不在该小窗口，已列外层 | 不能在新报告中当作免费或遗漏 |

Strong Python 基线仍使用原整数 rows 和原校验，不加 native 专有 packed 编码负担。源码路径不能把它换成较慢的 limb 解释器。

现有字段可区分 FFI、共同序列化、其余 host 合计；不能据此定量区分编码、allocation、快照、解码各项。任何新细分计时都必须有单独已审方案。原四轮结果不回填猜测值。

## A. 预分配：可保持现有 per-call 记录结构

当前 ordinary 调用为输入和输出都创建46704 B backing allocation，总93408 B；输入 payload 实际8208 B，其余输入 body 保留初始化值。可以研究在一个有界 session 内复用两块同样大小的 disjoint allocation，并在每次调用前恢复原字节初态。每次仍要写入 input、重置 output、抓取两份完整快照和验证 guards，调用计数、label、长度和结果文件合同不变。

会减少哪些 bytes 对象/ctypes allocation，要由新实现确认；其余 reset/copy/snapshot 不是零成本。一次分配可以 amortize 到 session 调用数，但需同时报告 session setup、每次处理与 session 总计。普通单次冷调用也必须报告。当前没有实现或测得该节省。

## B. Packed 输入共享：只在真实复用任务中摊销

两个实际前缀的同一数据在 warmup/四轮重复出现，只把其 packed payload 提到计时外，会改变原实验定义。新比较应同时给出 cold = admission+pack+call+decode+serialize，以及 warm = cache lookup/binding+call+decode+serialize，并单列 cache build、总调用数和整体成本。不能拿 warm 小窗口冒充原 cold 总路径。

对于未来完整 unit 物理先验 B[768,224] 的既定14坐标组方案，每个32-row shard有14个宽16 diagonal块和91个宽32 off-diagonal块。每行累计处理14×16+91×32=3136个输入位置，恰为224列的14倍。因此，若完整原 B 经独立域检查与来源绑定，先把每个数精确打包一次，再按记录切片，可以把 odd/shift 的逐数构造次数从每父2408448降到172032；比例14倍来自组块拓扑。输入 bytes 的 gather/copy、每 tile Core packed 检查、每条状态/结果仍存在。这只是完整先验任务的静态成本模型，当前两前缀实验没有执行2520个 tile。

全 B 的 packed 数组约1376256 B，未含metadata；每tile仍受原 m≤32,k≤33 与 bytes bounds约束。缓存身份至少包含父本、原 B/source/basis、源 exponent、unit weight、行列顺序、packed schema、编码器 SHA 及 payload SHA。来源/父版本或 B 变化必须失效。Typed 原统计来源验收仍独立完成；payload hash不能代替数学或来源正确性。

## C. 解码与整体批处理

当前 decoder先 unpack 5610个word，再逐槽执行canonical/unused/sign/top/range检查，并形成 host宽整数。可以另审无需临时 generator 的 nine-limb Horner重建，或检查 unused零段后避免重建33个无用槽；全部校验和最终规范JSON必须保持。源码层面有此机会，但原字段没有其单独耗时，当前没有新运行。

在Python中简单把既有调用包进for-loop不会消除每tile FFI或Core工作。真正一次FFI处理多条记录需要新的显式 bounded batch ABI：每条保留旧 m/k 与域/extent限制，固定最大条数、检查各区间别名和总输出上限、逐项packed status及原记录映射，明确失败时哪些结果已经生成。它不能借“批处理”放开原32/33门或默默省掉逐条canonical检查。

因此当前最小候选只做CSE。若下一步仍需边界优化，应先对同一两条原输入设计小型 session profile，同时报告 setup、每条和全部输出的总成本；若采用 packed cache，Python基线也继续用同源原rows，并提供同样调用数的完整成本。原 two-parent 输出JSON每条仍须重新由本次结果构造并校验，不能缓存正确答案替代计算。

## 判定条件

任何新版本只有在新来源/协议资格通过、全规范值与原源一致、拒绝/guard合同保留且完整路径真实测量后，才能给出速度结论。原3.07–3.12倍较慢及三Gram R2约11–12倍较慢的结果保留。当前新CSE未build/native，缓存/复用/批处理均只是可审核方案。
