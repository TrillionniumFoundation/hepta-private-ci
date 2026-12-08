# Cell CPU 观测进入系统前必须保留的资源语义

状态：根节点的源码与已有原始测量只读复核，0新增Model运行、0Rust gate。不是新的资源资格证明。五份既有Cell接口/状态逻辑已从GitHub固定commit `c54a7787103a01af897c686005d5b313951b710d`取回并与本地字节/Git blob核对，见SOURCE_IDENTITIES.json；C4独立复核与全部原始观测仍是其自己的证据。

## 1. 当前字段实际覆盖什么

| 对象 | 已实现的来源/范围 | 不能据此声称 |
|---|---|---|
| CellReadoutModelPort的latency_micros | 原端口在observer.begin之后、observer.finish之前，仅围住artifact.evaluate的Instant跨度 | 整次port、授权、CURRENT/selector/撤回检查、WAL/owner commit或完整tick latency |
| C4 counter_window_micros | begin取得counter前的clock至finish取得counter后的clock，包含该采样调用边界 | 纯算术latency、完整端到端latency |
| C4 transient_allocation_bytes | 同进程成功Rust GlobalAlloc请求累计增量，成功realloc计新请求大小 | 峰值live heap、净增长、FFI/mmap/stack、先分配后借用buffer；也不是该cell独占的分配 |
| C4 resident_bytes | 同一进程两次smaps_rollup RSS样本的max | 连续时间峰值、cell私有驻留、跨进程共享物理页精确归属 |
| CellExecutionCostV1.model_latency_micros | decide_cell原样复制runtime receipt.latency_micros | 扩大解释为整个CellStateOwner事务的成本 |
| CellExecutionCostV1.checkpoint_bytes | 新SparseCheckpoint的有界编码大小 | 文件系统实际写入/同步/日志放大字节或全部checkpoint历史 |
| C4 runtime/device身份 | 实际当前ELF、明确测量profile、boot/架构与process identity范围 | 移植测试ELF身份到生产binary，或把boot/架构标识当物理核心/内核/加载库证明 |

原[端口实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c54a7787103a01af897c686005d5b313951b710d/codex-rs/hepta-neuron/src/cell_readout_model.rs)先校验请求/feature digest，begin，再evaluate，再finish；其后才处理数值结果、旧8Q界、构造runtime receipt、clone drive、计算output digest和validate output。前后这些工作不进入内层分配计数，但进入C4测试单独记录的whole-port wall。

两个成功样本的原kernel时间4/2µs，whole-port307/172µs，counter window7/3µs。只有两个小型样本，不能外推吞吐或分位数。局部分配均280B，进程RSS样本投影10,809,344/10,825,728B。测量程序自身、记录与校验也需付成本；诚实保留范围后，这些值不会互相冲突。

## 2. 16KB fixture并没有取得资源准入资格

原[decide_cell](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c54a7787103a01af897c686005d5b313951b710d/codex-rs/hepta-neuron/src/cell.rs)明确将runtime receipt.resident_bytes与definition.max_resident_bytes比较。C4保留的fixture上限是16,384B。上述10.8MB样本大于该上限。

源码的准确行为是：若该输出进入decide_cell、其它前置数值/校准步骤完成，则over_budget为真，候选保持Abstain；仍构造状态proposal和带真实观测成本的receipt。不能将这个条件推论写成已经执行的CellOwner全链路实验，也不能笼统说“加载前必然拒绝”。C4真实测试调用的是原ModelPort，没有运行完整CellOwner准入/决策/commit。

因此不能为了让后继测试选择Action而静默抬16KB、替换RSS为artifact大小或写成0。未来若使用真实生产binary/实际负载重新定义资源profile，必须另记录其测量范围、预算来源和资格证据；它是一个新合同，不是对旧fixture的事后成功解释。原calibration/OOD fixture也仍不等于真实预测校准。

## 3. 多cell系统需要区分可加与不可加的资源量

对同进程共享底座，若多个cell都记录整个进程RSS，逐cell相加会重复计费。两cell在同一10MB进程中的各一次10MB读数，并不证明需要20MB物理内存。逻辑私有state/weights字节可以按明确所有权相加；进程采样与瞬时峰值必须保留时间、process、共享域和profile。

在同一瞬间、且各份内存集合已真正分离时，可以写

\[
M(t)=M_{shared}(t)+\sum_i M_{private,i}(t)+M_{temporary}(t).
\]

这个分解是待建立的归属模型，不是现有两次RSS样本提供了三个量。真实峰值为max_t M(t)，不是将各cell在不同时间的max相加。GlobalAlloc成功请求累计量又是另一个对象：重复分配/释放和realloc会反复计入，因此它不等于live内存或净增加。

时间同样要保留范围：串行阶段wall可在无重叠且完整覆盖条件下相加；并行cell总wall是实际调度图上的完成时间，不能把所有wall求和当响应时间。各CPU/GPU任务实际付出的计算、失败尝试、复制/哈希、资源分配、共享encoder和后续冷加载仍须进入总成本，不能只取最快kernel或有用输出支路。

目前这些新观测只补测量事实；不另造资源ledger、签名者或默认host。最终计量应对接既有owner的真实scope/时间边界，并使研究论文中的成本比较与产品资源门使用同一个明示profile。

## 4. 下一次真正集成需要验证的边界

1. 实际host启动后取得自身ELF/profile身份，重新绑定真实定义/manifest；测试binary摘要不能直接部署。
2. 由原owner的真实scope、NDU snapshot、epoch、reservation、deadline构造dispatch context。NeuronFeatureRequest的input_digest不能逆推出这些字段。
3. 保留已有durable admission、FinalUse claim、dispatch intent、terminal ACK和owner commit顺序；授权等待放在有界async阶段，不在同步provider中block_on。
4. 在最外层记录包含授权、admission、CURRENT/撤回再查和持久完成的wall/CPU/实际资源成本，并保留C4较窄测量作分解。已付成本后失败、timeout、输出界拒绝都必须保留。
5. 对缺receipt、backend失败或indeterminate结果，只读恢复原request；不能将“未拿到receipt”当“没有执行”，重新派发以得到漂亮数字。这个要求已经写在原[cell_inference契约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c54a7787103a01af897c686005d5b313951b710d/codex-rs/hepta-neuron/src/cell_inference.rs)。

这些是明确的尚待接线/验收项，不把这份静态复核或C4五项局部测试当作已关闭它们。架构可以保留现有状态/证据/执行owner，同时在同步阶段之间补有界异步交接；没有必要为“仿生”另造一套绕开已有恢复规则的调度系统。
