# 沿已有有限 owner 的最小接线

本包只提供三份数学/变异源码，不包含新的几十 KB 执行外层。root 可从已审 `nonconcave_global_finite_cpu600_v1` 的 source MF `a3fa09fac1b5c2f6ec9dfb3b42f63e5dde58a858a4a6a5d9ba4137e594c69636` 建立独立的新 task/key/source，保留旧 actual，不直接修改旧 owner。

所需差分是：固定新完整 source/input pins；producer 角色导入 jump_allocator、顺序四次 solve 加六条诊断；reader 新进程只导入 verify_jump_saved 与 jump_negative_fixtures，读取同一完整原输入和全部保存 trace，完成四次 positive verify、一组 diagnostic verify、一次 cap-zero verify、20 个注册 negatives。八个原始输入负例还要在 producer.qualify 独立拒绝并保存准确错误码。不得用包装 exit0 替代这些实际 API 结果。

完整保留每条 point/cell、input/model、diagnostic、20 个完整 negative request、每项实际拒绝结果及 cap-zero 完整八行。保存 full base trace + 原行 + 完整替换行足以无损重建整个 negative，不需要重复存20份完整 trace；materialize 必须按已保存原行精确相等后作单行替换。每个 request 独立文件，避免将所有变异聚合成一个超4MiB文件。

沿旧全保存链：root review/source before-after；新 producer/reader 两个 fresh 进程；完整 stdout/stderr；original requests/process/receipts/index；3MiB连续片的普通逻辑 ZIP；完整 source/input/negative provenance。root 根据最终冻结 owner 才生成实际 canonical argv normal。这里不代填 root flags，不创建或借用云 runtime。

建议继续原 owner 480+60/540s、两个角色各180+30/210s、AS1GiB、单CPU/nice15、FSIZE4MiB 和完整输出帽。35s 每 case 只在完整 refinement 边界给 HOLD；外部实时时钟和失败保全仍由 owner 证明。旧两个210s的算术不含启动/轮询；不得声称必然留满60s工作余量。整个 owner 的绝对截止才是实际总界。

推荐新 task `ndu-jump-intensity-global-29c21622-v1`。本包没有承诺该 namespace 已安装、运行或已获得云资源。CPU600 与 local direct run 应使用同一数学 source；云不可用时可在独立真实 local profile 中执行，不伪造 cloud actual。
