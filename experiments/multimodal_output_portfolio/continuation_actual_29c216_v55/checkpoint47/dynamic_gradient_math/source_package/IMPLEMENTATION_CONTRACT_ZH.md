# 可调用边界与下一次真实接线

## 1. 固定来源

| 角色 | 唯一冻结身份 | 本包使用范围 |
|---|---|---|
| 原DS | bfd3251a1fb672b9f5cb050958ac1d72be603da9eb8ac137340faaf9e2aa6758 | 原211/row图、费用、state/cache/raw、law先于exposure、末次flow零梯度 |
| 十节点联合梯度 | 8cd860734a7916d6ecab40a86a6be08f38075dde56ad225e04f1011471b11486 | 原区间模块逐字复用、一般伴随前序 |
| 其独立验证载体 | d2bece59af5ee9ffa58d9661a88a9f7b9af2dc83c8353616a2b50d3e59fbabe2 | 已完成实际的父实现，不是当前图实际 |
| ROOT forward | 217adea49c0e4a16f896bcb8791b58695735ba8385982d85d0069579dedd10b1 | 真实alpha/16分支/two following law；仍keep_live=False |
| 四模态law | 39dc0208ec7db964b9ae900bc1b5dd6ed64642dcb06af51006abce7e8a20f467 | 16质量、完整交叉项Jacobian和下界 |

以上是源身份，不是未来运行授权。`SOURCE_ORIGINS.json`逐文件绑定；readout first8原件另与58b6完整锁核同。fresh实际source必须由其正式外层绑定，不能冒充217adea actual。`origin.forward_source_manifest_sha256`在本包表示数学forward父源，此解释须随原件保留。

## 2. 独立的两个层

**A：纯有理层。** `dg_algebra.calculate(inputs)`返回完整结果，`dg_wire.encode`产生规范全字节；`dgr_main.verify(input_bytes,result_bytes)`只读两份完整原件，不导入producer、不求根、不读target/native。输入含完整own-DAG、各flow四个F64LE marginal字、恰好四方向、至多96个exposure局部记录。它不准入actual source或full machine gradient。

**B：真实primitive适配层。** `dg_root_jvp.route`、`dg_live_vjp.consume`、`dg_projection.backward`需要已准入的真实Row/trace/tape/projection。它们不从JSON捏造opaque context。物理完整保存消费者及原件外层由fresh profile继续实现；A reader不替代该门。

## 3. 接口和顺序

| 顺序 | 调用 | 前置和返回 |
|---|---|---|
| 1 | `dg_ds_bridge.from_scored_rows(rows,choices,scores,origin)` | 两current row/同W/全部422 hard返回/原node身份/完整预定choices；graph/flow_map/source_map |
| 2 | `dg_dag.forward(graph)` | children-first own-policy图；全部费用后区间和G/q/g |
| 3 | `dg_dag.reverse(graph,primal)` | graph/primal完整pin；所有node与probability pool种子 |
| 4 | `dg_root_jvp.route(rows,dalpha,retain=…,mathematical_forward_parent_manifest_sha256=217adea…)` | 固定W/encoder，仅ROOT α；全部416已存分支，无ActiveStep消费 |
| 5 | `dg_root_jvp.algebra_direction(result,bridge,label)` | 真正row/key的四个du接有理DAG，不能用缺失值充当0 |
| 6 | `dg_algebra.calculate`、`dgr_main.verify` | 四方向/完整risk/law/exposure关系；区间相交仅必要条件 |
| 7 | `dg_live_vjp.consume(rows,bridge,primal,reverse,choices,retain=…,set_phase=…)` | 仅fresh keep_live=True、一次消费、失败关闭；两embedding和共享ROOT3自由bar |
| 8 | 可选`dg_projection.backward` | 原ordinary-J完整种子join，八output一次W VJP |

第4步可先于第7步，它不需要或消费ActiveStep live context。第7步后row.close释放所有owned handles。kernel SignalStep没有独立lease/release；adapter用signal consumed标记，kernel worker由原outer唯一owner关闭。

没有函数把keep_live=False改True，或重新prepare“看似同点”的tape。ROOT实际physics.portfolio必须等于root_exposure.portfolio并绑定source SHA；下游只允许原U/TA/IV。raw/output零种子来自条件定义，非丢弃未知梯度。

## 4. 默认策略及资源

预先冻结的两row共享history策略：root→ROOT，f0→U，f15→reset，f15/r→U，其他Stop。完整choices表包括不可达节点。它只读已发生history/key/合法mask，不读取target，不伪称9维memoryless actor。

每row50可达节点、3flow、48活跃Actuator、1reset。两row新反向上界96 ActiveStep VJP、96 trace VJP、24 kernel feature VJP、6 readout VJP、2 initial和2 input VJP；可选shared-W仅1。完整416分支forward仍保留；策略后验选择时必须留全部416个context，不能借用96预算。

root-alpha JVP每方向416trace×16tick=6656tick；四方向26624tick。每方向10 signal-parent记录、416trace记录、4reset记录，共430次keep；四方向1720次。每tick400state+16observation+8drive+8velocity+8mass及CFL标量共3528B，四方向tick部分的F64词为93,929,472B。每trace还完整保留初始400词、16×5输入、末400词和held5词；这四项再加11,781,120B，合计105,710,592B。每个trace capture含138个数组实例的结构上界（128 tick数组、4末态、4初态、1完整输入、1held）；这不是旧scalar-tuple的128项门。未计kernel小记录、原trace、typed骨架、JSON及生命周期，CAS相同词去重也不当作额度。外层须另计这些开销，不能放进纯有理文件帽。

`dg_physics_jvp`逐tick调用原局部`q.deposition`以复用固定基函数及其导数，四方向最多26624次；不调用q.step/rollout/pullback，也没有ActiveStep/kernel重新前向。不能把“0模型原端点重算”误报为“0数学函数”。返回完整initial_direction和input_direction，saved物理接线须核父state tangent、reset origin zero以及16×held输入；旧W路径的reset tangent不能据此置零。

纯有理层最多425nodes、11laws、6800edges，1forward/1reverse/4 raw-moment JVP；最多11次G、22个producer整数平方根，44次JVP G的88个端点各≤101次二分，即8888次比较。shape上界不保证所有输入在指定时间完成；位数/时间/文件门失败不减图重试。

## 5. 准入与错误

从已完成运行导出的实际输入，只有在新ROOT/fresh完整producer、全saved reader和root准入全部闭合后，才能称实际来源已准入，并须保留normal/exit/log/源前后及完整typed字。同一fresh run内部可以在这些终态门尚未产生前计算A层和JVP，然后由完整保存消费者把同次原件闭合；这不形成“先有reader PASS才能生成reader输入”的循环。A层自己的通过始终不签物理来源。当前全部future字段null/false。不得用旧失败prefix或摘要替代。同W/row/硬表/费用/概率字/ROOT输入逐项join；source相同不等于actual同点。

有理input/result各32MiB，depth32、1500000结构项、12000bit分数，checker2000000关系；拒重复key/float/非约分数。u64用hex或分数字符串。物理原件继续原typed格式，不能假称这个小transport保存了整个实际archive。

已提供独立纯有理HOST_RUN入口及producer/saved两份normal：oneCPU、AS1GiB、CPU90/120s、work120+close60=absolute180s、单文件128MiB、归档96MiB、展开92MiB；H timeout210s、外层memory1536MiB。关闭alarm使用os._exit(124)，一直保护末尾stdout；hard-close只保证此前fsync完成的前缀，不能保证整包。它不导入物理适配器，两个角色分别至多调用一次A.calculate或R.verify。root审批模板全false，input/result来源pin未填，模板原样运行必拒绝。真实forward/live/JVP由fresh独立profile登记更大资源。reverse失败完整保留prefix后仅关自身handles；unknown不重放one-use上下文。

独立算术读取器完整读取producer ZIP各member/CRC/全SHA/OUTPUT_MANIFEST，核原request/normal/source-before-after/成功STATE/receipt及全部代数关系；没有读取H控制面start/status/log，因此明确`H_lifecycle_admitted_here=False`。根或fresh外层还须核原H terminal exit0、stdout receipt原字与文件语义、stderr、完整durable/EOF；不可仅凭内部STATE或数学函数返回来签runtime准入。它也不创建新opaque refs、不调用fresh模型。

## 6. 未闭合条件

fresh worker/tape/profile的actual为空；完整物理saved reader、同点FD与primitive误差资格未执行。完整W JVP和input/initial/共享projection独立方向尚未实现。optional3×22 head尚未采用。硬decoder/拓扑切换/foundation塔仍不在条件目标。actor-only旧ordinary-J不变，不能暗改严格改善门。
