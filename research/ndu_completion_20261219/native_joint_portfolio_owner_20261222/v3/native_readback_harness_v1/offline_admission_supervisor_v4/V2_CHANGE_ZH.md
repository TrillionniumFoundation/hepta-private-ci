# 历史 v2 source-only 冻结说明

下文为 v2 发布时记录；实际后续 prepare 成功及 core 启动前失败见 V3_CHANGE_ZH.md，不将历史待执行状态当成现在状态。

# v2 的具体改动与离线输入依据

v1 原失败 H1a2a555e2fa-d253-16be6、原 RESULT SHA 855f984b93f4e854c44a54c1bc3c44dbdb82f2d18358ab5338a90149e171193d 保持不变。
独立只读诊断证明其 cache 恰 30000 文件、604014742 B，COPY_CAP 来自文件数；registry/src 占 28843 文件。原先 source-copy 的 partial meter 没落盘，不能把该缺口隐去。
既有 owner/tail cache 的 archive 目录为空；因此只把其 registry/src 从复制列表删去，不能提供离线包来源。

## v2 的显式输入集合

选定此前已有的 /home/qian-qi/.cache/ndu-mp1-cost-test-282018167c22-v1/cargo_home，作为经审阅的新输入源，绝不在失败后自动更换 source。
唯一输入前缀为 registry/cache/index.crates.io-1949cf8c6b5b557f、registry/index/index.crates.io-1949cf8c6b5b557f、git/db。
固定清单共 2511 个普通文件、411184266 B，compressed manifest 为 inputs/PINNED_CACHE_INPUTS.json.xz。
压缩字节 117664 B，SHA f0df5d8fab26e7f874511c89e939e6dcc51e557d182893e2a2c780a8392f7589；原 JSON 523946 B，SHA 678d34c07e482f3b691b08f8bec85f663b77b5d5e3cd2259ef56acef37db431e。
清单记录每个实际相对路径、字节、SHA 和 mode；不复制 registry/src、git/checkouts、凭据、全局配置或已有 cache 数据库。

## 已实际只读核验的离线前提

固定 Native Cargo.lock 的 1305 个 registry name/version，各自已有 archive；总 266671460 B；每份实际 SHA 全部等于原锁 checksum。
对应 1305 个 sparse index 版本记录均实际存在，cksum 也与原锁一致；完整 index 文件本身已逐字节固定。
五份原锁 Git source 的固定 commit 均存在；ls-tree 与 cat-file batch-check 实际核验其当前树的全部 3658 / 42 / 85 / 34 / 888 个 blob 存在；Git db 没有非空 alternates 外部对象引用。
只读固定 H1a2a55e2b01-d253-16cca actual exit 0、2378 stdout B、stderr 0 B、双 EOF；1.466 s wall、0.744 s CPU、53480 KiB peak RSS。全过程 0 prepare、0 Cargo、0 archive extraction。
这证明所选固定包/对象来源存在，不预先证明 Cargo 实际解析、checkout 恢复、metadata 或锁准入一定成功；其 actual gate 必须仍执行并保存真实失败。

## 限额、隔离与日志

旧 copy cap 30000 文件、2 GiB、单文件 256 MiB；程序/H 时限、RAM/CPU、8 GiB 最终总产物准入和 6 GiB 采样停止阈值全部不提高。
v2 将 cache 复制改为固定清单迭代；保留 Landlock、Git 前后检查、原 verifier、metadata argv、EOF/停止规则和 Native 源身份核验。
每文件 copy 前 reserve、完成后 complete 都 fsync；目标文件独立读回 SHA；任何异常记录 completed meter、current pin 和 partial target bytes。
这些是对具体工程失败的来源精简与计量补全，没有重跑科学试验或修改原 Native 源码/tests；原监督器 v1 及旧 execution_v1 完整保留。
本次只交源码与已存在输入身份；prepare_owned/core_metadata/state_id_metadata、build 和 Native 执行都等待根对 v2 审阅发布后的独立授权。
