# Native26 v3 独立限定源码审阅

## 结论与当前准入状态

在本次限定的 v2→v3 源码、CLI7 证据消费、当前缓存门与元数据接线范围内，未发现新的确定源码阻断。此结论不是 Native26 的编译、26 例执行或可派发结论。

审阅期间 Root 报告 CLI7 H 1a2b0602144-d253-2bb46 已 closed、exit 1、0 passed，首错为缺失原 core 测试可执行件 codex_hepta_infer_core-2bf027ef2bfe15a2；其报告的 RESULT pin 为 1,291,488 B / 1291da2b391c675aa54820ca12b1c4f2f9e22ccb748c3517bfa2500f0f71a6bc。本审未重新读取该新实际 RESULT，保留为明确注明来源的 Root 状态通报。CLI7 成功前件不成立，Native26 不得批准或启动。原冻结 AUTH 的五个实际槽仍全为 null，approved=false；没有把失败改成成功，也没有修改原候选。

## 固定审阅对象与方法

仓库：TrillionniumFoundation/hepta-private-ci。
v3 DELIVERY_INDEX：26a3df04bf91d16bf074bd8fc685a6623c119a7c，10,595 B / 6d5b05542b2ecea34cbb336f09ec3505c44cdee3713a39647af210c34c4bacf8。
v3 SOURCE_MANIFEST：9e4e49ff41468d65ff3aae1dfb6df4c6a78271a8。
精确 v2 父索引：9ab501fc4a81ace9a3ca480f81c18ddf9abe2dc6。
精确 CLI7 父索引：3ffc6a0390324f6bd5f3b3ae8fadc3b8c4c1087c。

共 39 个不同 Git 对象、633,555 B，完整首次读取与最后重新读取字节及 SHA256 全同。完整身份列于 READ_IDENTITIES.json。入口、installer、test consumer 的正常/失败/收尾路径已读；CLI7 相邻证据 helper、meter、proc、Owner 接点和相关计划已读。八个 Rust 模块仅核原字节复用、精确附件和测试名，未重做其数学语义独审；未把旧 reader/compiler/cache 整库资格称为本次重新验证。

本次仅 Git 全文读取、纯 JS 文本/JSON/哈希/精确差分及清单检查；0 Python import/AST、0 Rust 编译、0 模型、0 H、0 宿主操作、0 ref 写入。另写的审阅文件是独立 immutable blobs。

## 1. 父差分与原测试/命令保持

run_native26.py 精确父 61fb6b1d2baaa2d42804d06ff6127c074803c138 → bd83a884e8a38a9c6b2dc7dee27daa97f1f8812b。CLI7_PARENT_DELTA.patch 的 11 hunks、+159/−24 已逐 hunk 正向和反向重构，均逐字相同。八个支持元数据目标合计 23 hunks、+330/−153，同样双向精确。

native26_install.py、native26_tests.py、SOURCE_TARGET_MAP.json、SOURCE_CANDIDATES.json、TEST_PLAN.json 五件与 v2 父 blob/bytes/SHA 全相同。原八个新 Rust 文件、两个 hook 目标及三处插入 hunk 不变；39 行插入、0 删除、10 个目标共 86,117 B，旧两 hook 备份 11,605 B，树净增 74,512 B。完整树预期仍是 10,494 / 110,737,433 → 10,502 / 110,811,945。真实全树 reread 在任何源写入之前，部分写入/备份保留，不回滚、不重放 Native35 安装。

从全部候选 Rust 文本的 #[test] 函数声明独立提取 26 个名称，与 Python NAMES、原 TEST_PLAN 和新 EXECUTION_PLAN 精确相等，无额外、重复或空过滤。finite-recursive-v1 仍是默认关闭的空依赖 feature；原 Cargo.lock、默认 feature、ci-test 与 audio lib 三行附件不变。

三条命令与父版逐字段相等：一次 --locked --offline、-j 1、ci-test、显式 finite-recursive-v1 的真实 NDU --lib no-run；一次完整 26-name list；一次完整 26-case run。新 feature executable 必须来自当前 Cargo JSON 的真实 lib/test 产物，features 恰为该 feature，路径与三个原 default artifacts 不同。list/run 检查实际全部 26 名和 26 passed、0 failed/ignored；不以空测试或旧 35/40 结果代替。

## 2. CLI7 父结果与缓存证据

新 retained_cli6_cache_failure 与 cache_recovery_binding 两函数与冻结 CLI7 run_native35.py 中同名函数逐字相同；未另造或放宽修复判据。

旧 CLI6 v6 四原件固定读全并核 pin：RESULT、两个 compiler snapshot、OUTPUT_MANIFEST。历史必须仍为 single_new_cache_file 首错、0 Owner/Cargo/case、指定未完成 cache 两遍和既有 short v1 完整空目录身份；旧首错、末错误和不完整范围均保留。

Native35_actual 的 unit29 必须绑定 29 passed / 9 原 Owner；cli6 必须绑定 6 passed / 8 原 Owner，即两 inventory 加六个独立 exact 子进程。两个原结果都要求 closed H、实际 before/after 源输入一致、完整 compiler 与 cache、精确测试名和真正 wait/ECHILD/process-group-absent/双 EOF。CLI7 还核短目录 v2、六独立 run 的真实 argv/receipt、旧失败摘要和 cache_recovery 摘要；不能只填一张通过声明。

成功 CLI7 内的 inventory/repair 原件各按实际 path/pin/H 再全文读取，并与 CLI7 保存摘要一致。inventory 解析为固定 2,268 主名 + 10 别名，合计 2,278 名 / 420,819,082 B；逐名 pin、集合及末 metadata 必须匹配。repair 保持原合同：Root 完整审阅原件后绑定 closed H 和正常 publication commit；没有为未知 repair schema 伪造通用 success 字段。本审不把这一 Root 审阅信任边界称为 Native26 自行证明了任意修复操作。

运行中的当前 cache_snapshot 前后仍完整执行原 2,268 文件 / 343,508,292 B 内容与链接门。历史 inventory/repair 不代替 live cache；三个原 default artifacts 和新 feature artifact 也都实际全 hash、首末 metadata 核对。因此缺失原 core binary 会明确阻止准入，源码没有恢复、替换或忽略它的旁路。

## 3. 当前路径、23 根与限额

源码、AUTH、EXECUTION_PLAN、REQUEST、map/freeze 的当前 v3 源/输出/authority 路径已逐字段核同；CLI7 parent/source/output 和 short v2 与 retained short v1 分列。AUTH 五实际槽：unit29.result/tree/H 与 cli6.result/H，全 null；request/plan 也明确不可派发。

沿用 CLI7 meter 原字节：1 assets + 19 retained + 3 active = 23 根。新增保留的是旧 short v1，其固定 inode/uid/mode 身份与完全空目录均要求；新 short v2 同样从成功 CLI7 取得身份，Native26 只读、前后严格空且 metadata 同，不在其下创建或删除内容。repair 目录仍包含在原 Native35 根内，没有少算新独立根。

原 numeric caps 与 v2 完全相同：H 1800 s / work 1680 s / final 1760 s，8 GiB / CPU 200，compile 1500 s、list 10 s、run 60 s；aggregate 20 GiB、active 12 GiB，准入 F ≥ (12 GiB − A) + 2 GiB；1 s cheap-free / 4096 上限，原完整扫描和 Owner kill/drain/wait/ECHILD/EOF 不变。23 根扫描是采样、非原子，也不构成全机无 writer 或独占 free-space 证明。

fixed external 为 35 件、16,332,328 B 每遍；动态实际原件 9 件、各 ≤8 MiB，均首末读取。相对 v2 固定每遍新增 181,062 B（双遍 362,124 B），动态新增两件最大双遍 33,554,432 B；未提高原 8 GiB read/200,000 calls、1 GiB write、8 MiB metadata、256 outputs 的总帽。

native map 为 8 件 / 202,825 B，7 payload 193,336 B + freeze 9,489 B。bootstrap 正常 18 次、378,480 B（另实际 AUTH），受原 32 reads / 2 MiB 约束。新计数与 source map、freeze、入口和预算相接；独立分项上限不能保证同时取极值时整个 H 一定结束，原全局门仍可拒绝。

## 4. 失败与最终结果的边界

命令失败保存原 receipt/streams 和已观察测试名；passed_cases 按实际已通过名称累加。准入失败不进入安装/Cargo；安装首错保留精确已写前缀；编译或测试失败不续作通过。

收尾逐项检查完整当前树、缓存、compiler、全部已消费输入、source/AUTH、default artifacts、新 feature artifact 和严格全根计量。首错与 cleanup_errors 分列。RESULT 原字节写后重读，随后完整输出库存/MF/最终计量；若这些最后步骤失败，保留 FINALIZATION_FAILED（如可写）并 H exit 1。因 RESULT 先于这些末端操作，单看其中 passed 不能替代终态 H 与完整输出/晚期错误核收，此既有边界未被 v3 改写。

## 必需后续与未覆盖范围

当前 CLI7 实际失败已令 prerequisite 不满足。Root 必须先完成合法原产物定位/恢复及另一个真实成功前件，必要时另封 successor 的精确身份；不能把失败的 CLI7 H 填进五个槽，不能把本报告当 Native26 授权。原 frozen v3 保留。本审未评估任何未交付的恢复动作，也没有运行 26 例或改候选。

审阅完成：限定源码没有新确定缺陷；实际准入仍阻塞。
