# B29 普通功能修复设计与正常回归合同

本文件是静态设计，不含已应用生产 patch。基准为固定 main `9b849ab60cb26677831b3fcac409317093e9585e`，原身份及完整链见 FINDINGS.json。ROOT 已授权下一独立目录准备最小源码修改、原件/新件、统一 diff、适用 AGENTS 与原门；本批冻结后不得覆盖。

## F29-01：在候选 LIMIT 前识别已知 Waiting

现有 claim 已承担 due、sendable view、legacy hold、attempt 与租约领取。最终资格由 fenced wrapper 和实际 SDK gate 继续核验。修复必须只改变“本次考虑哪些原本有资格进入原领取逻辑的行”，不能改变“谁能发送”或“哪次发送已发生”。

建议在候选查询加入精确相关依赖排除：当前 revision 是同 logical output 的非 root，且原 helper 所指 root 当前为 Pending、InFlight 或 RetryScheduled 时，该行暂不占 LIMIT。其余候选继续保留原排序并经过原 helper。实现时须逐项对齐 helper 的 root 定义、revision 关联及状态解释；不能凭字符串相似或另一套未经核实的 stream key 推断依赖。

尤其不能用 inner join 静默吞掉原 helper 会报 Corrupt 的缺失 lineage。只有已确定 Waiting 的关系才被排除。RootFailed 仍沿原 cleanup；root 已 Sent 时仍生成原 replacement。当前 view、due/expired 条件、legacy hold、owner、generation、lease nonce、dispatch/use identity 均不得弱化。

真实 SDK 的 limit=1 必须保留。一次先领取多条会让随后尚未进入传输的消息提前持有 lease，与已存在的 no-prelease 普通回归相冲突。也不能增大超时、重置退避、终结 UNKNOWN 或删除旧记录来使队列继续。

### 正常回归菜单

1. 两个普通 logical output；第一条存在等待其未完成 root 的 edit，第二条普通 root 已到期。limit=1 应领取第二条。等待 edit 的 state、attempt 和 lease 保持原值。
2. 第一条 root 经原合法正常发送路径完成后，其 edit 才可领取，replacement 指向原服务器 event。
3. 关闭并重新打开同一 owner store 后，重复上述领取顺序与原 cursor/attempt/lease 断言。
4. 没有其他可领取消息时继续返回空；RootFailed 保持原处理；已过期 InFlight、未来退避、legacy hold 按原资格处理。
5. 保留 SDK optimization 的“后续消息不预占 lease”既有测试；新增测试只补混合依赖窗口，不删除旧断言。

所有测试为普通有限功能样例，无网络/第三方输入、无故障利用、无 deadline 放宽。测试源码与实际 gate 回执分开归档；本文件没有执行结果。

## F29-02：统一已存在的 opaque cursor 合同

当前 V2 protocol 和 V2 store writer 都接受长度 1–4096 的 ASCII 0x20..0x7e。普通 reader 的 is_ascii_graphic 排除了其中的空格。修复要使已合法写入的数据仍能通过真实 SDK 正在使用的读取路径。

最窄修改可以在 ordinary store token 校验中复用已存在的 V2 token predicate；若模块可见性不允许，则用逐字等价条件并明确避免形成第三套合同。先核真实模块声明/可见性与所有旧 helper 调用者，再确定最终 diff。复用范围应明确记录：若该 helper 同时被旧 writer 使用，旧 writer 将对齐同一 V2 合法值集；这属于持久值兼容性变化，不能误写成“只改 reader”而忽略实际调用者。

不改表结构、存储字节、4096 长度上限、owner/revision/generation、expected-token CAS、decision identity 或 replay 顺序。不能 trim、替换空白、URL encode、丢弃 checkpoint 或改登录状态。空串、控制字节、非 ASCII 和超长值仍不符合既有 V2 合同。此次修复不定义 Matrix 网络规范，也不假定真实服务器曾返回某种 token。

### 正常 typed 回归菜单

1. 通过实际 V2 typed decision 写入合同许可的普通 opaque token，再经 ordinary checkpoint reader 逐字读取。
2. 同一 token 经 unchanged observation 路径，验证没有额外 durable decision 且原内容保留。
3. 下一次 V2 commit 用完整原 token 作 expected-token CAS，验证精确比较仍成立。
4. 冷开后逐字重读并继续正常提交；不能以重新创建 store 或重登代替恢复。
5. 既有边界拒绝、owner/revision/generation/fence 拒绝保持；样例均在本地普通类型/API 层，不能当作攻击复现。

## 构建接线、回归门和范围

后继修复包须固定 production preimage、测试 preimage、Cargo/BUILD/module wiring 和适用 AGENTS。测试入口遵守仓库要求使用 `just test`，格式化使用 `just fmt`；不能把直接 cargo test 当作原 gate 完成。若无 Cargo 依赖变更，不自行扩大依赖/lock 修改。任何必要新测试文件必须核正常 harness 发现路径；不能只保存源码而漏掉目标。

本批只审源码及元数据。后继 ROOT 才能在隔离工作副本 apply、执行 formatter/Clippy/原测试并提交。待 ROOT 回执前，所有回归状态都是“准备”，不是通过。两项改动不证明数值模型、NDU、云端执行或产品全链已经完成。
