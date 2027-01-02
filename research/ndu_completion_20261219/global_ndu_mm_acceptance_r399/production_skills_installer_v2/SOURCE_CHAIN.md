# 真实安装/消费调用闭包与 API 来源

## 固定来源与发现范围

固定 production 1dcf16b1e5c05787ab189c563d4bf74d0392bbef 的三现有目标逐字 fresh readback 同本包 before，两新文件均原404。其他支持文件分别从81bf85852103e1d9eb839c91a16699b8b110e595或1dcf读取（81bf→1dcf只有已另列的CWD差分相关变更）；每件记录原ref/OID/SHA/阅读范围。初始几个支持源来自6f89，但包中身份表明确，不能冒称统一fresh读取。

原 code search 七份响应保留：install_system_skills 全repo仅2文件；HostSkillsService::new 8文件；HostSkillsService 15文件；ThreadManager::new 11文件；system_cache_root_dir 5文件；for_tests helper另3文件。搜索是默认分支定位（观测到6b310df5…），不是固定1dcf全仓符号证明。实际结论来自取回的固定原件；本报告闭合所有返回的生产调用点，明确保留未作全仓宏展开/别名静态分析的范围。没有从搜索摘要凭字段名假定 install 是async。

## 唯一直接调用者

codex-rs/skills/src/lib.rs 7b19d327…：原77–101是唯一真实公共安装实现。V1在miss后取得独立Filehandle的exclusive lock，锁内marker二次检查，然后原delete/write/marker。原quickhit仍先返回。常驻lock路径在.system之外，不能在每次完成后unlink，否则等待者与新打开者可能落不同inode。原三个新测试与这两后像在V2逐字不变。

codex-rs/ext/skills/src/host_service.rs before45ec0c…（CWD后像）全文491行：
- 113–136：现有public sync constructors，同步安装是其eager行为，V2仍保留。
- 169–193 snapshot_for_config → 213–234 skill_roots_for_config，后者enabled时安装，再resolve roots；watchable200–210复用同一helper。
- 236–282 request/CWD路径在任何roots解析和cachecell命中之前安装。V2只把这两个同步点改为 await spawn_blocking。
- 396–420 SkillRootLoader<PluginSkillRoot>只把已声明插件root映射为Plugin root再加载；不把它称为系统技能入口。
- Config+FS单map/CWD失效实现保持已审45ec0c前像，新增async await不发布另一层map。

## 普通业务 constructor 入口

codex-rs/core/src/thread_manager.rs 29873b…：
- 671–749 public new 是普通业务共同构造点；V2仅692–696改用明确deferred constructor。其参数/结果/State填充不变。
- 789–904两个文档明确for_tests helper与第三个实际test-state helper保留eager，调用命中只在control_tests/multi_agents_tests及自身委派。不是普通业务用法。
- 914–916返回共享服务；SessionSpawnArgs把相同Arc传入Session，不另造服务。

普通new的所有本轮发现生产调用：
- core/src/prompt_debug.rs 7e91ee…全文109：build_prompt_input是async，47–70同步new，后72–73await start_thread。没有早期系统文件消费。
- thread-manager-sample/src/main.rs 123cf9…90–177：run_main是async，144–159 new，随后164–166 start_thread.await。
- mcp-server/src/message_processor.rs ef0f600…1–154：new是async，129–144 ThreadManager::new，前后的授权/扩展/返回不改。
- app-server/src/message_processor.rs c05123…275–435：new是sync；363–415用Arc::new_cyclic建立真实manager/队列/扩展，不能在cyclic closure中插await。
- app-server/src/lib.rs af3baad…1135–1255：run_main_with_transport_options是async；1191–1225调用上述sync MessageProcessor。1177–1178原注释明确 runtime-owner 必须持有embedded capabilities。故拒绝把整个processor构造搬入可能在取消后继续的blocking task。
- app-server/src/mcp_refresh.rs 54ae0c…ThreadManager::new位于64起cfg(test)模块，非另一个普通生产构造。
- 其他ThreadManager::new结果全在core tests/fixtures；完整原文件保留，局部调用范围明确，未声称重新全读数万行测试。
- core/src/plugins/mod.rs ca0e71…全文45：plugins_manager_for_config传bundled=false，原本就不安装或等待。V2不改它。

## 从deferred构造到真实读取

core/src/session/session.rs 5f097a…：
690–709 warm_plugins_and_skills_for_session_init先取plugin outcome再snapshot_for_config.await；1296–1318把同一future与agents_md_refresh/thread_name_lookup放入join，得到plugin_skill_errors后继续启动。将安装延到这里仍在真实读取/启动完成前。
core/src/session/mod.rs 56ad62…421/524/771传递同Arc；2169清缓存，不构造另一个无安装服务。

app-server/src/skills_watcher.rs da3d1…全文171：
new38–66只保存system_cache_root_dir、创建watcher与事件loop，不读取SYSTEM_SKILLS文件；register_thread_config89–130从已加载config构造HostSkillsLoadInput并await watchable_skill_root_paths。system roots随后被过滤，原合同“安装在watch注册前”保留。持久lock在skills父目录，是否触发已有父watch事件由原watch注册决定，不承诺通知数量不变。

app-server/src/request_processors/turn_processor.rs a9e1e…1481–1525：
review先load_thread.await；detached分支只拼.system/review-agent/SKILL.md并形成UserInput。未在这个方法直接读文件。真实skill provider从snapshot选已载SkillMetadata，再await snapshot.read_skill_text，见ext/skills/src/provider/host.rs 5469ae…全文153。

ext/skills/src/host_roots.rs ac2bf3…全文278：
User config layer的config_folder产生.system root；ConfigLayerStack决定bundled enable，V2仍每次使用该effective config，不根据constructor单一bool永久缓存安装状态。不同Filesystem/roles的原isolations不改。

## 依赖与取消语义

固定Cargo.lock的tokio是1.55.1；正式源tokio-rs/tokio ref tokio-1.55.1：
- task/blocking.rs c5313b75…全文229，spawn_blocking的F/R必须Send+'static；closure在blocking线程执行。current-thread runtime也使用blocking线程；已开始任务不能被abort，shutdown可能无限等待，不得据此宣称deadline。
- runtime/task/error.rs 6446800…全文195，is_panic/into_panic恢复原panic；其余JoinError是Cancelled。V2不吞掉panic。
- exec-server/Cargo.toml dbb3dd70…全文103，正常依赖Tokio rt-multi-thread；skills-extension非optional引用exec-server，因此spawn_blocking可用不依赖dev feature碰巧合并。没有修改features。
- File exclusive/try_lock来自rust-lang/rust固定1.96.0 library/std/src/fs.rs，V1保留该完整原件与MIT许可。独立handle与跨进程合作锁语义、Drop释放、remove_dir_all对regular-file错误，均已按固定源码核。

取消外层request不取消已开始的系统安装；闭包仅捕获AbsolutePathBuf，不捕获Session/MessageProcessor/Hepta capability。同步File和写者生命周期在闭包内，不能在仍写文件时因外层future drop提前释放它。这是后台缓存写入范围；并不证明所有pool任务及时停止，也不承诺安装错误必定阻止所有其他skills加载。

## 新回归和反证范围

两个外部std线程+current-thread Tokio测试：真实File lock由外部线程持有，首次poll真实load后验证Pending及timer推进，收到信号才release；若旧同步installer阻塞runtime，外部recv_timeout先release并让join完成后报告失败。没有改实际production timeout。强度是“等待期间runtime可推进且返回有system skill”，不是已观察OS精确wait点。

公开eager constructor兼容例验证构造返回时marker存在。V1三例保留并覆盖第二检查和错误释放。旧933行host tests原字不变（046e5cf5…31023B）；loader io_test_support/CWD两fixtures/原fingerprint inline全部不改。此源包未运行这些资格。
