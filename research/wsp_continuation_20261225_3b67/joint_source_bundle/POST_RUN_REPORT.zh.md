# 第一世界联合策略包：实际原生资格结果

冻结协议 v5 的 q3 已完整通过，进程 exit 0。它把已有 K32 根门、实际 159 参数内核、固定的状态特征合同和两份既有参数对象纳入同一个不可变策略包，并在真实 owned/HIA 接口上检查发布与恢复。正式 Runtime provider 尚未接入，生产采用仍为 false。

原结果为 239,476 字节，SHA256 `2b09a96b1cdc3c2411f0e55f05b5308a8c3ba6a04ecbe49e7163d6f466951fc4`；冻结协议为 `62b104d4426abe3ed2bab9e40b37c5710839d4ad3e06583ce6c473313739b4aa`。`PUBLIC_RESULT.json` 是明确标注的去路径派生摘要，原科学与工程结果未覆盖。冻结前 README 和各历史协议原样保留，待执行措辞由本报告给出实际终态。

## 原生调用与关闭状态

| 独立 journal | 实际 owned 用户内核调用 | 已持久完成 | pending | 最终活动 lease |
| --- | ---: | ---: | ---: | ---: |
| 主资格 | 44 | 44 | 0 | 0 |
| 故意丢失 owned 完成记录 | 9 | 8 | 1 | 1 |
| 合计 | 53 | 52 | 1 | 1 |

主 journal 的两组参数各执行八次质量检查，核对完整六路 Q192 分数、目标动作和最低合法索引 tie。随后执行三条真实 source 子图路径，以及根边界、四个根门中断窗口和整包回滚。保存的主 SQLite 有 44 个 complete owned 记录、23 个 inactive lease，活动 lease 为 0。最后选择完整 `read_reserve_k0` 祖先对象，生成新的 generation 8、epoch 11；1272 字节参数恢复为原 `d4e8466c…` 身份，K=0、η=1。publication/rollback 选择不可变对象，没有原地改写参数字节。

UNKNOWN journal 的第九个内核实际返回，但进程在官方 owned 完成提交之前被 SIGKILL。旁路日志看到了原生返回，原调用权威仍只有 pending。对原 key 的两次查询、新 episode、新 stage、发布、终端确认、unstarted abort 和 root release 的尝试均被拒绝，没有重抽、补执行或增加用户内核调用。显式安全关闭只释放空闲 affine lease，保留 pending root lease。这里的残留是被验证的安全阻断，不能称全部清理成功，也不能把旁路观察改写成 owned 已完成。

HIA 正式准入还执行了每个 journal 的两个根 workload case 和一个 affine case，以相同 artifact 作为 baseline/candidate，经过 Core 检查、encoding、evaluation 和 adoption。这些正式 workload、编译器 helper 等成本与上述 53 次 owned 调用分开，不计成模型 forward，也没有绕过采用门。

## 有限路径与绑定

三条执行路径共有根 0、节点 2、9、23、66、149，分别在 389、391、392 终止；动作依次为根 WAIT、WAIT、WAIT、WAIT、READ、WAIT，然后 STOP=0、SUBMIT_1=5 或 SUBMIT_0=4。八个 continuation 行不是单条全部访问的八步轨迹。终端 receipt 与原 episode 和整个 bundle 绑定，只有明确完成确认并安全 close 后才允许发布下一版。

参数、K、η、53 维特征顺序、q0、legal mask、tie 规则、数学证据、真实 slot/generation/artifact、实现身份和物理 journal 都受到同一包绑定。主资格记录了九个单调 generation，整包祖先恢复保持 K 与参数一致。旧 episode 不会因新 head 而重新解释。host 仍负责可信的状态、fee、tick 和分支身份；本组件只接纳固定 source 观察与边，不执行完整 encoder，也没有验证环境分支概率。

## 中断与冲突结果

实际八个 SIGKILL 窗口包括：draw 提交前、draw 提交后、owned 完成后、joint 完成后、publication 提交前后、rollback fence 后，以及独立 UNKNOWN 场景的 owned 完成丢失。四个可恢复根窗口各产生总共一次用户内核调用；已提交 draw 保留原值，未提交 draw 不被冒充成已持久历史。完成记录存在时原 key 返回原结果。

真实子进程持有全操作 `flock` 时，父进程的新 begin 和 publish 在建 owner、抽样或 native 前返回 BUSY；只读 inspect 仍可读取已提交状态。另有 16 个同 key 请求通过线程并发检查。这里的锁是合作式 journal 互斥，不能防止拥有底层管理员权限的调用者直接绕过组件。

39 条检查记录还覆盖错误 η/K+1/参数/特征/质量范围、slot generation 和物理 journal，typed head CAS、请求跨类冲突、活动与终端未确认 episode、非法 source 顺序/emission、错误终端 receipt、祖先缺失后 fence 保留、部分 acquire 安全取消，以及复制数据库恢复身份拒绝。祖先损坏与 slot 缺失均为隔离 fixture；测试显式恢复保存的原元数据，产品没有自动修补这些事实。

## 失败历史与成本

q1 在 `hia_context` 阶段因根标量 workload 使用 v2 且缺 export 字段而拒绝；q2 在 `hia_candidate` 阶段因根源码首行是 hia-asm.v2、声明却为 v1 而拒绝。两者均没有 owned 表、slot 或 lease，没有用户内核执行。v3 的空 export 方案在纯静态 schema 核对时被拒绝，从未执行。所有原日志、结果与协议都保留。

最终 driver 按固定源码和既有成功驱动明确选择：根 workload.v1、hia-asm.v2、`root_action(u32,u32)`；affine workload.v2、hia-asm.v1、`affine159_q96(readbuf,mutbuf)` 和 4096 字节 export。已核 workload、format、exports、entry、预算结构。产品 core、两组参数、矩阵和断言没有因这些准入失败改动。修改分别冻结，得到复核后才使用全新隔离目录执行；没有重试未知效果的原调用。

q1/q2 wrapper 墙钟分别为约 1.273 和 1.522 秒。q3 wrapper 墙钟 33.352213857 秒，driver 内部墙钟 33.020677796 秒；driver 自身 CPU 17.931754947 秒、峰值 RSS 54,192 KiB。自身 CPU/RSS 不是子进程树的完整成本汇总。原始 SQLite、缓冲区 artifact、进程日志和失败目录进入私有证据归档。

## 仍然保留的质量限制

本轮新增模型或 encoder forward、backward、PMF、LP/DP、世界数均为 0。两份候选和 K 没有重新选择。K32 在 secondary law 的 J 低于 K0；两 law 非退化门没有通过。根 K0 的动作是 SUBMIT_0=4，不是 STOP=0。原风险预算和 K+1 拒绝只继承固定数学证据，不能把本工程资格当作新的风险总体统计。

资格注入确定 draw 以检查边界和恢复，未证明生产 RNG 的均匀性或与未来条件独立。完整 encoder、跨世界、交易权限、外部动作消费的 exactly-once、自动找到最优权重以及新增物理调用成本纳入 NDU 均未完成。encoding 依据同一固定实现重发射字节，也不是独立编译器语义证明。上述限定在公开摘要中逐项保留。
