# NetworkProxySpec：控制器、环境所有者与保存规则

完整语义范围：codex-rs/core/src/config/network_proxy_spec.rs，固定 85f，1–459；连续 1–230、231–459。完整原字见 sources/。固定 current identity 8849d1af 的全文相同；此身份检查不新增覆盖。

from_config_and_constraints（101–133）保存原 base_config/requirements，按 PermissionProfile 应用管理要求并调用 validate_policy_against_constraints。start_proxy（135–164）仅在 approval flow 启用且非 hard-deny 时装入给定 decider，或在 Managed profile 装 Ask fallback；返回的 StartedNetworkProxy 同时保有 proxy 与运行 handle。StaticNetworkProxyReloader 的 maybe_reload 固定 None，reload_now 返回该静态 ConfigState 副本，不能据此声称磁盘自动重载。

for_environment（182–249）拒绝 Disabled profile 和已配置但禁用的 controller；没有 controller 时初始 carrier 允许 owner 提供完整权限上界。应用 owner traffic policy 后，固定控制器 allowlist 仍是上界；非 managed profile 不复用其他 profile 的 saved grants。允许扩展时先叠加保存的 Allow，再叠加保存的 Deny，并最后恢复 owner/controller 已有 denials，随后重新验证管理约束。managed_allowed_domains_only 在这里和 execution_scope 真正消费，并非仅存在于序列化枚举。

with_exec_policy_network_rules（251–264）及 apply_to_started_proxy（266–278）构成保存规则到已运行 proxy ConfigState 的接入；本文件不实现落盘写者，也不保证磁盘写入与 live proxy 原子完成。原 ExecPolicyManager cancellation 问题由独立 3e505f6576953afde34d59667d91b746ddfdd58f 候选处理，不能用本审计标记该候选已测。

apply_requirements（299–399）为管理端口/开关赋值，按 profile 决定 domain baseline 扩展，管理 Unix socket 清单直接替换到 config 并成为约束。merge_domain_lists 对主机名忽略 ASCII 大小写去重；upsert_network_domains 调用 normalize_host。没有媒体 encoder、NDU risk 或费用测量调用。外置 network_proxy_spec_tests.rs 本批未全文审阅、未执行。

# Core 网络决定到审批和规则修订

完整语义范围：codex-rs/core/src/network_policy_decision.rs，固定 85f，1–106。固定 current identity 8849d1af 全文相同。

network_approval_context_from_payload（26–44）只接受 payload.is_ask_from_decider()，还要求协议存在、trim 后 host 非空；返回 host/protocol 的审批上下文。它不自行施加协议层 253-byte host 上限，也不生成批准。denied_network_policy_message（46–72）只把明确 Deny 转成人类说明；Ask 不作为永久拒绝文本，空 host 使用通用文字。

execpolicy_network_rule_amendment（74–102）把四种协议映射到 execpolicy 协议，并把 Allow/Deny 分别映射为 Allow/Forbidden，附带实际协议标签和调用者传入 host 的 justification。它没有执行网络访问或独立保存；host 的实际准入由上游 session/approval 负责。不能因为这里是纯转换函数就推断任意 caller 已合法化输入。

SOURCE_CHAIN 的既有 ef53 network_approval/support 仅用于实际 owner 归属接合，范围单列；本文件的外置 network_policy_decision_tests.rs 未在本批全文读取或运行。无新 cap、权限或预算变动。

# Exec-server 网络策略 wire 合同

完整语义范围：codex-rs/exec-server-protocol/src/network_policy.rs，固定 85f，1–73。固定 current identity 8849d1af 全文相同。

文件定义 network/policyRequest 与 network/policyDecision 方法名，以及 host 253、process ID 256、reason 1024 的 byte 常量；请求是 process_id 与 protocol/host/port，响应为 Allow、Deny{reason}、Ask{reason}。四种网络协议为闭合 enum。通知包含 timestamp/scope/decision/source/reason 和可选 method/client，policy_override 默认 false。

Serde 类型本身不强制这些长度常量；本批进一步完整读了 server decider 和 client audit consumer，并补读真实 local_process/client call sites。请求 host/reason 验证、audit 字段验证在消费者中发生，不能将协议声明计成已经执行的 cap 检查。notification 注释的 authenticated controller 是部署/传输合同，不是本文件实现身份认证。

它不承载任意 encoder state、NDU utility/cost 或 runtime actual。外置 network_policy_tests.rs 不在本批语义信用内；0 Rust 执行。

# 客户端网络策略通知的实际日志消费

完整语义范围：codex-rs/exec-server/src/client/network_policy_audit.rs，固定 85f，1–81。固定 current identity 8849d1af 全文相同。

emit_network_policy_decision 在写 tracing event 前检查 process_id 非空且 <=256B、host 非空且 <=253B 且无控制/空白字符、reason <=1024B 且无控制字符，以及 scope/decision/source 的有限集合。另检查 timestamp 非空 <=64B、method <=32B、client <=256B 和相应字符限制。返回 bool 表示是否发出该日志，不是网络调用成功或计费完成。

事件的用户/会话/模型元数据和 execution.id 来自 NetworkPolicyAuditContext；通知中的 process_id 不直接写作执行身份。补读固定 85f client.rs 的 1717–1733 确认，处理器先按 process_id 找当前真实 session，再取该 session 的 audit context，未知 session 或无 context 不发事件。故不能仅从通知的 String 字段推断任意跨会话归属已成立。这个接合仍不是全部连接代次/重放合同的完整审计。

该通道 target 为 codex_otel.log_only；没有更新费用账本、NDU variance/risk 或完成状态。server 端 local_process 307–337 用 try_notify best-effort 发送，失败被忽略，因此这份日志不是完整必达资源账。补读的大文件只授予 READ_SCOPE 中列出的区间，不授予整文件信用。

# Server 网络审批 RPC、超时与取消

完整语义范围：codex-rs/exec-server/src/network_policy_decisions.rs，固定 85f，1–97。固定 current identity 8849d1af 全文相同。

network_policy_decider 将 controller_timeout saturating_add 既有 5s 传输余量。每次请求先校验 host（非空、<=253B、无控制/空白），短暂 RwLock 读取并 clone sender 后释放锁；无 sender 直接 Deny。wire request 只携 process_id 和实际 protocol/host/port。biased select 将 process_shutdown.cancelled 放前；RPC 错误、非法 reason 也保守 Deny，合法 Ask/Allow/Deny 保留原枚举意义。没有在持 std RwLock 时 await。

已完整补读 rpc_server_requests.rs 1–170：try_acquire 的 256 call slots 先于 pending 插入；PendingServerRequestGuard 在所有退出/drop 时移除唯一请求；同一个 timeout 包含 outgoing send 和 response 等待；close 取消 token、drain pending 并逐个发送 Closed。故“Map 没全局 lease 导致正常取消必泄漏”的推断在这个实际路径不成立。取消已发送请求不保证对端远程动作被撤销，文件也未作此承诺。

补读 local_process 273–306 与 client 968–994：timeout 必须非零，callback 与 timeout 配置必须配对，server 回调进程 ID 也受长度门。未把 Option<u64> 自身或 saturating_add 当成 deadline 溢出事故；本批未重新核 Tokio 内部 timer arithmetic。没有运行这些回归或修改既有超时。

# Environment owner 的 traffic 上界

完整语义范围：codex-rs/network-proxy/src/environment_policy.rs，固定 85f，1–84。固定 current identity 8849d1af 全文相同。

EnvironmentNetworkPolicy 仅携 domain/Unix socket traffic 权限和 upstream/local-binding/managed-only 开关，不携监听地址、模式、MITM 或 credentials。from_config 捕获这些可传输限制。apply_to 用 owner domain 清单替换候选后恢复 controller denials；域名拒绝经 normalize_host upsert。

Unix socket grant 按实际 map key 交集保留：owner Deny 始终保留，controller Deny 始终覆盖；只有双方各自允许 all 且各自没有任何 Deny 时才允许 all。owner_permits_all 可带入 controller grants，但不能删除已有 Deny。upstream proxy 和 local binding 用布尔 AND 缩窄。

managed_allowed_domains_only 没在 apply_to 内直接分支，但完整 NetworkProxySpec::for_environment 和 ExecutionScope::for_execution 分别把它接到 saved-grant ceiling 和移除 approval decider，因此不能将它诊断为“完全未消费”。无新的权限阈值或执行行为；无 standalone tests 在此文件。

# 执行归属 owner 与远程审批退休

完整语义范围：codex-rs/network-proxy/src/proxy/execution_scope.rs，固定 85f，1–53。固定 current identity 8849d1af 全文相同。

for_execution 禁止对已 scoped proxy 再嵌套；注册 attribution_token→environment/execution，克隆 proxy，保留已有 decider 或用 fallback，严格 owner managed-only 时移除 decider。ExecutionScope 由 Arc 持有且保存 lifetime watch Sender。最后一份 owner Drop 同步 unregister token；字段析构随后关闭 watch。

补读 proxy.rs 922–970 确认 remote_policy_decider 检查 token 当前注册、捕获实际 environment/execution 并覆盖 request 中的对应字段；它只持 watch Receiver，不持 scope 的强引用，关闭 lifetime 时 biased select 返回 Deny。baseline hard block 和状态错误不能被 approval override；带 owner policy 时即使 controller baseline Allowed 也继续走 decider。

runtime register/unregister 以 String key insert/remove，不是 generation-CAS。但真实 core network_approval（ef53，1060–1160）每次调用分别生成新 registration UUID 和 attribution UUID 后才 for_execution，并保有 ActiveNetworkApproval。故任意 library caller 人为重用 token 的范围与已读正常 caller 分开；本批没有证明正常调用会发生旧 Drop 删除新注册，也不分析 UUID 密码学。

补读不授予 proxy.rs/runtime.rs/network_approval.rs 整文件新信用。watch 关闭是合作式取消请求，不是物理 TCP 即时中断或远程操作回滚保证。

# 远端 proxy 启动输入及明确拒绝边界

完整语义范围：codex-rs/network-proxy/src/remote_config.rs，固定 85f，1–116。固定 current identity 8849d1af 全文相同。

RemoteNetworkProxyLaunchConfig 绑定一份 proxy config、audit metadata、可选 environment/execution 和可选 u64 毫秒 controller decision budget。构造器默认空归属/无 timeout；for_execution 仅填身份字段。监听端口由 executor 实际创建后才能形成 sandbox context，不能把 launch input 等同已运行资源。

RemoteNetworkProxyConfig 故意不包含 listener 地址、MITM、credential injection 或 hooks；from_effective_config 在启用 proxy 时拒绝这些不支持特性。proxy 未启用时可返回受限 portable fields；into_network_proxy_config 以默认值填充被省略部分，不把 controller 私有设置跨边界复制。TLS/credentials 这里只审标准功能边界，不涉及算法或弱点研究。

本批真实 local_process/client 支持区间已核非零/配对门，server RPC 使用原预算+5s；没有新增任意 timeout cap，也没有对所有配置域宣称校验完成。外置 remote_config_tests.rs 未全文读/未运行。无媒体、NDU 或费用实际。

# Core payload 的 Ask/Decider 判别

完整语义范围：codex-rs/protocol/src/network_policy.rs，固定 85f，1–22。固定 current identity 8849d1af 全文相同。

NetworkPolicyDecisionPayload 的 decision/source 是类型化 enum；protocol 可省略，host/reason/port 是 Option。is_ask_from_decider 仅返回 decision==Ask 且 source==Decider 的合取。完整 core network_policy_decision consumer 另要求协议和 trim 后非空 host，才能生成审批上下文。

该判别不等同授权批准、host 全面验证、持久规则提交或实际网络执行，更不是 NDU law/cost 输入。结构本身不发起任何 provider 或 I/O。此22行文件完整覆盖，新当前身份/re-export/caller 的重复阅读不增加覆盖数。

# Network ConfigState 构造与管理约束

完整语义范围：codex-rs/network-proxy/src/state.rs，固定 85f，1–451；连续1–240、241–451。固定 current identity 8849d1af 全文相同。注意 NetworkProxyState/ConfigState 的运行实现实际在 runtime.rs；这里的 re-export 不代表已全文读 runtime.rs。

build_config_state（60–107）在管理 disabled 时关闭 broker，记录 broker 自动启用 proxy/默认allowlist 的 provenance，校验 Unix path 和 broker需MITM，编译 domain allow/deny集合与 hooks，创建可选 MitmState，并初始化 blocked deque/total。它不自行调用 validate_policy_against_constraints；完整 core constructor 已在 build前显式调用后者。不能把任意 library caller 直接构造状态和该正常 core 链混为一谈。

validate_policy_against_constraints（109–399）检查 enabled、模式等级、upstream/nonloopback/Unix-all/local-bind开关；domain allowlist 根据 expansion=true/false/None 分别要求保留 baseline、exact集合（扣除显式 deny）、或 managed pattern 子集。denylist允许增加时仍要求原拒绝全部保留；固定时要求 exact集合。全局 wildcard 不允许出现在受管理的 domain pattern要求和denylist。错误保留 field/candidate/allowed 的 typed InvalidValue。

一个待追踪的契约差异：374–395 把 Unix socket 清单 ASCII lowercase 后比较，而补读 runtime 672–721 对真实 native path 使用精确 path/canonical path 相等。这里只记录差异，不宣称已经存在正常权限绕过：已全文 core apply_requirements385–393先用管理清单直接替换候选，environment policy也用精确 map key交集，已提供重要反证。若独立 config/reload入口可接受两份不同大小写的路径，必须再读其真实 caller/平台合同后才判 P1。

文件尾 tests 是空模块，不冒称存在回归。无密码学弱点工作、无Rust执行或费用改变。
