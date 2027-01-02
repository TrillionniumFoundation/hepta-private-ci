# Canonical skills owner/provider/runtime 35 文件审阅

状态：SOURCE_REVIEW_COMPLETE / ROOT_JOIN_PENDING。固定 old canonical 85f378d4738b655294ff3b31647a2817ba87232c；正式已接受仍 2152/3898。本包提议新增 35，1746 → 1711；根接合后才可记 2187/3898。当前生产对照固定 6f89be45ee9dc6d13a3681524dd6619ab2d32893，不是“当前 main 全仓”。

## 完整范围和身份

35 个原始 Rust 文件共 299587 B / 8436 行；全部全文语义审阅，逐文件 notes 与连续 EOF ledger 完整保留。35 次当前固定 ref 全文件读取：32 全字相同，3 有差异。environment.rs 两处、metadata.rs 一处改为 from_str_untrusted；render.rs 改共享近似 token helper/饱和前件。完整三个当前后像与逐字 diff 均入包，不把未读新 helper 自动扩为已验实现。五件支持文件（host_service_tests、catalog_processor、skills_watcher、io_test_support、Cargo）全文审阅，另 search 仅作路径定位，所有支持均 0 新信用。

父 remaining 7e0897b6141d90fc94fd920950bd8f9d8732dfcd / 301099 B / d90ba64637f703ea909d7cc131994f56cf5da3a721f558e6b519f381b9946d55。after 295692 B / 2b586ffb787c53fe26e8d91ec752727e23b570bca5087bd0c6be05bbd2026db3；精确按原序删除选中记录，未改其它字段。FULL_SOURCE_MANIFEST 与 CURRENT_SOURCE_JOIN 标明每件原 OID/SHA/大小/范围，AFTER_REMAINING 是完整 1711 记录。

## 已确认可修的真实源级缺口

host_service.rs 的 CWD cache 可被已失效的旧异步扫描重新发布。实际 skills/list 调用 catalog_processor.rs:470–551 → HostSkillsRequest::snapshot_for_cwd → snapshot_for_cwd_with_root_snapshots；只有 fs=Some 且 effective_skill_roots 为空时走该快取。旧调用 A 读取旧文件/旧规则后等待，其间 SkillsWatcher 的独立 runtime task 在 145–167 调 clear_cache，或另一个 force_reload 调用替换 config OnceCell；新调用 B 完成并写入新 CWD 快照后，A 在 289–294 仍无条件 insert 旧 snapshot。后续 C 的非 force CWD 查询在 249–253 直接返回 A，绕过已有新 config cell。这是由真实 await/回插顺序构造的源级反例，未实际运行，未声称观察到用户损害。

反证必须保留：config-aware map 用 Arc<OnceCell>，被 clear/replace 后旧 cell 本身不会回插，因此没有声称全部 skills cache 都有同一个故障；现有 933 行 tests 验证顺序 cache/force reload、config规则/FS隔离和请求内复用，但未锁定“旧读取已完成后暂停→清除/刷新→新快照→旧返回”交错。实际 watcher 可与 list 扫描并发，不靠假定两个 serialized RPC 必然并发。后继最小修复应只给 CWD 发布绑定可退休槽位，保留旧调用返回其已取得 snapshot、既有 force/read/menu/权限和配置缓存语义；真实 FS 握手回归另包准备。

## 有限结论与未闭合项目

本批技能链是真实工具/上下文输入链，不是 Hepta encoder/训练、NDU solver 或支付费用 owner。invocation/render metrics 只是识别与诊断。三条读取路径分别为 host 原 FS、executor legacy FS、capability-discovery 原 instructions；不能把 provider 显式读取的 1 MiB cap 套到所有 discovery/host 中间分配，也不能把字面路径/typed snapshot 当授权证明。read_main_prompt 的 sandbox/roots 参数为空与 tools/read 的实际授权上下文不同；本批没有证明其构成权限绕过，保留为需外部 owner 来源合同接合的义务。

State 的 legacy executor root cache 对 warning catalog 的复用与 step tools 的新 per-step OnceCell 不同；后者可恢复读取是重要反证，未报“所有 skills 永久丢失”。Host loader 将 scan warnings 写日志、parse errors 入 outcome，是现存信息分层；不能从空 errors 宣称完整扫描。Metadata 可选字段明示 fail-open，不将产品 policy 缺席解释为已认证限权。

所有 Rust tests / fmt / fix / H / CI / 模型调用均 0；本轮只做文本读取、元数据哈希/OID/差分与集合核对。普通 refs 未修改，大小和检查数字不是编译或运行 PASS。已有 tests 及本批新回归设计不计实际通过。
