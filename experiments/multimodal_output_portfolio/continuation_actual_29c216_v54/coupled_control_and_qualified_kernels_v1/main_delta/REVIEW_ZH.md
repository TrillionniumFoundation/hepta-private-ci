# 固定 main 差分的完整来源与语义审阅

## 结论与边界

本次审阅固定比较 `3b54ddc8006f0d0efe031ea5117fd77bd54cb8c0` → `c39d5c4022d39977373ea16ccf35cc6c37a7f375`，不把后者称作当前最新 HEAD。两个 crate 的 32 个变化 blob 均已按原 Git 身份完整取回；逐字校验包括 32 个新版本和 14 个旧版本。实际阅读方式是 28 个新版本全文，以及 4 个只增加 exports、测试接口或模块声明的文件之完整差分与调用上下文。具体路径、SHA256、Git SHA、阅读方式见 `REVIEW_SCOPE.json`。

在该范围内没有保留的确定必修问题。此前报告的 progress-tail 费用缺少 q 因子属于审阅误判，已撤回，错误草稿必须保持 HOLD，不能应用。更正的完整归纳证明及原件另存，见第 4 节。

本次为源码静审：没有编译、Rust 测试、probe、模型、数值库或 H capability 执行，没有编辑任何 main 源码，没有写 tree/commit/ref。测试文件的覆盖是对断言源码的判断，不代表这些测试已实际通过。B producer 的另行 H 只读运输不计作此源码审阅的执行资格。

## 1. 变化集合与没有变化的对象

完整固定 tree 元数据确认 codex-rs 下仅 `hepta-neuron` 和 `hepta-bellman-operator` 两个 crate 改变，合计新增 18、修改 14、删除 0 个 blob。没有依赖 Git compare 接口被截为 300 文件的列表推导完整性。

此前已全文读过的 9 个 NDU 相关文件和 20 个 planner 文件，在两端 commit 仍为完全相同 Git blob；tools 与 external 整棵 tree 也相同。这些身份结论不证明两个新数学入口正确，不证明已部署 HIA 服务相同，也不代替本次新增 fence 的语义审阅。`experiments` 与 `research` 子树有变化，本次不展开成全仓审计。

本包保留 `METADATA_DELTA.json` 与 `CHANGED_SOURCE_READBACK.json` 原件，后者的 46 份源体已重新按 bytes、SHA256、Git blob SHA1 核实。没有重新请求相同远端 source blob。

## 2. Cell parent-fence：冻结原状态写入，不完成外部 cutover

### 2.1 生效点与现有重放

`cell_types.rs` 新增的 `CellStateOwnerV1::require_writable` 是必需方法，没有默认放行实现。已审两个内置 owner，以及修改后的 `UncertainOwner` 测试实现，均实现此门。任何仓外实现者必须显式迁移这一 trait；本次没有为仓外实现者作编译声明。

`cell.rs` 的 `prepare_cell_step` 在 encoder 接触之前检查 writable；`enter_cell_step` 仍可先按原稳定 operation ID 和语义 digest 返回已经提交的原 receipt。`cell_inference.rs` 的 recovery 在重新编码或 readback port 接触之前检查 writable。`cell_population_staged.rs` 将相同门接到 deferred preparation、admission、dispatch timing 与原样本记录的共同校验路径。`cell_update.rs` 在 learner 调用前后各检查一次；最终返回仍只是候选，不做权重写入或版本 adoption。

`cell_owner.rs` 对 admission、queue-cost、commit、reset 均先检查 writable；因此不能把旧 proposal 重新 commit 当作解冻途径。历史 `lookup` / `reconcile` / `snapshot` 与 `enter_cell_step` 的已提交读取保持可用。这里区分“读旧 receipt”和“再次调用 commit”：后者仍受 fence 拒绝。

### 2.2 精确冻结选择与新日志事实

`cell_journal_fence.rs:44–135` 的新增入口只对 `TemporalTraceConfigV2` 提供。初次冻结先从当前 witnessed checkpoint 取来源，重新构造完整 child genesis，并要求其 identity 与请求的 expected genesis 相同。尚未完成的本分区 inference、陈旧 checkpoint/frontier/revision、错误 source operation/request、不同迁移选择，均不能追加 fence。

原 scope、definition、frontier、writer epoch、revision、checkpoint、source operation/request、journal header、观察 anchor、完整 child genesis digest 都进入保存记录。只有尚未保存 fence 时才允许 persist；此时观察 anchor 必须等于当前共享 head，并先为其他分区已有 pending 工作保留原容量。返回的 receipt 字段公开且可复制，源码明确不把它当 target readiness、route 或 effect authority。

精确重试会使用已恢复记录里的原 pre-fence anchor，而不会用其他分区后续推进后的共享 head 重写 genesis 身份。它还重新核完整 child definitions 与记录所有字段；不是只比较某个短 receipt。该行为允许原选择幂等读回，同时拒绝更换 children、顺序、source 或 migration ID。

### 2.3 durable 与错误恢复

`cell_journal.rs::persist` 在实际写入前置 unhealthy，完整 frame 写入和 file sync 后才更新独立 witness；成功后才发布内存 head/length。persist 后的 owner 安装或 receipt 检查失败仍把 journal 留为 unhealthy。恢复通过原完整 frame 链重建 owner，再核独立 witness。

`cell_journal_fence_codec.rs` 使用新的 TAG=6、`HPTACF01` 域、完整 Reader.finish 与固定字段顺序；先核原 header 和前一 anchor，再进入和首次写入相同的 owner fence transition。旧普通 admission/commit/reset 的编码未改。完整但未确认的 fence 必须在恢复中保留；只允许裁去未被独立 witness 覆盖的不完整尾部。被 witness 覆盖的 frame 丢失或坏掉，保持失败，不能修成可写。

历史查询 `cell_journal_history.rs` 重用同一 `apply_frame`，完整扫描到当前 head 后再核 witness；fence 自身不冒充数值 commit，查询还要求该 frame 真正使目标 revision 增加一次并得到对应 decision。历史读的输出是历史状态，不能作为当前训练 permission。

### 2.4 断言覆盖与仍需的执行

五个新的 parent-fence 测试文件全文覆盖：冻结前 token 在冻结后及 reopen 后拒绝；encoder/model/learner/readback 调用次数不增长；不同迁移/children/source/请求被拒；本分区 pending 或已前进来源被拒；跨分区 pending 的容量保留；其他分区继续推进；genesis 子分区再次 split 的冷重开；witness ACK 在实际应用前或后丢失；不完整未确认尾部；已确认历史缺失/损坏；来源字段不符的完整 frame；冻结后 reset/admission/重复 fence 后缀；生产者/消费者两个真实 OS 子进程的重开路径。

新进程测试源码使用当前测试可执行文件和 `--exact` 同一测试名，显式核 parent/producer/consumer PID 不同、原日志与 witness 的保存摘要、模型调用 4/1 以及 consumer learner=0。这里只静读这些断言，没有运行子进程。

剩余实际资格是固定 c39 工具链下的编译、相关测试与宿主集成。source fence 不安装 child、发布版本或切换路由；这些外部 owner 动作仍需要各自真实协议。不能把本次静态通过扩成完整迁移成功。

## 3. 两个新的有限 Bellman 入口

### 3.1 输入和资源域

二者是新增 public API，旧 9 个已审 NDU 源体保持原字。都消费完整声明的有限模型 TSV，要求非空、≤2 MiB、ASCII、结尾换行、行≤512 字节；节点顺序和 layer 次序可在输入阶段核实。图最多 40 层、4096 节点、每层 128 节点；边或 outcome 总数≤16384。所有后继必须进入恰好下一层，包含 count=0 的 outcome；没有以零权重豁免非法引用。所有声明计数、最后一层 terminal、非空 layer、初始 layer 0 和 EOF 都核实。

费用和 terminal 的整数刻度为 10^10；整数与 binary64 bound 的比较先在 u128 中完成，再做带外向扩张的 F64 转换。tick 值上限 4×10^10，故整数本身都能被 binary64 精确表示。tiny bound 的保守拒绝不会错误放入域外 tick。公开域只收非正费用/terminal，不能把私有代数式推广成正 reward 的公开资格。

`progress-tail` 限 delta=1、bound≤4、每节点至多 15 个普通动作与一个明确 WAIT-to-deadline 宏，宏长度最多 39。`stochastic-finite` 使用原 `new_monotone_range_v2` 条件，动作总数≤4096，每节点≤16 动作、每动作≤128 atoms，总 count 在 1..10^9。不是由 decoder 结果自动推断一个随机 law。

`WorkControlV1` 的共享 counter 覆盖 parse/validation、每个 action、tail refinement 和独立 policy pass。两个 probe 自带 30 秒/10,000,000 operations 的库调用控制，以及输入/输出字节上限；但读取 stdin 在创建 WorkControl 之前，最终 stdout 写在求解之后。故 probe 不是完整宿主进程 watchdog，真实调用方仍须给 stdin/pipe、CPU、内存和绝对墙时边界。源码本来就将 host I/O 与原字 hash 的有界开销区别于 operation count，未据此作吞吐承诺。

### 3.2 progress-tail 的数学与选择

`progress_tail_numeric::backup` 在 delta=1 的单确定后继下处理原方程。lambda=0 直接使用外向区间除法。非零 lambda 的原 scalar 只给中心点；新增 cosh/log 有限级数与尾界从该点计算独立残差区间，再通过原 profile 的保守 contraction 界和 successor/reward 区间半径扩张。cosh 循环≤32，log 循环≤256；未达到早停精度时仍保留最后一个有效尾界，并非把超限当精确。

粗 WAIT 宏在负域使用两个正斜率线性包络；仅当粗上界≤某普通动作的已知下界，才避免逐步细化。否则非零 lambda 逐个真实剩余 WAIT 步细化，并与粗包络取交；交为空直接拒绝。普通动作依固定顺序最大 lower 选取，tail 位于末尾且只在严格更大时胜出。

算法分别保存 optimal interval 与 chosen-policy interval。后者沿已经选定的后继 policy 重新 backup，不把 optimistic successor lower 直接当整条策略实现值。最终 gap 是 root optimal upper 减 root policy lower 的外向上界，并以完整负值域的最大差 bound 作合法上截。`root_gate_met` 是模型内的这个 gap≤10^-8；不证明外部 WAIT 交换条件，也不授权执行该策略。

### 3.3 stochastic-finite 的数学与选择

每个动作分别用 successor lower/reward lower 和 successor upper/reward upper 构造全部整数 count atoms。它在已限制的 monotone-range V2 域调用原 scalar，再调用原独立 residual enclosure；不会直接把 scalar 点当严格区间。两端交叉时拒绝。反向 DAG pass 对所有动作区间取逐端 max；实际 choice 是固定顺序最大 lower。第二套 policy 值沿相同已选动作、但读取 policy successors，再做完整 backup。

测试源码覆盖 beta 引起的严格选择变化、独立 dyadic 多层结果、零 count 的非法后继、全零或超额 count、精确 tick 边界、operation budget 与 cancellation。未执行这些 tests；一般域正确性仍依赖原 monotone-range 与 enclosure 的已声明条件，不能搬成普通 hard codec、四模态 encoder 或 HIA native 的新实测结论。两个新 plan 和 probe 都要求 `AuthorityPosture::DENY_ALL`。

## 4. q-factor 误判的明确撤回

固定源码 `progress_tail_numeric.rs:253–280` 的 `geometric(q,n)` 返回 `(q^n,S_n)`，其中 **S_n=q+q²+…+q^n**，不是从 1 起算的和。其基例为 `(1,0)`；偶数递推为 `S_2m=S_m(1+q^m)`；奇数分支再加入已经计算的 `q^(2m+1)`。所以原 `fees = reward * sum` 正确，再乘 q 会错。

当 `T(v)=q(v+r)`，归纳得 `T^n(v)=q^n v+r S_n`。最短反例说明错误草稿不能应用：v=0、r=−1/2、q=1/2、n=1，原式为−1/4；多乘 q 的草稿变成−1/8。现有测试的 −1、−0.625、−0.4375 和 horizon39 的闭式也与原递推一致。

完整更正包：`../progress_tail_geometric_review_correction_v1/CORRECTION_ORIGINALS.zip`，13,152 B，SHA256 `5a1a25317e8cbc4307ef5f7acfc36ed49b309cb98c84168c4181d7a97063dfdb`，Git blob `198c61a63b052fcd12c5457e839294bc72dd4074`。错误草稿未应用、未编译、未执行。更正原件及原误判保留，不覆盖历史。

## 5. 最终可用判断

此固定差分未发现需要作者修改 main 的确定阻断。可以据它判断新增代码与旧 9 文件的真实区别、所声明的数学域、fence 的调用与恢复边界；不能据它宣称 Rust 编译成功、测试已通过、生产部署改变、端到端迁移完成或推理性能提升。

后续若运行资格应直接消费这两个固定 commit/实际工具链，不应用任何已撤回 q-factor 草稿，也不把本审阅扩大成未读取的 research/experiments 整仓内容。B producer、独立 saved reader 与原 HIA 资格仍各用其原 normal、source、实际 archive 和 owner 接受规则。
