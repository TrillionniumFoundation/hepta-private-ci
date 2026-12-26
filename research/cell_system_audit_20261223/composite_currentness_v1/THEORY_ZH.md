# Sparse/MEM 组合观察的条件正确性与不可续期截止时间

状态：2026-12-23 的源级推导，针对正在实现的固定两成员 CJ04 读取。本文不记录新的 Rust、HIA、模拟或评估执行。当前集成基线为 `ef28ec33229ae57aeae60a04e986197756711277`；实现候选尚未发布，最终冻结和实测另行登记。

## 1. 细胞之间首先需要明确读取哪一代状态

记忆、预测和控制分别正确，也可能因使用不同上下文、不同 owner 世代或已经失效的结果而组成错误决策。这里建立最小的跨类型观察：同一 CJ04 owner 内恰好一个 Sparse 和一个 MEM 当前完成态进入同一次 scorer。七种功能谱系可以共享这类基础，但成员数的增加本身不产生跨成员事务、联合学习优势或自主改进能力。

用 `J` 表示成功打开或恢复的 owner，`H` 表示冻结 header，`A=(n,d)` 表示全局帧 anchor，`S,M` 表示两类完整 snapshot，`R_S,R_M` 表示各自原操作的完整 receipt。查询 `Q` 固定 header、anchor 和两项 scope/definition/frontier/epoch/revision/checkpoint/operation/request。读取失败后不能自动用更晚的 anchor 替换 Q。

## 2. 条件与信任边界

1. owner 按既有打开、恢复和单写者合同构造，状态与验证过的日志前缀一致；正常 Rust 所有权和 owner 锁保持有效。
2. 独立 witness 对同一 owner 作用域给出真实当前 anchor，并遵守原有单调合同。它不是任意调用者返回的自述数据。
3. agent、run、principal 与真实 RunStart/host identity 相符；两成员 cell_id 不同、principal 非零、typed catalog 类型正确。
4. scorer 是安装的可信 host 组件。本接口不向它传 journal、native/control 或 result-readback port；这不是对任意 Rust 实现无外部副作用的语言级证明。
5. 绝对截止时间映射到 Instant 时，provider 与本平台 Instant 具有相同推进语义，在同一 epoch 内给出保守样本。epoch 字节相等与数字不倒退，不足以证明这一前提。

当前 `require_healthy` 只检查内存健康状态，组合入口检查内存 owner、原完整材料和独立 witness，不是每次读取都重扫磁盘。冷打开仍执行既有恢复验证。任意绕过单写者锁的外部文件改写，不由一次普通 readset 自动检出。

## 3. 命题一：同一 anchor 下的两成员当前观察

**命题。** 满足 §2 条件时，`witnessed_sparse_mem_readset(Q)` 成功返回的 O，在该方法最后一次成功 witness 读取的观察点，是同一 J、H、A 下的两成员当前完成态。

**证明。** 入口检查 CJ04 header、固定 scope 关系和 `J.head=Q.anchor`。两成员分别解析到 typed partition 和原 operation/request，拒绝目标 pending，检查当前 definition/frontier/epoch/revision/checkpoint。MEM 还要求完整 `receipt.after == snapshot`；Sparse 检查 receipt 的 scope、frontier、bundle、checkpoint-after 与当前状态一致。整个方法只借用 `&self`，没有交出可变 owner，正常 owner 操作不能在检查与复制间推进本地状态。逻辑材料界检查先于复制。复制后的最后一次独立 witness 读取仍须等于原 anchor，否则没有成功返回。因此 O 的两成员来自同一验证过的 owner 前缀，在所述 witness 观察点对应其当前 head。证毕。

“同一当前前缀”允许两类生产操作在不同历史时刻完成。证明并未要求两成员由一次跨成员生产事务同时提交。

## 4. 命题二：复核原观察而不追赶新状态

**命题。** `require_sparse_mem_readset_current(Q,O)` 成功时核对的是原 O。目标 pending、原键失配、完整材料变化或全局 anchor 不匹配均导致拒绝。

**证明。** 方法重新取得借用材料，复用当前键检查；逐项比较外层与内层 header/anchor、两完整 snapshot、两完整 receipt 及逻辑材料字节数，最后核对独立 witness。返回类型为 unit，没有替换 capture 的成功返回值，也没有 prepare、admit、commit、recover 或 history 回退。故成功分支不能把原观察悄悄更新成另一观察。证毕。

即使 activation 或 MEM first/latest 数值相同，新 revision、epoch、frontier、operation 或全局帧也不同于原查询。其他 partition 的 append 同样使旧全局 anchor 失效。这是保守的一致性选择，代价是也会拒绝某些与本次数值无关的并发推进。

## 5. 三次 witness 观察的准确范围

候选正常路径在 capture 返回前、scorer 前、scorer 后各做一次新的组合 witness 检查，均要求原 anchor。owner 锁在 scorer 期间保持；canonical 消费私有 completion 时再检查上下文、模板、两 scope 和原到期点。

在真实单调 witness 条件下，一次合法推进不能在后一次检查中被当成原 anchor 接受。若 store 可以在两次读取间任意伪造值并回退，有限次采样无法证明区间内没有变化；这种行为违反 §2。

最后一次检查后外部 witness 仍可推进。普通完成品证明已经发生的读取和评分观察，不保证直到外部动作实际执行的每一时刻都保持该 anchor。需要覆盖动作执行时刻的需求，由最终使用检查、supervisor fence 或专门读租约合同实现。

## 6. 命题三：源生产身份与本次使用分别绑定

两项源 operation/request 保持原生产身份。新 read-use 固定本次 run、snapshot、objective、candidate set、predecessor、完整 template、query、clock epoch 和绝对 deadline。组合 state identity 包含共同 header/anchor、两源身份与原 receipt；feature identity 再连接本次 canonical input/read-use。

**命题。** 在既有身份比较合同成立、host 正确认证 scope 的条件下，合法返回的 policy 使用原两状态观察和本次模板身份；正常 scorer 返回不能替换 objective、候选身份、assignment 或 state/feature 绑定。

**证明。** stage 评分前核对 read-use 与实际 input/template。评分后，将允许变化的候选评分、completeness、state 字段还原，再与原模板作完整相等比较；同时另检候选身份、assignment distribution、组合 state、feature snapshot 和 runtime commitment 结构。随后复核原 readset。canonical 消费时再次检查两 scope、模板及原 read-use；失配均失败，未安装单边状态或旧评分回退。证毕。

身份相等与来源认证分属两层。合法字段的比较不能替代真实 RunStart、签名信任及独立 selected evaluator。scorer 仍可能返回结构完整而质量很差的分数，命题不证明评分准确性。

## 7. 命题四：截止时间的保守映射

设 C(t) 是固定 epoch 的绝对单调钟，单位微秒；D 为原 read-use 的绝对截止点。m0 是本地 Instant 在调用 provider **之前**取得的时刻。provider 在不早于该时刻的 t1 得到保守样本 `c+ >= C(t1)`。假设 C 和本地 Instant 具有相同推进量。

定义 `r=D-c+`，要求 `0<r<=当前阶段 budget`；私有到期点固定为 `e=m0+r`，后续阶段不续期 e。

**命题。** 消费时满足 `Instant(t)<e`，则 `C(t)<D`。

**证明。** 同推进量给出 `C(t)-C(t0)=Instant(t)-m0<D-c+`。由于 `t1>=t0` 且钟单调，`c+>=C(t1)>=C(t0)`，所以 `C(t)<C(t0)+D-c+<=D`。证毕。

这解释了为什么 m0 必须在 provider 调用前取得：读取 clock 耗费的时间不能免费返还。纳秒转换微秒采用上取整；向下取整可能额外放宽不足一微秒。producer 可以用原下端点加固定窗口保守建立 D，冷消费者保留同一个 D。

本地 budget 是执行上界检查，绝对 D 是不可续期的使用身份。冷读取可重新映射自己的 Instant，但不能改变 D；新剩余量来自当时的同一绝对钟，不是重新得到完整窗口。当前实现检查剩余量与阶段 budget；不能声称每个 budget 字节都已包含在 read-use digest 中。

## 8. BOOTTIME 反例与实施修正

最初资格草稿从 `/proc/uptime` 读取两位小数的 BOOTTIME，再映射到 Instant。Linux BOOTTIME 包含休眠，而当前 UNIX Instant 使用 MONOTONIC。即使把 uptime 按 10 ms 上取整，并绑定 boot/time namespace，也未满足命题四的同推进条件。

源级反例：scorer 后的 BOOTTIME 检查通过，原期限只剩 1 s；主机随后休眠 2 s，再进入只检查 Instant 的 completion 消费。BOOTTIME 已过期，而未计算休眠的 Instant 仍可能未过期。本反例没有实际休眠、修改主机或执行 native。

批准的最小修正使用既有 rustix 安全接口 `clock_gettime(ClockId::Monotonic)`，启用既有依赖的 time feature，冻结 clock kind、boot、当前 thread time namespace 及原始秒/纳秒样本，并保留微秒上取整。生产 provider 合同明确要求与本平台 Instant 同推进。Cargo/锁门禁按实际变更和仓库规则执行。最终修订源与命令结果另行冻结。

这不能推广为所有系统的 Instant 都有相同休眠语义，也不能认证恶意或停走的 clock。

一手依据：[Rust Instant](https://doc.rust-lang.org/std/time/struct.Instant.html)、[Linux uptime 实现](https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux/+/master/fs/proc/uptime.c)、[Linux clock_gettime](https://www.man7.org/linux/man-pages/man2/clock_gettime.2.html)。实际 rustix 1.1.4 编译源由实施资格冻结，网页 latest 不替代它。

## 9. 有界材料与有界执行

固定支持域下，query 最大逻辑字段数 1,480 B，完整 readset 最大逻辑字段数 53,615 B，分别小于 2 KiB 和 128 KiB。分项见 `LOGICAL_BOUND_ARITHMETIC_V1.json`。先在借用材料上计数，再复制一次 readset；复核只比较原材料。

逻辑计数包括字段内容和一次 Arc 所指 representation，不计 Vec 容量、分配器元数据、身份构造临时缓冲、模板/scorer 副本、既存历史、冷恢复或 RSS。不能据此断言全部物理内存小于 128 KiB。

scorer 在持有原 worker permit 和 owner 的线程运行。请求超时后，工作未终结就不返还 permit；迟到完成不能成为可用 policy。这防止把超时当作免费取消并无限新增后台工作，不证明任意 scorer 都终止，也不保证永不饥饿。

## 10. 条件进展性及七类细胞的下一步

若两个目标完成、原全局 anchor 不推进、witness 正常、clock 符合 §7、scorer 与后续验证在剩余时间内返回合法材料，这些检查不会因正常读取自身而拒绝工作。这是有条件进展性。

如果每次读取前旁观 partition 都推进全局 anchor，旧查询会一直拒绝。host 可以明确建立新的 read-use，并记真实计划和成本；它不能把隐式替换旧 Q 称为同一原请求的无代价重试。未来可研究成员依赖集的版本化观察，但须重新证明 catalog、pending、一致性、恢复与最终使用语义。

PERC/MEM/PRED/CTRL 的互用首先要说明源在哪里完成、本次读哪一代；VERIFY 才能检查实际被选材料，ACT 才能在使用点复核，LEARN 才能把更新归因到真实输入。这比把七个名称变成七个进程或七个大模型更基础。

双输入因果资格应分别固定 MEM 改 Sparse、固定 Sparse 改 MEM，观察真实 selector 的选择；生产和冷消费分别计账。两项成功只能证明两状态被消费。自主改进还须由系统提出候选、付出真实成本、独立评估、通过当前选择与最终使用采纳，并持续在未参与选择的任务上获益。外部助手改代码和补测试属于本次工程工作，不属于系统已自主完成的 RSI 轮次。
