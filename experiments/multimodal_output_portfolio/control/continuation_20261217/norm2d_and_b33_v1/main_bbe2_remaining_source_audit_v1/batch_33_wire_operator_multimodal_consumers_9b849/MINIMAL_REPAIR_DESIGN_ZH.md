# B33 普通功能最小修复设计（未应用、未执行）

固定主线源码：9b849ab60cb26677831b3fcac409317093e9585e。只提出普通功能/防御性维护修复；没有风险复现、攻击流程、密码分析或实际产品变更。ROOT 决定后续隔离补丁、执行原门及发布。下述三项不改 owner/authority、资格、UNKNOWN、原始历史、截止时间或资源限额。

## F33-01：Windows sidecar guard 的互斥契约

**原件**：hepta-operator-acceptance/src/durable.rs Git 8bb702983c429d341c36c141ef802dd6c362e702，272–343；durable_windows.rs Git b5bad5edda165f670863ab5c72a22d571e8e5563，26–28 及 verify_unchanged/open_without_following。

open_sidecar_lock 始终 open read+write；Unix 随后取得非阻塞排他 flock，Drop 解锁。Windows 分支仅调用通用 configure_open 以设置 reparse-aware flags，没有对应互斥。Rust 官方 OpenOptionsExt 文档说明默认分享读、写、删除；custom_flags 不是互斥机制：[官方 share_mode 文档](https://doc.rust-lang.org/std/os/windows/fs/trait.OpenOptionsExt.html#tymethod.share_mode)。

lib.rs 的 prepare（195–251）、verify_and_seal（254–329）、verify_receipt（331–358）真实使用 guard。补读 ceremony.rs 14–18、69–86 又表明正式 V1 仍固定 /Volumes/T5 精确根；test_support 的非 Unix 签署后端也未支持。因此结论是已编入 Windows 模块的普通互斥契约尚不等价，不是已发生的 Windows 正式部署事件。

**最小方向**：只在 sidecar lock 的 Windows 打开路径设置锁专用 sharing/locking；可以独立评估 FILE_SHARE_READ 对 read+write owner 与内部只读复核句柄的兼容，或采用符合相同 RAII/非阻塞错误语义的原生锁。不要把 share_mode(0) 放到通用 configure_open：verify_unchanged 会再打开同一路径读取，自身检查将被独占分享拒绝。通用 secure_read/write/replace、Windows identity/reparse/目录检查均保持。

**普通回归设计**：在普通临时 sidecar 内先取得 guard，第二个 owner 请求应返回原风格的锁不可用结果；第一个 Drop 后新 owner 可以取得；持锁期间原 verify_unchanged 成功；只读 verify 不创建缺失 lock；既有路径身份/不改写文件检查继续通过。这只是未来功能回归要求，本轮没有争用实验或执行。Windows 原门必须真跑，Unix 原门也必须保留；只在 Linux 编译通过不足以关闭这项 Windows 分支。

## F33-02：嵌套 manifest 的平台路径与 wire key 不一致

**原件**：hepta-operator-acceptance/src/manifest_inventory.rs Git c679ca55a246777fac65c592cf3c49ff5c364516；205–212 将实际相对 Path 直接 to_str，254–266 的规范 key 校验禁止反斜线。manifest_inventory_tests.rs Git e5ac461d21e226cd29762d96ffc345ddad0af6fa 的 nested 文本例子未建立实际嵌套文件的 inventory round trip。

**最小方向**：将已经检查的相对路径逐个 Component::Normal 转为 UTF-8，以 "/" 拼接成 canonical key。继续拒绝绝对路径、prefix/root/parent/current-dir 非规范组件、非 UTF-8、空/不合法 key、Unix 文件名中的字面反斜线及现有尺寸/层数/文件集/快照不一致。不能用全字符串 replace("\\", "/")，否则会把真实文件名和分隔符混淆。不要改 manifest 格式或消费者的 containment 合同。

**普通回归设计**：平台普通临时目录含两层嵌套文件，使用规范 "/" manifest key 完成 VerifiedManifest 的实际读取对账；保留根目录平铺和嵌套 parser 例子；在 Unix 保留字面反斜线名称的规范拒绝；现有文件集/SHA/快照/深度断言不变。未运行这些测试；该 helper 的兼容修复不等于解除 V1 的固定环境限制。

## F33-03：attempted-tool 字段的“精确 wire bytes”保守高估

**原件**：protocol/src/models/executed_tool_calls.rs Git 668b06e11df41a3b7bfb55d62e61a91952ab3f33，16–45 和 414–425；补充 models.rs Git e8bcab9c981c7e613dec75b3c42aa1ed091c9877，912–931。

计量函数只用 turn_id.is_some 判断外层 passthrough 是否本来就存在。实际 metadata 还可能仅有 create_time 或 content_item_kinds；清理 executed_tool_calls 后以整个 metadata 是否 Default 决定删除外层。因此“无 turn_id、另有合法字段”时外层仍保留，新增 attempted 字段只需要逗号分隔，但 helper 额外计入完整外层。结论限于普通合法 metadata 的保守高估和潜在提前截断，不是越过 32 KiB 上限或执行证明。

**最小方向**：wrapper-presence predicate 与 clear_executed_tool_calls 的已有规则同义，即去掉 executed_tool_calls 后是否还存在任一序列化字段。当前显式字段是 turn_id/create_time/content_item_kinds；最好把该判据集中以避免以后新增字段失配。保持 API metadata 结构、skip_deserializing、8 KiB/32 KiB、fair/recent 保留策略、截断计数及 UTF-8 逻辑，不新增协议字段、不改 Responses API。

**普通回归设计**：合法构造的 passthrough 分别仅有 create_time、仅有 content_item_kinds、二者均有、turn_id 有/无、完全没有其他字段；添加固定工具记录后，以 serde 实际完整 ResponseItem 序列化字节差（清理前/后）作为独立期望，核精确 contribution、预算边缘保留、重复 bound 幂等及其他字段未变。只测试本地正常构造路径；不是把外部数据变成本地可信记录。现有 tests 只覆盖 turn_id 有/无，尚缺独立其他字段的组合。

## 原门与兼容性前提

固定根 AGENTS.md Git faa57cc0db48123e1011f1eb47692cd3bbbcfc3a 的已知项目约束仍适用：格式走 just fmt；Rust 测试走 just test wrapper，不用直接 cargo test 替代。若未来确需变更依赖，须在 repo root 用 just bazel-lock-update 并包含 MODULE.bazel.lock；本设计目标是复用现有依赖，尚未提出依赖 delta。具体过滤器和 platform builder 应由 ROOT 依据隔离 checkout 的 Justfile/nextest/BUILD 及已知原 gate 固定，不在此猜命令或预填通过。

operator Cargo.toml Git 91431654f02b5353de11fb7ca7cf9f5f39b4ee93、BUILD.bazel Git d12516e51b8f05ea90a402080314909bc63ba6b1 已列 Windows 依赖及 rust_test target。最少覆盖 operator 原完整 crate 测试和 Windows 专用测试；protocol 原 crate 测试及真实序列化消费路径也需保留。无需重跑科学实验验证这些普通修复，更不能据此宣布全模态训练已接入。

## 未升级为修复的两项契约问题

stream.rs 66–107 的前缀排空是源注释中的设计选择；尚未取得具体消费者与该约定冲突的证据。target_host_runtime.run 消耗 self，后续错误仅返回 error，已完成操作的 journal 责任需要继续沿真实 owner 查明。保留 UNKNOWN，不自动重复外部操作；两项均不列为已证生产错误，也不提供故障利用或重现流程。

## 有限独立意见

同伴 /root/torch_finalize_v3 已报告完整静态阅读 durable.rs、durable_windows.rs、manifest_inventory.rs 共 922 行，支持 F33-01/02 及上述 sharing/Normal-component 修复边界。由于其独立报告尚未冻结，没有独立 Git 交付针；此处只保留收到的有限审阅意见，不称已完成可验收 peer 包、未宣称测试通过，也不增加全仓覆盖。
