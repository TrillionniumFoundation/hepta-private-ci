# 插件执行与环境归属 20 文件完整源码审计

状态 SOURCE_ONLY；基线85f378d4738b655294ff3b31647a2817ba87232c。root已接纳connectors20，正式父2230/3898、剩1668；本批拟新增20，须root接合后才可记2250/3898、剩1648。

## 全文范围与精确身份

20源共92315 B、2608行；READ_LEDGER逐件1–EOF范围，notes逐件语义结论。固定生产21fc32c5031e17e8f54ac6ea32c5393d0c583869的20份全文与canonical逐字相同。后续cursor修复5425929仅已由root通知，本批不把21fc读回改称最新HEAD审计。

父1668原完整blob b9fda70f1e3a1641e4962fbb4e08c011e92ffec7，288863 B / efd625d04e90f4de08800420c1b934f147e7d07aa8741746ada2966674679532。
后1648按全字段原序只删这20条，285757 B / 8dcfb44d52b2e39307b3fc7462b921c9273d43140716fca8bc7b665f03a68d83。
每个canonical、current工具原响应完整保留；11个support文件均保全文，但只按READ_LEDGER中真实已读段作语义声明，0额外信用。Git默认分支搜索只定位，最终caller来源固定21fc，不作全仓穷尽声明。

## F1：读取失败的 executor MCP/app 元数据被当成功冻结（P1，源码可达）

app-server/src/extensions.rs:121–245的thread_extensions真实安装SelectedExecutorPluginMcpContributor。core/src/session/mcp.rs:371–405在完整磁盘读权限且ExecutorCapabilityDiscovery关闭时返回None；core/src/mcp.rs:127–169把同一thread_store与selected roots交给contributor，ext/mcp/executor_plugin.rs:190–203走metadata_for_root。

metadata_for_root:70–78先按完整SelectedCapabilityRoot命中线程cache。manifest resolve错误在80–89返回而不缓存，行为正确；但manifest成功后96–119两个load的Err被转成空Vec，120–140仍以Some(metadata)缓存。下一次同thread、同root，即使故障恢复，直接回旧空/部分结果。refresh_mcp_servers_now:661–715也复用同一thread_extension_data。

有限反例：合法legacy manifest声明./servers.json和可读apps；首次servers.json不存在/读取拒绝/顶层JSON错误，apps成功，本次只投影package+apps并缓存servers=[]；随后同路径内容恢复合法，下一次贡献仍servers=[]。apps出错/MCP成功对称。没有实际执行或声称现实损害。

反证：没有显式MCP path时default .mcp.json的NotFound由provider:108–109视为成功空；这与Err不同，成功空应继续缓存。合法无plugin、skills-only与成功无capability也保原冻结合同。个别server错误/合法siblings的parse outcome是原成功合同，不能一并改成错误。snapshot分支没有这层fallbackcache，Session:451–458另有recovered_discovery→dirty恢复机制，不能误报同一失效。

最小后继：仅在两个Result均Ok时发布cache；本次已成功的部分贡献保持，下次可以重读失败项。保原锁内doublecheck，使并发已有成功cache胜出；成功None/成功空/成功完整生命周期不变。回归经真实扩展注册、同一thread_store和真实temp文件完成两次contribute，并保成功缓存反例；独立SOURCE_ONLY包，不改本审计原件。

## F2：Agent root manifest 的环境发现支持差异（P2，限定）

utils/plugins/plugin_namespace.rs:42–79与core-plugins/manifest.rs:165–199、263–275支持host根plugin.json的Agent schema，并有严格root/legacy symlink与非普通对象拒绝。
但core-plugins/provider.rs:179–214及URI namespace helper:94–110只扫描DISCOVERABLE旧三路径；exec-server-protocol/protocol.rs:50–54常量没有root plugin.json。因此仅有合法Agent根manifest的selected-root fallback返回Ok(None)，与host正常加载不同。这是格式支持缺口，不是F1的Err误缓存。

SkillNamespaceResolver::discover真实使用URI helper；with_provided_namespace则直接保拥有者给定的名字，故不能误报全部host Agent skills。高层executor discovery的完整实现不在本次全读范围，不外推所有remote分支；不新增schema或降低symlink边界。

## 关键边界与反证

ResolvedPlugin私有字段在from_environment对manifest与全部Resource做root前缀检查、绑定同一environment；ResolvedExecutorPlugin保实际FS Arc，两provider不退回host路径。parse_executor_plugin_mcp_config全文支持源证实环境ID覆盖、cwd限root、remote env不能借local源，远端HTTP env headers无实现时拒绝。这些是声明/路径约束，不是inode/签名认证。

load_outcome只投影enabled且error=None；MCP/skill roots首次归属去重与原shared-root回归一致。description最终1024 Unicode scalar，先全文split/join的中间分配没有同样帽；不把prompt_safe命名当提示注入防线。

Executor hook仅保computer-use@openai-bundled的无matcher Stop/node_repl.turn_ended，重建其余事件为空；unsigned identity是原明确边界，不当签名。Agent overlay只合并同名Stdio env_vars，不更换command/transport、不启用新server。apps route不可用时清apps保MCP；可用时active插件按原声明name精确去重。

## 元数据勘误和未执行范围

原fetch metadata显示截断时40个raw/全文已V8保存，本批直接完整阅读缓存，没有重复GET。一次Git搜索大repository字段显示截断，只重显已保存paths，不计源正文覆盖。第一次纯V8审计打包在dispatch前被消息中断，0效果；其后metadata checker错误要求每条note长度>100字符，误拒六行reexport的完整短note，已保首错并改为非空全文note验证，未改源或note凑数。

本包145项检查只对原字节、SHA/GitOID、全文范围、notes存在与原序全字段差集。AST/Rust/测试/模型/H/CI/普通ref均0；原回归定义不是PASS。该批是通用工具接入源码，不表示Hepta全模态encoder、训练、净终值费用或global NDU部署接合完成。
