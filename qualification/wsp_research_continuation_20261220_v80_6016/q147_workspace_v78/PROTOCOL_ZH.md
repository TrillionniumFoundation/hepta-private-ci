# Q147 V78：独立绑定联合行与原比较行，固定五特征诊断

日期标签：2026-12-20，America/New_York。科学 key 为 `wsp601614-q147-semantic-support-taps-workspace-20261220-v78`，工作根为 `/tmp/q147-semantic-workspace-v78-601614`。本版本只准备一个新的有限 science 请求；V75、V76、V77 原失败及其完整证据保持原样。

## 一、已完成的 V77 全量元数据审阅

V77 在第二个支持行失败于 `original old-row action incidence`，没有执行任何 feature/mean/L/U。对全部 99 行、129 成员、61 个选中 world 和完整 177-case 轴的独立元数据核对，确认错误来自两个不同索引轴的等式：联合约束的 `row.original_row` 与 origin 内筛常数前的 `ref.original_comparison_row`。62 个继承支持行中有 61 个不相等；其 witness/competitor 与原独立证明引用均一致。

原 `compile_same_q147_rows.py` 从 old33 的 19,959 条比较中选出 8,865 条 active，从 fresh16 的 10,322 条比较中选出 4,300 条 active，并将二者拼接。原 `OriginMap` 用联合位置读取保留五元组，其中的比较序号仍属于筛选前来源轴。完整审阅与原失败处理见 `review_basis/INDEPENDENT_NAMESPACE_REVIEW_ZH.md` 和 `V77_ALL_IDENTITY_REVIEW_BINDING.json`。审计自身曾添加“所有 new_root 都保留 E6”的过强条件，产生的 4 项失败已按原六目标构造字面量单独解释；原审计 exit 2 和原文件保留。37 个 new_root 实为 33 个 preserve-E6 与 4 个 prescribed restoration，名字表示 root closure，不要求 state 0。

本版没有重新构造 packed saved.ids，没有重做全部 30,281 条比较的筛选，没有重算原 alias H/mask、Farkas adjoints、rank、normalization 或 gap。原支持的身份来源继续是经过原 parent/index/原字节绑定的完整独立证明引用。

## 二、最小源码修订

唯一科学语义修订在 `bind_support_taps.py`：保留 witness/competitor 一致性，并明确旧引用 role；分别检查 origin 0 的联合位置 `[0,8865)` 与原比较位置 `[0,19959)`，以及 origin 1 的联合位置 `[8865,13165)` 与原比较位置 `[0,10322)`。两个位置均须为整数，origin 须为整数 0 或 1。删除的是无原生产语义依据的跨轴等式。

此前逐行检查的 `pref.original_row == row.original_row`、strict 相等和整个 `pref.identity_reference == ref` 均保留；weight 的 support position 与联合行绑定、完整 group/member 列表、world pins、原证明状态和完整 parent/index/source SHA 链均不变。不会改写输入里的比较号，不会重选支持或用单个代表代替 alias 全成员。

其余五份代码差异仅是新科学 key、结果 schema、工作根及 science 空 cache 路径的 V77→V78 身份更新：semantic_runtime、semantic_entry、LOCAL_ENTRY_TEMPLATE、local_supervisor、freezer。全部六份 diff 存在 `diffs/`，原 16 个源码/协议原件保存在 `baseline_v77/`。四个数值模块 tap_exact、observable_taps、support_tap_response、run_support_taps 原字节完全不变；private_inputs 和 evidence_packets 也完全不变。没有改变审计权限或导入范围。

## 三、真实 metadata 复用与新科学身份

只复用已成功完成的 `wsp601614-q147-semantic-runtime-metadata-workspace-20261220-v76`，不新增 metadata 调用。旧 source 为 15,572 B、SHA `d8d2a97514b4aa6e1500967986291a23ffef823f636aa5e60e8c95d15164b0e4`；旧 supervisor 为 12,250 B、SHA `1eb0c08c688b299ed94d0f8179241949e90cb94df13340588ab484e92c58e296`；实际 profile 为 38,675 B、SHA `933356820a517a9c532b27a1a504f4a7a2ed3b55dd369a388fdfeaf788e7e4a0`。

`METADATA_REUSE_BINDING.json` 固定 8 个原 metadata 文件；freezer 复核它们及实际 REQUEST、INTENT、START、COMPLETION、RESULT、PROFILE 的完整链与实际 PID/session/start-ticks。旧 metadata source/supervisor/key/cache 路径保持 V76；新 science 的 source/supervisor/key/cache 为 V78，不能互换。

新准备期的 `RUNTIME_IMAGE_REUSE_READBACK_V78.json` 单独重新哈希原 profile 中 85 个 runtime 文件；目录中原名 `RUNTIME_IMAGE_REUSE_READBACK.json` 是从 V77 复制保留的历史记录，不能当作本版的新测量。科学入口仍在运行前后检查实际映像、module origins、85 个文件及 fenv。cp437 的原加载与注册身份不变，九个科学模块的 import 集合不变。监督器 PHASES 只有 science，不能用本版派发 metadata。

## 四、输入、算术与资源范围

完整输入 ZIP 为 3,286,876 B，SHA `7a9a894fd5710480ab6a072dd238a149dc8a25db33d1be599ab31e164f59633d`；原 index 为 82,037 B，SHA `d886c38b0dca69ca4d0dab811ffc1e1a2ba43ca23999dabb0e44f7137861c810`。原 236 输入、8 原源码、manifest、selection、99 个保存权重、129 个成员和 61 个 world 保持同一原字节。

固定五特征：remaining_ticks、information_age、completion_next_boundary、broken_remaining_ticks、remaining_latency_charge；每个分别对 Q1/Q2 两列。只有原支持下语义列的 exact mean 与 L/U 诊断；不新增目标，不重算 H、Actor、DP、solver，不写模型参数。

61 次 gzip 解码，原总解压 15,414,744 B，每 world 上限 1 MiB、累计上限 16 MiB；427 个指定公开 JSON 数值转 binary64 原字、645 个 tap、99 个保存有理权重。命名有理操作保守上限 10,834、硬上限 16,384；preoperation 65,536 bits、feature 4,096、mean 8,192、term 16,384、sum 32,768 bits。

科学合作 CPU 6 秒、合作 wall 13 秒；RLIMIT_CPU 7/8 秒、alarm 15 秒、AS 256 MiB、FSIZE 4 MiB、NOFILE 64、CORE 0、单核和 nice 至少 15。监督器只派发一次 Popen，等待 17 秒；其成本另列，不声称 cgroup 总资源隔离。无自动重试、无账号轮换、无预算扩大。

保留全部 8 个 part、INDEX、RESULT、日志、监督回执及任何失败前缀；最多 320 个逻辑对象、单对象 1 MiB、逻辑总量 28 MiB，原 4 MiB 控制预留不变。RESULT 没有独立 PID 字段，监督器继续如实记录不能由 RESULT 交叉绑定终态 child PID。

## 五、结论边界与派发顺序

若十个 exact mean 全为零，只能说明该固定支持与共同 uniform-member-split 下的联合阻碍仍保留。若单列 L>0 或 U<0，只能得到这 129 个成员、旧 q 无界情况下的方向结论；不能推出原全量 18,545 条约束可行、实际 RN32/norm 预算可行、自由策略收益、CVaR/NDU 或模型质量改善。

源级 freezer 只生成 immutable literal entry、CONFIG、source freeze 和新 REQUEST；不得执行特征或目标。根节点核对最终源、六份 diff、实际 metadata 绑定与 REQUEST 后，才可唯一执行本版科学请求。无论结果如何，完整保留实际成本与失败前缀，不重投旧 key。
