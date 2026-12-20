# F23-01：target-host 测量 example 的目录句柄兼容设计

## 定位与状态

这是普通平台兼容问题的静态定位。未执行 Windows example 或测试，未应用补丁，未将源码推断写成实际失败回执。它影响测量入口的可用性，不能替代模型训练、性能或全仓完成结论。

固定源 `codex-rs/hepta-learning-ledger/examples/target_host_qualification.rs`，blob `61c2527e300ca4a828e7d78903864b3916c2a72b`。五处目录句柄在 116、117、138、173、174 行都调用 `File::open(&root)`。同仓已读 `hepta-intelligence/src/evaluated_shadow_tests.rs` 113–130 行及 `evaluated_shadow_segment_tests.rs` 20–36 行明确将 Windows 目录打开分支写为 `OpenOptions::new().read(true).write(true).custom_flags(0x0200_0000)`，并保留后续真实 directory sync 校验。ledger Cargo.toml 的 33–35 行有 Windows 依赖分支；example 没有 Unix-only 编译或运行约束。

因此当前 example 没有沿仓内现存方式获得 Windows 目录句柄。若 Windows 属于该 example 的目标平台，预期在建立/轮换/恢复 ledger 目录句柄时失败；实际平台结果尚待正常验证。若维护者明确只支持 Unix，应把该限制写入入口和运行合同，而不是留下看似跨平台的 target-host 输出接口。

## 最小改动

只在此 example 内增加一个 `open_ledger_directory(&Path) -> std::io::Result<File>` helper，采用上述已有的 cfg 分支；将五处目录打开调用替换为它。非 Windows 分支继续使用 `File::open`。复用已有标准库 `OpenOptions`，不新增依赖，不改 ledger API、锁、writer fence、trust、独立 witness、sync、资源上限或接收判据。

不改变三个固定 false 字段：power-loss-qualified、longitudinal-efficacy-qualified、production-activation-authorized。RSS 在不支持 /proc 的平台仍为 None；不要伪造内存数值。percentile 的既有低阶顺序统计约定也不在此修复中偷偷更换。源 commit/tree 与 binary digest 的记录不等于证明构建目录无未提交改动，发布方仍需自己的正常构建来源证据。

## 窄验证门

通过仓根 AGENTS 规定的 `just test` 执行新增普通回归，不使用直接 cargo test 替代。应在原生 Windows 和既有 Unix 目标上分别验证 helper 能取得保持真实 sync 能力的句柄；用最小两条 Decision、每段一条记录，覆盖 bootstrap、一次 rotation、drop 后恢复，比较独立保留的 anchor/frontier、完整记录与原前缀。保留现有 Busy、未知写入、锁和权限边界，不通过放宽验证让测试通过。

正常 example 测量是另一个明确授权的运行，不能把单元回归当作目标机性能测量。ROOT 负责决定并启动运行；本包仅提供设计和证据。现有测量资源、所有阈值与数据/签名 fixture 范围不变。
