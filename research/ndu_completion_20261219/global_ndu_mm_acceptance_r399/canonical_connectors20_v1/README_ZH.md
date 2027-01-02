# Connector runtime / directory / policy 20 源全文审阅
## 固定范围
- Repository: TrillionniumFoundation/hepta-private-ci。
- Canonical baseline: 85f378d4738b655294ff3b31647a2817ba87232c；这不是当前 main 全仓覆盖。
- Root 已接受 2210/3898；parent remaining 67031dc38d2f4658d8eca46f57cd9c8f92b885fe，1688 条，291925 B / 68fade969159b92cffcebb291b9b7d38045d2eb9ff0216a83dbd24dec8dd0d79。
- 本批20源 154962 B / 4446行，26段连续至EOF，20逐件语义notes。
- 全部20源又按固定生产1dcf16b1e5c05787ab189c563d4bf74d0392bbef取全文，均与canonical原blob逐字一致。
- 精确原字段/原序扣除20条后1668条，288863 B / efd625d04e90f4de08800420c1b934f147e7d07aa8741746ada2966674679532。
- 只有Root逐件接合后才可记2230/3898；当前交付不自增正式数。
- 新测试/修复/AST/Rust/H/CI/model/ref执行均0；这里执行的仅原字哈希、GitOID、范围与集合连接检查。
## 完整语义结果
原文件与连续范围见 CANONICAL_SOURCE_MANIFEST.json / READ_LEDGER.json；每件解释见 notes/。支持文件全本保存，但语义范围按 SUPPORT_SCOPE.json，未读部分不宣称全文审阅、不取新canonical信用。
本批没有encoder、神经权重更新、NDU核或费用计算。它决定外部工具发现、目录可见性、配置审批投影和缓存身份，不能把display metadata或宣称工具存在当模型收益/实际费用/调用授权。
## 可达缺口与优先级
### F1: 重复目录游标未拒绝，P1源级可达
connectors/src/lib.rs 259–289 的循环仅在next_token为空/None终止；例如首响应token=t，后续每页继续token=t且返回一个app。每轮都会fetch并extend；没有检测已请求/已返回token。
真实chatgpt wrapper 98–125给每个GET60秒，不是整个分页链；AppsRequestProcessor 233–270的90秒只限制接收端，并不取消F2工作者。故不能以现有超时反证后台无限重复链。无需重复网络/旧任务即可通过固定闭包返回该序列定义回归。
最小修复建议：只拒绝重复的规范化非空token，保首次/全唯一合法分页、现有URL编码、空token结束、visibility与错误传播；不引入任意新页数/字节cap或重试。
### F2: app/list加载子任务丢失取消所有权，P1源级可达
app-server/src/request_processors/apps_processor.rs 208–231 两次tokio::spawn丢弃JoinHandle。外层task通过shutdown_token取消或rx等待90秒/任一加载错误返回时，子任务没有对应abort/cancellation owner。发送端仅在全部load完成后send，receiver关闭不自动终止进行中的网络加载。
反证范围：正常两任务完成、已有60秒单请求门、MCP普通返回shutdown.await均存在，不能将这些正常路径叫泄漏；确定缺口仅是上层取消/超时/提前错误后已spawn工作者继续存在的所有权窗口。未实际观察活进程/资源损害。
最小方向：使用已有Tokio-util的拥有JoinHandle RAII或等价结构化future归属，错误/取消退场时请求取消两任务；保原并发、首个错误、响应/通知与90秒门。须实际握手fixture再单独源码候选，不在本审计悄改。
### F3: 目录缓存scope与每页auth来源分离，P1源级可达
chatgpt/src/connectors.rs 106–107捕获auth A并建立A的目录cache key；112–119每页调用chatgpt_get_request_with_timeout。
chatgpt_client.rs 68–73每次重新AuthManager::shared_from_config(...).await及auth().await。名字shared并非此处全局单例：login/src/auth/manager.rs 2708–2729每次构造新manager，2146–2151从当前授权来源读取。
正常登录切换/文件更新发生在两页之间时，后页可用B身份headers完成，再由lib232–241写入早先A cache。可形成混合页，workspace请求是否发出亦固定于A。此结论限目录元数据错绑，不声称获得B的工具执行权限或已观察泄漏。
最小方向：GET增加与已有POST相同的captured-auth入口，wrapper把同一已准入auth用于整个请求链。保普通GET调用方原行为和正常401/错误，不换凭据、不绕授权。回归应在真实两个mock HTTP请求间通过正式测试auth存储切换A→B，核第二页仍A与cache A；不靠事后重新读取auth再判等制造时序假证。
### F4: 目录磁盘cache并发失效，P2待独立修复
directory_cache.rs使用std::fs::write截断原文件，reader读到部分JSON后remove_file同pathname；新writer替换/完成可被旧invalid-reader删除。它是可再建目录cache，非唯一输入或权限持久库。另无明确32MiB读帽；runtime persistence具有真实32MiB读门与temp rename，不能把那个门套到directory模块。
不为这项加入未授权新cap；后继若修应先保持best-effort合同并用独立原子写/失效身份设计。
## 已核反证与未扩大的结论
- managed app disable先于局部tool override；raw tool name审批要求不被display title绕过；显式tool启用覆盖hints是现有原测试明示行为，不作为漏洞。
- runtime manager按home/account/user/workspace分区，票在实际startup/refresh caller中回到同一context；没有找到当前cross-context票据误用。
- snapshot/目录/metadata enabled只显示投影；实际model-visible和caller全局门另行应用。metadata POST捕获auth保持同scope，不能由F3扩大到所有缓存。
- apps/render.rs父模块是cfg(test)，非production prompt注入入口；plugins_manager_for_config使用bundled=false，不触发已修installer阻塞。
- 原runtime persistence读32MiB+MAX+1双门、同entry持锁写顺序与best-effort live publish均保留；不额外声称crash fsync、跨manager进程原子或发布总内存上界。
- SKU从metadata scope排除有源码所述单SKU生命周期前提；未找到实际不同SKU并行owner反例，暂不定bug。
- apps配置解析失败落None的源码可见，但完整正式配置准入是否允许此形态未闭合，未报告已可达fail-open。
## 范围及显示勘误
先前lib331–660工具显示因上下文输出截断，原完整Git内容和response已在V8保存；本轮直接显示331–500/501–740/741–992完成，不重GET该内容。显示截断不是执行失败或编译结果。所有实际读取范围均单列，重复支持不加分。
Git search仅默认branch路径定位，结果不是固定1dcf全树穷尽；每个引用caller另取固定1dcf全本，语义scope明确。没有扫描或修改敏感token、真实账户数据。
