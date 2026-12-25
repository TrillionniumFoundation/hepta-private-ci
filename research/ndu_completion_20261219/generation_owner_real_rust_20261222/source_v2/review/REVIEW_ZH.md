# Rust v2 F1 窄差分独审

## 结论

原v1及F1保留。本次v2已将缺口关闭为明确的接收后、选定blob获取前准入，未见新增确定源码阻断。这不是事前网络上界或服务器发送前capability证明。本次0H/Git/Cargo/Rust/import/AST/测试。

新SOURCE_MANIFEST.json为3130 B / eee53ffe8d022ad918426572a24a5511f28a8c0628d09fed5d3eff03faed2f6a；SOURCE_FREEZE.json为5114 B / f9366d2159951f0549a54e19217675080e7f843185ae45efd2329d474d7dd6a4。21新件169402 B，连同8父源/owner共29件231949 B，首末全文、SHA、版本全同；完整路径在READ_IDENTITIES.json。

## 修复与反例边界

materialize新增52行。首次固定fetch经原owner成功返回后，完整复读其stderr，要求实际返回量、保留量、实读量、SHA及EOF相接；明确忽略filter警告直接拒绝。

其后同owner本地cat-file --batch-all-objects枚举，format为一个argv，无shell/输出过滤。stdout与receipt的长度/SHA/保留量/EOF相等；必须非空且完整LF结尾。每条规范OID/type/size，OID严格递增唯一；只允许commit/tree，且固定commit必须存在且类型正确。blob/tag、缺commit、坏记录/顺序、流不完整或deadline均在selected_blob_fetch前拒绝。

前缀计数与未通过状态保留。inventory_complete表示扫完清单，fixed_commit_present与最终deadline仍须通过才能置passed。命令失败沿原owner独立保存receipt/log；未取得inventory不填成功。后续固定commit全文、选树topology/尺寸和逐blob校验不变。

服务器可能先发送未过滤内容；接收后拒绝不能撤回已传字节。正文已明确这一点。新空对象库、GIT_NO_LAZY_FETCH、无取消filter备用请求保持；原1GiB采样/最终磁盘门不是实时网络字节硬帽。

## 精确差分与来源

REVISION_02.patch逐字重建五目标全文：四Python共5 hunks +55/−3；协议2 hunks +15/−2。byte_inputs/run_stage仅改新root，build仅同步精确materialization request key，materialize增加上述两块。

blob_sink、prepare_cache、build_profile、SOURCE_SELECTION、CACHE_PLAN、TOOL_PLAN、REUSE_MAP、READ_IDENTITIES八件逐字同v1；external_files完全相同。旧READ_IDENTITIES是旧观察，未冒本次实际扫描。原owned_command7723 B / 205aab0a1bb7bc97a74d7fbe0b697b44dfa362ccdd93753c34758139ab609391逐字不变。

13成员freeze每项与新文件相接。REQUESTS materialize与AUTH模板嵌入request完整相等；两stage入口/freeze相同，新root/key与build wanted对应。模板H/result仍null，禁止派发build模板；必须Root实际物化H0及完整RESULT后填AUTH。

## 费用、失败及后继

work540/final580/H600秒、物化2GiB/构建4GiB、CPU200和原读写帽不变。仅新增一次本地枚举，stdout16MiB/stderr8MiB沿原owner记账。fetch stderr复读最多8MiB、9次block/EOF，计入原Python读账。合法commit/tree记录至少48B，完整表最多349525条；逐行检查deadline，坏类型立即拒绝。协议不把采样界或保留日志界冒充网络硬帽。

原owner保首错/cleanup、实际返回/保留量、双EOF、wait/ECHILD与进程组终态；晚期失败不能由先写passed覆盖。新门通过仍须完成后续源码/cache/profile/库存和实际H。

真实crate、workspace/Cargo.lock/BUILD、Rust1.96与八测试未变，旧Python40不能替代Rust资格。当前SOURCE_ONLY，不证明实际两H、八测试、真实MAC/decoder或完整策略producer；Root独占发布/调度。
