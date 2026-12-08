# Kaggle A3 原结果恢复与完整核验

2026-12-08。这里记录的是已经接受的原 Kaggle 执行结果的恢复，不是一次新的
科学运行。所有原失败读取、部分字节和 UNKNOWN 任务身份均保留。

## 结论

原 ordinary-29-32 资格部分现已完整恢复并核验。原压缩包 56,675,744 字节，
SHA-256 为 `0578b81793d5466fd1bdf89dd7cd5e780e11bcb924c93354a9a1ae36fea2404c`。
全部 1,141 个普通文件与原完整索引逐个核对大小、哈希及文件集合；被索引
文件共 89,158,702 字节，不包含索引自身。原科学回执为成功，环境和已封存
source/protocol 均一致。

这只闭合 A3 的结果回收阻碍。原 v2 的 components、A1、A2 仍为 UNKNOWN；
五部分 qualification 不能因 A0、A3 已通过而提前通过，v2 正式 TRAIN/TEST
没有启动。新的 ai395 v3 cohort 是另一完整环境身份，不能混入这些 Kaggle 结果。

## 原身份与证据绑定

| 项目 | 原值 |
|---|---|
| Account | qiqian，官方账号身份 alexqipku |
| Router request | ndu-temporal-logmass-v2-88bf-ancestor-3-lease2 |
| Provider request | hc-7b2e92acb709ece6c2df35fd39c3f7a740b473aa |
| Kernel / fixed version | 150534833 / 1 |
| Notebook ref | alexqipku/hepta-hc-7b2e92acb709ece-25d972cba66336e1ab3bb936 |
| Source manifest | 88a34c7a19a33822247e8279d18f667c84107774d0892f962fde89951ef5c433 |
| Canonical protocol | 2fc732f3f0f2fe08a10a7a1aa7ca325eb0c5172d877a3f84adcc3f3d812a5468 |
| Runtime payload | 7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d |
| Original execution manifest | 344 bytes，323db197066bb82bbcc5ff1252aa8c73c7cee91e7bdf01a40387715c62f3a4bc |
| Original NDU_RESULT.json | 1,447 bytes，5924a46e71d04397370ed8b7f577b851982b84f96f979a88321a5281c9aedf57 |

A3 更早的第一个 router reservation 在任何 provider effect 前已经由官方记录
为 EXPIRED / unexecuted_plan_expired / effects={}；这里只恢复随后已接受的
lease2。恢复过程没有创建另一个 notebook、kernel/version 或科学 request。

## 恢复过程及保留的失败

此前普通完整下载遭遇 transport 和长度失败。已保存原 9,437,184 字节前缀，
SHA `56256a29e08a30dc83b1cc854282ef1f924a5697870a04a6118b9e0eff1d143c`。
task-owned helper 复核部署中的官方 account loader/source 后，只读取原固定
版本目录与原 manifest，用官方 URL 校验规则读取 HTTP Range。

每个 range 必须满足 HTTP 206、准确 Content-Range/Content-Length、identity
encoding、已有 ETag 一致性；完整 range 单独保存字节及 SHA。重连时先核验
已有所有块。最后用保留前缀与完整块构造新缓存，整包 SHA 必须与原执行清单
一致。未记录签名 URL 或凭据，未修改已安装的 SDK，也未手写官方 ledger。

| 实际阶段 | 原 h job | 观察结果 |
|---|---|---|
| probe-1 | 1a25684b806-e37d-1d221 | exit 0；验证到 10,485,760 bytes |
| continue-2 | 1a25687efaf-e37d-1d25c | exit 1；ConnectionResetError；已完整验证到 44,040,192 bytes，失败部分保留 |
| continue-3 | 1a256b1abf7-e37d-1d4d0 | exit 0；总 46 个完整 range，整包 SHA 通过；79.5137 s |
| 官方 cache import | 1a256b53269-e37d-1d504 | exit 0；原 fixed-version/source 身份及 fresh manifest 校验通过 |
| 全部文件保全/核验 | 1a256b80169-e37d-1d529 | exit 0；全部 1,141 文件逐字节/哈希/集合通过 |

continue-2 是一次真实的结果传输失败，不是科学失败，也没有被成功记录覆盖。
continue-3 是在已验证字节之后继续读取同一结果；没有重放科学任务。

官方 import 的 `verification_policy` 是
`fresh-manifest-and-recovered-cache-v1`。其原件明确把 manifest 标为
`fresh_http_manifest`，把两个 payload 标为 `verified_local_cache`，没有伪称
payload 是新的完整 HTTP 下载。provider 文件列表报出的 941/899/897 字节
与实际字节冲突，原 warning 完整保留；接纳依据是新的原 manifest 及全部
实际 payload 哈希，而不是错误的列表大小。

## 原科学结果与边界

原运行耗时 38.6077 wall seconds、33.6192 CPU seconds，峰值 RSS 414,032 KiB。
原始 H1 与 H3 各做一个完整 15-mask qualification 更新，分别保留 checkpoint
0 和 1，并验证模型、优化器、buffer、history 的恢复；冻结 heads 保持不变。
它们共 2 次 qualification optimizer updates，正式训练更新为 0。

两种 horizon 各评估 15 个资格任务、60 条实际轨迹、240 个媒体文件。另一个
已知旧失败 TRAIN case 的完整回归产生 4 条 objective paths、12 次 core
transitions、16 个媒体文件，并完成原 trace replay。其 hit/survivor 数为
86/298，rare-log-complement 次数为 0；实际全模型 raw gradients 有限，None
语义、模型与 heads 保持。不能把该 A3 的 rare=0 写成它本身覆盖了 rare 分支。
两种资格评估和回归共 496 个实际媒体文件；没有打开正式 TEST。

| 本地保留的原件 | SHA-256 |
|---|---|
| VERIFIED.json | 9ceb3eee450fbbe5f942c4185be00005abc017c0fd7e5bad52a94a3d18a17f51 |
| ANCESTOR.json | f335a2afaa916ba43350508ecbe86223d66f79a353926fff8fdfe0ff91eb9251 |
| BOUNDARY.json | de2a18c9cd43d97d9b08a854582434812491e7b97b2d220f71c59c0f3d310641 |
| 原 ALL_FILES.json | 30d0eceba3fe75319648e976e5b7aa20b1a8d337a0fc17df878d95db4cfe5648 |

`failure_tree_fully_preserved=false` 是旧 retention helper 在科学成功时产生的
原字段，不代表本次缺失文件；完整性由实际 1,141 文件哈希及集合检查确认。
没有修改这个原字段来使回执显得更漂亮。

## 完整字节的位置与复核范围

完整原 archive、全部展开文件和索引在配置主机 rog 的任务目录：

`/home/qian-qi/HeptaRuntimeTasks/ndu-temporal-logmass-v2-88bf4ebef313/retained/ancestor-3`

所有 range、失败阶段及各阶段原结果在同一任务根的
`transport_diagnostics/a3-range-recovery-v1`。代码仓保存本报告、恢复与核验
源码、离线负例结果以及原 REQUEST/START/STATUS/LOG 观察和三个小科学原件。
本报告没有宣称 56 MB 原 archive 已复制进 Git；完整二进制在上述 owned host
保留并已实读核验。

恢复 helper SHA：`5aaff20c38ab75d4705d258d872e7d624c91b8c7916c6f60890b3e9d16b5f1b1`。
复用的完整文件 retainer SHA：`b2a7b8161bd6fdc83463719c5e4a5945eb92e5afe8cff6a8f1fef82b862920ec`。
离线检查覆盖 range header 拒绝、orphan 的新范围复核和失败 assembly 保留；
这些是纯文件验证，不是额外神经调用或新的科学结果。
