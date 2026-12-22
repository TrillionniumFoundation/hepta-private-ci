# §9C.2 durable readout：独立持久化静态审阅

2026-12-21。范围为冻结 candidate-9c2-core-v1 的文件身份、journal、状态重放及其与 façade 的接口。没有编译、测试、模型运行或故障注入；“静态未发现直接阻断”不等于运行通过或部署资格。生产候选未修改。

## 结论与固定范围

全文读取五个冻结 readout 源文件与 MANIFEST，并核对实际 FileAnchorWitnessStore、bounded codec、CellHeadV1 输出边界及 Windows 依赖。重点是 files、journal、state 三模块；façade/types 由另一位审阅者主审，本审阅也读其原字核对调用顺序。

在 g2、same-model、host-owned 文件句柄合同内，未发现必须先改生产代码的直接阻断。每个实际文件先登记再加锁、文件对进入持久 header、完整检查点绑定 header、单个完整未确认尾帧、witness 前缀精确核对、pending 恢复先 Aborted 再增 epoch、原生输出有界校验等不变量都有具体实现。真实文件/跨进程/故障边界仍须以实际正常门槛证明。

本实现不表示 canonical CNS、整 Cell adopt、g3 fit 或跨模型替换。历史 receipt 不授予权限；live output readback 仍读取当前真实 owner。

冻结根：/private/tmp/hepta-ridge-runtime-owner-d01ae8c518bc/candidate-9c2-core-v1/。MANIFEST SHA256 为 dabc15e42e9ec18fb7932793ba0d7fef23c522701bf9987f7ed42ea2d6125ac0，标注 base codex tree 0c6ac7368da92e1b0d6964357a185526cdf1ad88、prior 9C1 freeze candidate-9c1-core-tests-v2，尚未测试。

| 冻结源 | 字节 | SHA256 |
|---|---:|---|
| shared_ridge_readout.rs | 10699 | 5f2164dc64bdab602d5b25b9b371c61ff1a92fb3fa7ac0bdda701033003d6864 |
| shared_ridge_readout_types.rs | 3538 | c971617ee4e82d586614076dffd71021d5c0a43eefb9b564258834eeab1fd2a1 |
| shared_ridge_readout_files.rs | 2856 | 2a8f1b05b9c96a4735dbaeebe4bc3fc3f8f86205e42d7422ec7af0bb993bf57c |
| shared_ridge_readout_state.rs | 6958 | 1cffd5d33c861d5c5e98bbfce860b1e86c5d1bd9c90f0295a6ea7a2d1a842eb0 |
| shared_ridge_readout_journal.rs | 9485 | 9ea9cbb93e91112f5211f5d6644d2b8db096db3d786d158e1306062097e3fea5 |

依赖读自该工作根 source/，实际摘要和原字见 SOURCE_READ_PINS.json 与 dependencies/。原 MANIFEST 另含 lib.rs；本报告不把 manifest 记录某文件冒称为独立全文审阅该文件。

## 1. 文件对与单 writer

PairLease::acquire 对 journal 和 witness 各自获取真实文件身份。Unix 使用设备号/inode，要求 regular file、单链接、0600；Windows 使用真实 volume/file index，拒绝多链接及 reparse。两文件必须不同。进程内集合登记每个文件，A/B 与 A/C 的单文件重叠也拒绝。

登记在任何 try_lock 之前，来自已持有 slot 的 try_clone 在再加锁/再解锁之前失败，避免同 open-file-description 的意外解锁。Journal 字段顺序为 LockedJournal、FileAnchorWitnessStore、PairLease，真实锁在身份登记撤销前释放。构造局部变量先 lease 后锁，失败时的逆序析构也符合要求。

这是 readout owner 的排他合同，不是全进程所有其他 API 的通用文件注册器。调用方仍须提供合法排他的 host-owned 句柄；虚拟路径、manifest 或 bool 不能代替它。

## 2. 逻辑 binding 与实际文件身份

RidgeReadoutBindingV1::digest 只表示逻辑模型、来源、Memory namespace，本身不含实际文件对。不能声称该字段单独证明文件身份。

header 另外保存 PairLease.digest、record_capacity 及完整 binding，open 必须与实际文件匹配。每个 frame 的 checkpoint 输入含 header_digest。完整 version 同时含 binding、epoch、JournalAnchor；complete 比较 ticket.version.anchor 与 pending.anchor，require_version 比较整个 version。因此同模型、同 slot 字符串、同 epoch、同请求的另一文件对也不能借用完整票据。复制到新文件对的 journal 会先被 pair/header 检查拒绝。

后续调用者不能把仅提取的逻辑 binding 或 epoch 当作完整 CAS 身份。恢复依赖原实际文件对，不承诺字节复制到新 inode 后透明续用。

## 3. 完整尾帧、ACK 与 pending

Journal::open 以 16 MiB/4096 records 为上限逐帧读取。完整帧检查长度、checksum、前驱、sequence、epoch、事件转换及完整消费。witness 已确认序号必须在重放 receipt 中存在，checkpoint 必须完全相同。

完整重放数量只允许 acknowledged_count 或 acknowledged_count+1。后一种先 sync_data journal，再对真实 witness 作 +1 CAS。正常 append 在 witness 成功前保持 poisoned，不更新内存状态，合法 writer 不会继续写第二个未确认完整帧。

残缺尾部仅在完整帧数量等于已证明 witness 前缀时截断并同步；一个完整未确认帧后再有残缺第二帧会拒绝。完整 checksum、前驱、转换无效时拒绝，不静默丢弃完整坏帧。

两种恢复必须分开：

- 完整 Complete 已落盘而 ACK 丢失：补 witness，保留原输出和原 receipt，不重新 forward。
- 只有 Begin：live open 写 Aborted，随后 EpochAdvance；旧 ticket 不可续用。History::recover 只恢复历史，不推进 epoch、不使 pending 可执行。

既有 FileAnchorWitnessStore 对自身部分记录长度会拒绝。这是不可判定状态的关闭策略，不表示所有断电位置都自动修复。文件对同时被外部替换、删除或损坏也未被这一局部 append/witness 合同普遍解决。

## 4. 预算与错误关闭

witness 同样最多 4096 条，每次 CAS 必须 sequence+1。readout 容量持久化，open 不接受临时改预算。

begin 完成当前 owner、feature 检查后 reserve(3)，为 Begin、Complete 或 Aborted、随后恢复 epoch 留位。live reopen 有 pending 时 reserve(2)，否则 reserve(1)。空间不足不会先写 Begin 再发现不能合法收尾。

有效范围 3..=4096，但容量 3 在 Bootstrap 后仅剩 2，首次 begin 会被 reserve(3) 拒绝。因此“有效容量 3”不等于“能执行一次调用”；这是应测试和说明的边界，不是已证明的安全缺陷。Bootstrap 后至少容量 4 才覆盖一次 begin 的完整预留。16 MiB 的保守预留也可能更早拒绝，不能宣传保证完成固定数量业务调用。

append 在首个 I/O 前置 poisoned=true，只有 journal 同步和真实 witness CAS 均成功，才更新内存并清除 poisoned。中间错误保持关闭。façade 在 await 前取走 parent/loaded，错误或取消不能留下可继续消费的半完成对象。

## 5. 输出结构与状态机

Output::validate 检查 cell/head、非零 action_digest、精确 action_width、logit/value/uncertainty 的 ±8·2^24 范围、uncertainty 非负、abstain 只为 0/1。实际 CellHeadV1::evaluate 使用同一 MAX_CELL_HEAD_Q24_V1，负 uncertainty 同样拒绝；未发现合法 native 结果因两套不同数值边界而不能提交的路径。

action_digest 是原始 native 输出字段，绑定 head、generation、encoder、input/feature 及输出；恢复不重算 forward，也不独立重算该 digest。前提是实际持有文件对和 witness/append 顺序产生的 host-owned 历史，不能将任意不可信字节写成获得授权的依据。当前来源授权仍由真实 owner 读取。

State::apply 限定 Bootstrap 起点、单步 epoch、单 pending、operation ID 不复用；Complete/Aborted 仅消费对应 pending。原 request ID 与 feature 向量一同保存，readback 必须逐项匹配。历史接口不返回 output；撤回后历史可读与 live 输出关闭必须分别理解。

## 6. 实际资格建议

下表是本静审提出的场景，不是本审阅运行结果。

| 场景 | 应有结果 |
|---|---|
| 共享 journal、共享 witness、try_clone 重入 | 锁前 Busy；原 owner 保持可用 |
| 相同逻辑 binding 的不同实际文件对 | 跨 pair version/ticket 拒绝；克隆文件拒绝 |
| 一个完整未确认 Complete | 仅补 witness，原 output/receipt 不变，forward 不增加 |
| 真正 pending 冷恢复 | Aborted、epoch+1，旧 ticket/operation 复用拒绝 |
| 完整未确认帧加残缺第二尾 | 拒绝并保留，不套单尾修复 |
| witness 前缀后的单独残尾 | 仅截到已证明前缀，不减少确认历史 |
| 缺已确认帧、完整坏帧、错前驱 | 拒绝，不静默回退 |
| 容量 3/4、末端、witness 满 | 提前拒绝不可预留调用 |
| 输出维度、范围、abstain 非法 | codec 或状态机拒绝 |
| source 撤回后历史/readback | 历史保持，live 输出关闭，无新 grant |
| 真实跨进程重开 | 实际文件身份、锁、ACK/epoch 一致 |

实现作者随后通知已开始 gate-source-attempt2，十个 C2 测试覆盖其中多类场景，并说明跨 pair ticket、多完整 unACK 尾尚未独立列测。本审阅没有读取该次完整运行日志，不将这些通知写成 PASS。作者称三持久模块仍同字，façade 新增错误携带原 commit receipt 的变化也不在本文冻结身份内。

## 7. 未扩大的结论

没有证明 Windows/Linux 的实际运行资格，没有把此前取消的 Linux 门槛改记通过，也未改变原 V1 fit、owner、数值或容量语义。交付的是静态持久不变量和明确运行要求；最终通过数、PID、日志、source 身份须由独立实际门槛补齐。
