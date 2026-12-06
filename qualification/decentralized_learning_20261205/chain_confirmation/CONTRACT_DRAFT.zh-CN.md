# 资源验证合同草案：保持每个 checkpoint，减少重复读取成本

状态：**设计候选；没有内核后端，没有替代原 gate，没有生产激活。**

## 1. 要解决的具体成本

固定 Chain `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` 的独立 History 导入，在一次 W1 的 1,099 个真实进度边界调用完整 Host 读检查。三份原 CI 报告中，Host 占该阶段约 95% 的 CPU。上轮短实验显示仅把 std Metadata 换成 rustix 的较少字段读取，没有足够收益。原始证据与复算程序在相邻的 `CHAIN_CONFIRMATION_LATENCY_HANDOFF.zip`；原 16-worker / 4 秒门保持 `FAILED_OPEN`。

本设计继续保留全部 W1 进度回调、deadline 检查、真实调用线程 CPU debit、原 reservation/refill/settlement 和独立验证。目标仅是把每个 checkpoint 约 37 次文件系统调用，替换为一个有明确同步保证的资源观察。后端实现及性能均待验证。

## 2. 原合同到底保证什么

原实现每次重新观察 boot、实际调用线程的 cgroup、固定父目录的身份/所有权/权限、五个当前限制文件及最终路径身份。它没有承诺发现两次检查之间已经恢复的所有暂态变化，也没有提供跨多个文件的原子快照。资源变化发生在最后一次读取之后，仍可能到下一次检查才被看到。

因此不能把目标误写成“任意时刻撤销都会瞬间停止正在执行的一条指令”。最低安全要求是：**在一次 checkpoint 开始之前已经完成、且到它结束仍存在的违规变化，不得被一个过期缓存隐藏。** 如果引入更强的原子观察或 epoch 的不可复活规则，应使用新合同版本，并明确其更保守的拒绝行为。

原路径：

- [`host_kernel_parent.rs`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-pon-node/src/host_kernel_parent.rs)：每次 fresh open、EOF、身份及最终路径检查。
- [`history_import.rs`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-pon-node/src/ingress/history_import.rs)：真实进度、CPU owner、deadline 和提交后资源处理。
- [`scalar_cpu.rs`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/trillionnium/crates/trnm-pon-node/src/ingress/public_v3/scalar_cpu.rs)：独立于资源观察的实际计费与 settlement。

## 3. 为什么 `cached_passed=true` 不可能保留最低要求

设 `C` 是成功读取后保留的缓存，`W` 是真实系统状态。构造两条执行轨迹：

1. 轨迹 A：初始资源合法；获取缓存 C；没有变化；下一次 checkpoint。
2. 轨迹 B：同样获取 C；随后把配额扩大、将实际线程移出父组，或替换固定路径；缓存没有被同步更新；下一次 checkpoint。

如果 checkpoint 只读 C，两条轨迹给它的输入完全相同。为了让 A 正常前进，它必须接受；于是它也接受 B。原 fresh reader 会在 B 中拒绝。该反例不依赖 hash 强度、签名算法或机器快慢。

签名只能认证某个历史值来自谁，不能证明它现在仍然成立。正 TTL 也不能消除反例：把变化安排在签发之后、TTL 到期之前即可。要同时保持合法世界能前进和违规世界被拒绝，至少需要下列一项：重新观察真实状态；存在覆盖全部相关变化的同步失效通道；或者物理上阻止相关变化直到操作结束。第三项是新的管理员/内核保证，不能由 Node 自己声明成立。

## 4. 候选接口：资源句柄与计费 owner 分开

暂定新 namespace：`trnm-local-resource-fence-v2-draft`。这不是远程 PoUW 凭证，也不能创建 `VerifiedWork`、奖励、CPU credit 或链上授权。

```rust
// 接口规格；当前代码没有此内核 API。
struct ResourceHandle {
    backend_instance: OpaqueNonReusedId,
    boot: BootIdentity,
    parent_incarnation: OpaqueNonReusedId,
    policy_generation: CheckedMonotonicU64,
    policy_digest: ExactApprovedPolicyDigest,
    namespace_profile: ApprovedNamespaceProfile,
}

fn checkpoint(handle: &ResourceHandle, owner: &OriginalCpuOwner)
    -> Result<CurrentTaskResourceObservation, ResourceRefusal>;
```

`policy_digest` 绑定固定路径、原父组身份、root owner/权限条件和全部五个限制的语义值。它不只包含 `cpu.max`。`backend_instance` 与 `parent_incarnation` 分别防止控制器重启和父组身份复用把旧句柄复活；计数器达到上限必须失效，不能 wrap。TID 复用由后端对实际调用任务的观察处理，不能从父组 incarnation 推出任务身份。

checkpoint 具有一个明确的观察线性化点。后端在该点绑定**实际调用任务**及其资源域/命名空间，而不是调用者传入的 PID、缓存的 thread-group leader 或从另一线程复制的成功标志。句柄可以描述共享父组，观察不能被另一线程冒用。

资源变化如果在线性化点之后发生，不会追溯推翻已完成的数学运算；下一次 checkpoint 必须看到它。SQL COMMIT 与内核策略变化之间也不存在凭空的跨系统事务。保持原来的结果区分：native 已提交、最终资源观察失败、deadline 已过，是可以同时发生的事实；不能把已提交有效 packet 重写为数学无效，也不能给晚结果一个按时成功标志。

## 5. 同步失效是后端必须履行的义务

对 policy/父组身份的任何受保护变化，后端必须先把旧代标为不可接受，再使变化可观察；发布新代前完成所有相关字段更新。读取端必须得到同一代的一致快照，或拒绝/重试。若使用 sequence counter 思路，writer 序列化、内存顺序、reader 非无限自旋和对象生命周期都必须另行证明；单独增加一个 `AtomicU64` 并没有覆盖外部变化。[Linux 的 sequence counter 文档](https://docs.kernel.org/locking/seqlock.html)明确区分读一致性与 writer 串行化，并列出抢占及指针生命周期限制。

需要覆盖的变化至少包括：五个控制值及相关 controller 生存期；父目录身份/权限变化；固定路径和 mount namespace 的重绑定；实际线程资源域变化；后端退出、重启、队列丢失及未知状态。某项缺少同步覆盖，整个快速合同就不能声明可替代原观察。

单纯使用 `cgroup.events` 不满足这个列表。其定义的 `populated`/`frozen` 字段不是五个配额文件或每条线程归属的统一版本号；Linux 还允许满足权限条件的线程/进程迁移。[cgroup v2 官方文档](https://docs.kernel.org/admin-guide/cgroup-v2.html)

通用 inotify 也不是完整失效证明：文档列出事件队列溢出、伪文件系统监控限制，并明确说明把文件系统挂载到被监控目录之上不会生成该事件。专门支持通知的 cgroup 文件不能被误推广为“所有 `/sys`/`/proc` 变化都被监控”。[inotify(7)](https://man7.org/linux/man-pages/man7/inotify.7.html)

因此，eBPF/tracepoint 接收通知的实现，除非已经证明所有必需路径的**同步前置失效**、实际任务绑定、无旁路及内核版本覆盖，也只能作为诊断后端，不能提供替代权限。

## 6. 哪些现在可做，哪些需要额外能力

| 内容 | 现有 Node/owner 层能完成 | 仍缺的保证 |
|---|---|---|
| 本进程配置 epoch、revoked/unknown 状态、拒绝旧 handle | 能，用互斥/原子状态及明确的代标识 | 只覆盖经过该 owner 的变化 |
| 原 CPU domain / reservation / live debit / cleanup settlement | 能继续原实现，禁止资源句柄增发 credit | 必须测量新后端本身的 CPU，不能把它移到账外 |
| 不重放旧控制器 session、计数器溢出拒绝、操作收尾 | 能实现 typed handle 与状态机 | 外部控制器 incarnation 的可信来源 |
| 缓存已解析的常量、配置摘要、纯编码结果 | 能，不赋予资源授权 | 不得把“缓存数据”扩大成“缓存当前合法” |
| 发现绕过 owner 的 root 写入、controller 变化 | 不能仅靠本地 epoch | 内核同步失效，或可执行的管理员独占变更规则 |
| 绑定实际线程的当前 cgroup / namespace | 不能靠缓存 PID/TID/leader | fresh 内核观察或具同等保证的接口 |
| 防止 mount/path 替换仍读取旧 FD | 旧 FD 自身不能完成 | 当前路径/namespace 解析保证或可信同步失效 |
| 把 37 次读取降低为一次 fence | 只有 API/数据结构可以先定义 | 必须实现并审计实际内核/管理员后端，再测性能 |
| 证明远端矿工诚实执行/支付公平 | 不能，局部 OS 观察不是网络共识证明 | 独立可验证工作/评估/身份与经济合同 |

可先实现一个 owner-only 包装器，但其 kernel observation 仍调用原完整 reader；它只为操作生命周期与错误归因加边界，不宣称性能收益。真正的快速后端应使用新的显式 profile；后端不存在/未知时必须拒绝该 profile。若需要原 reader 路径，应显式选择原 profile 并记录它，不能静默把未实现的后端包装成快速验证成功。

## 7. 两种可检验部署选择

**管理员独占 epoch。** 管理员控制器拥有固定父组及变更流程，进入变更前撤销旧 epoch、阻止新 acquire，等待或中断在途操作，然后更新资源。Node 只接受该控制器当前 incarnation 的句柄。这适合受管设备，但只能在系统确实阻止其他写入者、绕过控制器的迁移/namespace 变更时减少读取；否则它只是协作协议。不能把“管理员应该遵守”写成内核已强制执行。

**内核当前任务 fence。** 假设提供一个只读 syscall/ioctl，在内核同步域内验证 resource handle 的 incarnation/generation、受保护 policy，以及当前调用任务的 parent/namespace 关系。它不收用户传来的“当前 PID”作为证明。这在结构上可把 37 个跨用户态调用降为一个，但本轮没有这样的实现。即便如此，内核里仍要处理生命周期、权限和变化同步；减少跨边界调用数不是已经证明的 37 倍速度提升。

建议先以第一种的**保留完整 reader 模式**完成生命周期合同，再把第二种作为独立 backend 原型评审。原 Chain 的确认 gate 与默认生产行为保持原样。

还有一个应优先比较的内核原型：**在同一个同步入口内重新读取全部 live 字段，而不是缓存 policy 判定**。它可能减少跨用户/内核边界次数，同时不依赖覆盖所有写路径的失效通知。代价是仍要处理对象锁、当前路径/凭据、控制器生存期，以及多个字段之间的一致性；本轮也没有该接口。若仅承诺原 reader 的稳定状态观察语义，可保留顺序观察；若承诺单一线性化点，就必须另行证明跨字段的一致快照，不能混用这两种合同。

不能把异步 I/O 队列或用户态 daemon 直接称为“同一个调用”。后端必须证明观察的是原调用任务，而非 helper 的 thread/cgroup；helper CPU 若不在原调用线程时钟内，也必须纳入原 scoped-worker 计费。否则省掉的是检查/计费语义，而不只是 syscall 开销。

## 8. 必须能推翻设计的测试

1. 获取成功后，在下一 checkpoint 之前扩大配额、改变 burst/swap、改权限、替换父路径；旧句柄不得继续给出当前合法。
2. 把当前线程移出允许父组，而 policy generation 不变；generation-only 方案必须被反例推翻。其他线程/leader 的合法状态不能替代它。
3. 后端重启且数值 generation 重回零；旧 handle 不得因相同数字复活。计数器 wrap 也必须拒绝。
4. 在每一步 acquire/read/final-fence 之间插入失效、更新、迟到通知及未知状态；若不存在一个合法观察点，不得成功。
5. 事件缺失/overflow、mount 覆盖、旧 FD 仍可读但固定路径已不同；缓存方案不得把事件队列为空视作资源未变。
6. 原 1,099 checkpoints/页仍全部真实执行，CPU 计费仍在原 domain、原 start reserve/refill 下结算，截止时间和 offered pressure 不变；不能因记录慢/快改变通过条件。
7. 提交已经完成但 final fence/deadline 失败时，持久化事实与失败回执都保留，冷恢复不能倒退 revocation/epoch。
8. 性能比较必须报告后端模式、实际系统调用和 CPU、本机同输入 AB 次序、原 25% 父组及 16-worker 结果；不能用纯状态机通过或未配置父组微基准代替原 gate。

伴随的状态机/文件描述符反例程序只验证这些**逻辑缺口**与普通文件系统机制。它不模拟 cgroup scheduler、不构成内核后端、也不产生性能或原门成功的证据。

## 9. 条件性安全论证与实际反例结果

令旧句柄为 `h=(instance, generation, parent)`。假设后端满足：所有会使受保护 policy 不符合原已批准值的变化，都在可观察之前使旧 generation 不可接受；generation/incarnation 不重用；checkpoint 获取真实当前任务与当前路径；未知状态拒绝。

在这些假设下，若 checkpoint 接受，则 instance/generation 与 h 相同。若 policy 已被更改，完整的前置失效必使代不相同或状态未知，与接受矛盾；若当前任务或路径不合法，fresh context 必拒绝，也与接受矛盾。因此在声明的观察点，接受蕴含资源合法。这个论证只把义务分解到了后端，并没有证明 Linux 已满足这些假设。漏掉任意一条相关写路径，证明前提立即失效。

`falsify_resource_contract.py` 本次实际得到：

- 9 个不安全设计的具体反例，包括**对同一个候选 fence 漏掉一个 policy hook**后立即出现的 false acceptance。
- 在“同步覆盖完整”这个显式假设下，枚举长度至 4 的 7,381 条事件轨迹；未出现 false acceptance，并保留合法不变状态与 fresh reacquire 的正例。这是有界状态检查，不是无限执行或真实内核的验证。
- 对读三步/写三步的两种协议，各枚举 20 种交错。先失效再写入没有在旧 generation 下接受无效 payload；只在写完之后发布 generation 出现实际反例。
- 在真实私有临时目录中执行 rename/重建：旧目录 FD 的 inode 和旧合法 `cpu.max` 文本保持不变，但原路径已经指向新 inode 与非法文本。这部分执行了真实文件系统调用；没有修改 cgroup。
- 实测模型执行区间的进程 CPU 约 0.211 秒、wall 约 0.214 秒；该计时从进入 `main` 后开始，止于结果序列化之前，不包含解释器启动/import。0 GPU、0 原 gate 重跑、0 cgroup 改写。精确数值与完整轨迹在 `MODEL_RESULT.json`。

状态机另绑定了每次 acquire 的 task incarnation，这是它采用的较保守操作句柄 profile。上面的共享父组句柄接口只要求每次观察真实调用任务；它不要求所有合法线程共用同一 task incarnation。该额外模型条件不能被当成已经证明了任意跨线程共享实现。

下一步若实现内核后端，应先让上述同一个 missing-hook 反例在**实际变更接口**上被拒绝，再扩大到五个控制值、父组路径/权限及逐线程迁移的原生竞态。纯模型的 `0 false acceptances` 不得自动升级成后端已完成。
