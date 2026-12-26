# MiniLM13 的 tmpfs 路径与资源可行性复核

结论：可以定义一个保持原科学操作的 tmpfs 路径后继，但现有原件不足以把原 13 项资格记为资源已就绪或已闭合。按 Root 最新决定，本包只冻结依赖与容量报告，不生成大型候选源码、AUTH、材料化请求或运行请求，不启动 H。原准备 H1、guard-only 资格及尚未执行的原 13 项分开保留。

## 1. 实际范围与原合同

完整取得并核 SHA 的对象包括原 qualification INDEX、入口、磁盘门、身份门、数值入口、Epoch 适配、Reader、两个 AUTH 模板、计划/预算/请求、编译 profile、准备 headroom 修订及原主机存储观察。正文语义审阅重点是这些文件中路径、编译、资源、导入和收尾接合；Owner 只复核既有 spawn/free/sample/闭合段，未重新证明其全部分支。TREE 的完整字节/目录表已读，只抽取 Cargo 配置和工作区身份；没有把 10,505 个路径库存称为逐文件语义审阅。

原资格 normal source 是 88efb86ad5a66961904284e8575854c36fdf418c，INDEX d8fcff0f13c9cc3d82cb2dc50a81d10da6cd8114。固定顺序为：

- build：一次真实 codex-hepta-infer-worker-host lib-test Cargo 编译、完整 list、ignored list、8 个 pure Rust exact，共 11 个原 Owner。
- integration：一次数值 child，内部 1 次模型构造和 4 次真实 ORT forward；随后一次 ignored real Cell exact，共 2 个原 Owner。
- 原 13 个科学项目是 8 pure Rust + 4 ORT + 1 Cell；不能把 13 Owner 命令或已完成 Python384 实验当成它们已完成。

build H 上限 1800 秒，work/final 为 1680/1760 秒；integration H 600 秒，work/final 为 540/580 秒；各 H 请求 8 GiB 内存、CPU 200%。Cargo 子命令 1500 秒、-j1、--locked --offline --no-run --profile ci-test --target x86_64-unknown-linux-gnu，原 default features 保留。worker-host 的 default 显式转发 codex-hepta-agentd/default；这不是无依赖小 Rust harness。ci-test 已是 opt-level=0、debug=limited、strip=debuginfo；不得为路径迁移暗改这些参数。

## 2. 已有真实失败与观察

原准备 H 1a2b3e97ac4-d253-336e8 在复制后因 unchanged_qualification_free_floor 失败。checkpoint176 记录工作区 10,505 文件 / 110,829,486 B、缓存 2,268 文件 / 343,508,292 B 和所有 23 个平面输入末态接合完成，实际普通写入 456,572,826 B。H1 不能改写为 prepared/accepted；这些保留副本只能作为未来重新全读核同的候选来源。

headroom 修订 normal 1da93a38da4960f893e0c591ec35472426574c73 仅修准备阶段初始准入：
required_free = 12 GiB + (512 MiB - already_written)。
零写时阈值为 13,421,772,800 B；最终仍须 12 GiB。guard-only actual f75e3bbd42ecfed47852152fc36518f429049b4d 是 6 次 mock statvfs / 18 检查及全源 compile-only，0 实盘读取、0 复制重放、0 原13执行。它不证明实际有足够空间。

只读 H 1a2b43ed6bc-d253-347fe 的完整 H_READ 在 normal a9211b9d29fc838ef17f76e7a34c8aa448ec879b。原观察为：

| 项 | 原观察 |
|---|---:|
| /dev/shm available | 18,316,267,520 B |
| /dev/shm total | 65,869,475,840 B |
| /dev/shm flags | 6 |
| MemAvailable | 7,570,648 KiB = 7,752,343,552 B |
| MemFree | 1,540,172 KiB |
| Shmem | 107,189,292 KiB |
| SwapFree | 2,272 KiB = 2,326,528 B |
| .cache available | 2,222,919,680 B |

原 mountinfo 行是 /dev/shm rw,nosuid,nodev，super options rw,inode64,usrquota；没有 noexec。所以本证据不支持“该挂载必然禁止普通 Rust ELF 执行”的结论，也不等于新 root 当前已有执行资格。之后已完成 tmpfs Python384 H 的 terminal 只更新 free 为 18,421,211,136 B，没有新的 RAM、inode 或 cgroup 观察。两者不是同一时刻的资源快照，更不是 reservation。

## 3. 为什么逻辑剩余 5 GB 不是编译可行证明

以下只是对原观察与固定帽的整数运算，未发新查询：

| 算式 | B |
|---|---:|
| 最新 tmpfs free - 12 GiB | 5,536,309,248 |
| 再减原准备普通 payload 456,572,826 | 5,079,736,422 |
| 最新 free - 12 GiB - 完整 512 MiB 准备写帽 | 4,999,438,336 |
| 原 8 GiB H 内存帽 - 历史 MemAvailable | 837,591,040 |
| 12 GiB owned-root 上界 + 12 GiB free floor | 25,769,803,776 |
| 上一逻辑满帽包络 - 最新 tmpfs free | 7,348,592,640 |

复制量计算尚未计目录、inode、块舍入和文件系统元数据；普通字节不是实际新增物理块。原准备中 7 B symlink 载荷与普通 write_bytes 分开，不能混算。若完整重建一个新 root，原普通 payload 是有来源的基准量，路径元数据后继仍须重新核定确切差量。

关键源代码是 minilm_disk.py 11–13、135–146、172–182 与 minilm_guards.py 202–287：

1. 1 GiB 是 Python byte_writer 上限，不是 Cargo target 上限。target 虽从证据 inventory 排除，但仍在完整 owned-root walk 内，受整个活动根 12 GiB 的采样上界约束。
2. 原 target 与独立保全 ELF 都在 build_run_v1 下。单个保全 ELF 最大 512 MiB；原 target 里 Cargo 的对象、链接中间件、build scripts、proc-macro、展开依赖和临时文件没有一个已测得且小于现有约 5 GB 余量的完整峰值。
3. 原 minilm_disk.check_free 在 initial、Owner spawn/poll/success 检查 12 GiB；它本身不做准备器的“剩余写额度”预留。不得把准备 guard-only 修订说成编译期已有全 target reservation。
4. 12+12 GiB 是保守的逻辑满帽空间包络，不是对实际构建必需 24 GiB 的断言，也不是计入块/元数据及其他进程后的充分物理容量证明。原上限可以允许比当前余量更大的构建；现有数据没有证明此次 cold build 的峰值落在较小部分。
5. sampled walk、按秒 free 观察和 H 上限都不是独占 reservation。最终 RESULT/MANIFEST 的实际写入与 late-error 接受仍要按原源码处理，不能从早期 sample 推定所有未来写入安全。

tmpfs 新文件占用内存/共享内存；几乎无剩余 swap 的观察不能支持把 tmpfs 标称空闲块全当可立即兑现的 RAM。8 GiB 请求帽也不是宿主保证供应 8 GiB。历史 MemAvailable 已比此帽少 837,591,040 B，尚未计新 tmpfs 页和并发变化；但这一比较同样不证明必然 OOM，因为实际 RSS、缓存回收、调度和 cgroup 计费尚未知。不得把 H memory cap 与 tmpfs 再简单相加或声称两者完全独立；具体归属/charging 未被本包观察。

若要证明一条可执行路线，需要新准入时分别界定：该 root 的新增物理页/块上界、编译及链接实际峰值或保守可证界、H cgroup 的 memory/swap 剩余与 tmpfs charging、fresh free/inodes、原 12 GiB 最低余量和失败收尾空间。没有这些，路径迁移只移走 .cache 瓶颈，未闭合内存和 target 风险。原时限内 cold compile 完成也仍未获证明。

## 4. 可审的路径后继边界

候选命名可固定为 /dev/shm/ndu-mm384-282018-v3，但本报告没有断言它当前不存在、没有创建它、没有将该名字装入已批准 AUTH。原 .cache v2、失败输出和旧 observer 全部原字保留。

| 接点 | 后继必须做的精确变更 |
|---|---|
| minilm_start.py ROOT 与 byte_inputs.py ROOT | 同一新固定 root；SOURCE 仍 source_v1；旧执行源不覆盖 |
| guards 派生 TREE/CACHE/BUILD/INTEGRATION/TARGET | checkout_v1/cargo_home/build_run_v1/integration_run_v1 与 target 全在新 root |
| TREE.json / CACHE_PLAN.json | 仅改明确 root 字段；10,505 叶的 mode/blob/bytes 与 2,268 primary SHA/总额不变 |
| SOURCE_FREEZE / AUTH / request / materialization map | 更新新源 bytes/SHA 和明确路径；未来实际字段保持 null |
| command_environment | CARGO_HOME/TARGET/TMPDIR、empty_git_config 派生新路径，原 compiler/linker/defaultfeatures/argv 不变 |
| 原 compiler profile | 原 raw JSON 64,682 B 完整保留；不得经 JS Number 重序列化 ns；未来仍逐对象完整首末比较 |
| model / venv / runtime / observer inputs | 原持久路径与全 pin 保留；不新下载、不重装、不复用 Python384 结果替代4次资格 |
| observer consumer / numeric binding | 必须增加明确的两条 qualification policy-root 映射，不能只改 ROOT |
| disk / Owner / outputs | 原 12 GiB floor、12 GiB 活动根、20 GiB aggregate、原 Owner7 和全部闭合门不削；必须在 tmpfs 上完整保全并另行无损取回 |

最后一项身份问题是确定的源码依赖，不是资源推测。run_minilm.py 271 要求原 observer candidate 的 allowed_roots 精确为 [venv,/usr/lib,/usr/bin,当前 SOURCE,当前 TREE]；323–330 只允许 actual、runtime.actual、observation_H、observation_record_pin 四处填充。若只改两个 ROOT 常量，新 SOURCE/TREE 与原已接受 candidate 不同，integration 必拒。

诚实的最小后继应先把原 candidate 原字全核同（仍按旧两个 qualification roots），再从其精确副本派生新 binding：原四字段接受填充加两项明列的本地 policy-root 替换。runtime.files、aliases、python、site、versions、providers、module_origins、critical、model_files 和所有已观察字节不改。该映射应有独立源码/冻结证据，旧 observer/candidate 不重写；MiniLmEpoch 仍用新 SOURCE/TREE 的完整 local_pins 加原外部 catalog，照原规则核实际 loaded files/maps。不能用扩大 allowed_roots、去掉比较或放松 catalog 来通过。

保留 v2 的完整已写副本可作为新 copy 的只读来源，须在本次读取中重新全 SHA/mode/metadata 前后核同。不能因为原 H1 的失败原因是空间，就跳过新准入或将当时的 partial/failed record 改作成功。若将 target 留在 .cache，只把源/数据搬 tmpfs，.cache 的原 free 门仍然不足；也不能只在 /dev/shm 查 free 却向另一文件系统写 target。

## 5. 当前决定与未闭合项

当前状态：original13_open_resource_unproven。不新增大执行包，不派 H，不降 12 GiB/8 GiB 门，不更改原 8+4+1 数量，不删除他人或旧任务文件。

已解决的是路径分析和准确容量区分；未解决的是当前可用量/编译峰值/内存充足性、完整 tmpfs successor 的新 freeze 与上述显式 policy-root 映射、实际 fresh input/编译/4 ORT/Cell 及全输出取回。新路径与资源条件满足后，仍需 Root 审阅精确后继再单次启动；该报告本身不是运行授权或成功证明。

本轮 0 H、0 host、0 compiler/model/fit/qualification 执行、0下载、0普通 ref 修改。只读固定 Git 原件与静态整数分析，报告另存不可变 blobs。
