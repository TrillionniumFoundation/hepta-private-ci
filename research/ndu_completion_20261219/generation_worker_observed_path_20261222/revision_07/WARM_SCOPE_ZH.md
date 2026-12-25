# Worker v7：固定 v6 生成域的 warm 后继（源码限定）
状态：source-only。未运行本候选，未创建宿主目录或 H，未变更 Git ref。
原 v6 H 1a2acd38444-d253-25d05 是完整 exit 1；六项 profile 通过，worker compile 因 retained_failed_root_unchanged 被原 Owner 终止。其历史 process_group_absent=false 不变。

## 本次最小变动
1. RUN_ROOT 是全新 v7；SOURCE、transport、validation 输出均在 v7。
2. TREE、Cargo home、target 精确复用 v6 的原 canonical 路径，零新 checkout/cache copy、零 GET；保留 default features、Cargo.lock、原十命令及 17+23 名称/语义。
3. warm_state.py 只做已保存原件与现态的只读准入/收尾。完整消费 v6 RESULT（4019941 B，6072960c53356779ad19a3db1379f817b5a4015b69d5d567022899f0c7a47e24）、OUTPUT_MANIFEST（1629 B，b695dc2ecf0510827ab653a67c5aa4b538bd21175dfd7e9b743066da32f1ea63），核原 100 source pins、12 清单成员、10460/110331776 B checkout、2268/343508292 B cache。v6 FINALIZATION_FAILED 与 transport 原文单独核语义并在本轮首次读时固定身份；不伪造历史 SHA。
4. v6 source、transport、旧 validation 输出和 dependency manifest 全部只读且首末 full SHA/metadata/完整受保护库存相等。checkout 另按原完整 10460 表首末核。只有 v6/target_v1 与 v6/dependency_run_v1/cargo_home 属于明确的既有生成域；原缓存输入内容仍由两遍 2268 pin 检查，已声明的 pack 双名称规则不变。
5. 新 v7 logs/tmp/output 是独立写域。主程序不调用 copy_parent/dependent_cache，不重写旧 manifest/RESULT；原模块中未调用的历史复制函数保持原文。
6. 保留旧 assets 与 v1–v5 每次完整扫描；加入活动 v6 和新 v7，总八根。20 GiB 总帽不变；v6+v7 整根合计受原 12 GiB 活动帽，含只读字节使该帽更保守。v1–v5 在本轮首次完整样本后的 metadata 不变门保留；未来变化仍拒绝。root 计量是采样，不是内核原子配额。
7. 原 complete-sample completion clock +10 s cadence、600 sample、原 Owner wait/kill/ECHILD/EOF/首错/返回 receipt 精确字节门保持。没有本命令新采样时 peak=null，不把旧峰值移作本命令值。
8. 现有两次有限 /proc 观测加入 v6 精确 unit/root，第一阶段改名 before_warm。可见 exact cgroup 命中或可读同 UID 旧 root cwd 命中仍拒绝；cwd PermissionError 只记 unknown/incomplete，其他原门不变。unit not-found 无 ControlGroup 不能生成假路径，更不能证明没有任意持 FD 写者。
9. 六个历史 profile PASS 不计入新运行 40；本轮全部名称重新由真实当前命令观察，任何不完整必须非零并保存当前费用与原失败。

## 资源与剩余边界
1800 s H、1680 s work、1760 s final、1500 s 共享两 Cargo 窗口、4 GiB/CPU200、原 8 GiB Python 读/200000 calls、1 GiB 写/输出、8 MiB metadata、256 输出件保持。
新 warm helper 的额外受保护读取每遍 <=512 文件、1024 目录、64 MiB、单文件 <=32 MiB，原 100 源与 2268 输入各两遍仍在全局读帽。旧 10453/原编译器/原缓存/历史失败与 cadence 门原样继续。
这里没有断言这些上限足够编译完；warm 只利用已实际生成的中间产物，Cargo 可依法重新编译。未证明无外部 writer；只观测、固定输入、受保护证据及有限失败闭合。
原 v6 meter 只有每根 digest/count，没有逐路径清单；净少 144 entries、238420420 B 不能还原为恰好 144 删除，也不能归因。新失败仅增加计数差和前后 digest 诊断，不伪造路径。
七核冻结后剩余工作仅 SOURCE_BINDINGS/PROTOCOL/实际 transport 模板、完整 freeze/map/request 接线；本批不是可独立派发包。原 v6 源与失败保持。
