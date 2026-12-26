# PEN pair 薄执行入口独立源码复核：原包记录

## 1. 结论与状态

审阅对象是 DELIVERY_INDEX `8d0d7beaf3ebd0cb0e0aa86e9672069548474483`（23,794 B；SHA256 `c8814499895f3dc35e83d183ee3c601ee2953ee5a1bf6f9ed0915a1f942334e9`），及其中完整薄执行源与直接依赖。原 SOURCE_MANIFEST 为 `200d2eeb3e245a15370d5f2b89bf229d70afdc23`。

发现并报告一项明确的阶段接合缺口 F1：build 只保存 Cargo target 中两个可执行文件的路径、pin 和 metadata，没有在 build 接受期间独立保全其原始字节。此问题已由 Root 接受并交作者制作最小后继。本记录保留原包判断，不把尚未取得的后继差分视为通过。其余已审的正常数据、Owner、数值、费用、失败及元数据接线，未发现另一个确定的源级阻断。

本次没有 Python/Rust 候选导入、语法解析、编译或执行，没有资格、模型、H、HIA 或宿主动作，也没有 Git ref 写入。仅 Git 全文读取、源差分与字节/清单算术，以及本报告的不可变 blob。源码复核不保证未来机器能在预定时间、内存、磁盘帽内完成，不预填 build/data/science 成功，更不预判 quality_passed。

## 2. 审阅范围

六个新执行文件全文审阅，共 1,172 个实际源码行（不计文件末尾空 split 元素）：

| 文件 | Git blob | 字节 | 实际行 |
|---|---|---:|---:|
| pen_pair_build.py | defbd7c58d0109bc0e45c033befa81f4a3c97fa6 | 10,421 | 166 |
| run_pen_pair.py | 4de7c3c97eeac0b63b680d2672e0140142d6c61c | 18,813 | 285 |
| pen_pair_transport.py | d1bad61f7e5b75e2d8d28e7c2add9a71e23f78e7 | 10,108 | 170 |
| pen_pair_verify.py | 5150e3dbbdd4f4aac245beb70a10b3a86d83aa98 | 7,123 | 129 |
| pen_pair_science.py | e5215e3017c999596c5434eafb35dddf3f849325 | 12,311 | 202 |
| hepta-pen-pair-experiment.rs | 01e1d181e23b5f087afbc5384f41780cc14b324b | 11,326 | 220 |

原四科学源仍为 fe14af323eb54e43d86aa2058db774abcc13e4f8 中的 data / policy / critic / 八例，原 642 行审阅范围与其 EXP_BINDING 保留；本次把这些同字源与实际调用者逐项接合。已全文读新入口实际调用的原 byte_inputs、owned_command、pen_prepare、bootstrap、recovered_runtime、rescore_runtime 与 build_profile；worker_checks 限实际 command 路径，pen_checks 限实际 Meter 路径。没有把未调用的旧检查器或 183 个 Rust 文件的全文语义重审冒称已完成。

46 个独立 Git 对象、2,590,464 B 的首次/末次全文内容及 SHA 均相等，详见 READS。四 bundle 的 183 个原文件、1,987,197 B，另逐一核其原始 payload SHA、模式和完整库存；这项是字节准入，语义范围仍如上。

## 3. F1：产物寿命缺口

定位：

- pen_pair_build.py:46–51：select 只从 Cargo JSON 取 executable、完整读取一次并返回原 target 路径/pin/metadata。
- pen_pair_build.py:105–108：inference 与 wire_tests 均保存该原路径。
- pen_pair_build.py:156–161：末次再读原路径，没有独立字节副本。
- run_pen_pair.py:161–163：science 的 binary 必须等于 build artifacts_after.inference，因而仍依赖 Cargo target 路径。
- run_pen_pair.py:238–241：build 输出清单排除整个 target 目录；原 RESULT 虽保存其内容身份，清单未提供可独立消费的保全文件。

这不是“现包会删除文件”的结论，也不推断此前 CLI9 文件消失的原因。问题是 build 与 science 分为独立实际作业，其间需要 Root 核收与授权；仅记录可消失的 target 路径，不能建立两个阶段间的独立原件保全。即使 science 正确拒绝缺件，也会使已付费成功构建无法按计划继续。

最小修订边界已获 Root 同意：在 select 首次全读时，将两份原始产物各 create-only 保存在本次 owned compile root 的独立目录；保留原 Cargo 路径、pin、metadata；新文件须完整字节相等、SHA、执行权限、metadata、读回和 fsync；science 使用保全文件；加入完整文件清单与明确读写/临时占用预算。不能用后来的另一次 rebuild 替代已选原件，不能把副本身份写成旧 inode，也不能声称普通 copy 排除了所有外部并发修改。作者后继尚待独立窄核。

## 4. 构建、锁与实际 Owner 边界

原 BASE_PEN_PLAN 的 183 文件目录没有覆盖写；两个新增路径为 src/bin/hepta-pen-pair-experiment.rs 及 src/bin/pen_pair_support/mod.rs。NATIVE_ADDITIONS 为两个 create-only hunk，+452/−0；从空文件重构分别逐字等两个源。合计 185 文件、2,008,452 B。policy 放在 support/mod.rs，不成为额外自动 bin。

根 workspace 保留 hepta-types / hepta-infer-core / hepta-neuron 三 crate；Rust bin 需要的 Digest32、serde derive、serde_json 与原 PEN API 均来自该目录与原 Cargo。24 个 registry 包的 name/version/checksum 逐项与原 Cargo.lock、archives 和 external pin 相接，未增依赖、未改 lock 或原 crate/default features。

build 使用原 compiler-profile 全快照和 31 个 external 完整字节/metadata；其中已包括固定 TOOL_PLAN、空 git config 及 24 个归档。原 build_profile 仍读取其固定 v16 TOOL_PLAN；该输入在 external 内，未被偷偷改成当前最新工具链。

两次真实 Cargo 命令分别 build bin、test bin --no-run；均 offline/locked/ci-test/固定 target/jobs1，210 秒与 16 MiB 输出帽各自明确。随后一条 --list 与一条完整八 wire-tests 命令，10 秒/1 MiB 和 30 秒/1 MiB，共四个原 Owner。list 与 run 都要求八个精确名字且无空过滤、无 failed/ignored/filtered。八例只证明固定 wire/输入拒绝/失败序列化范围；它们不代替后面的真实 PEN forward 或质量评分。

实际 Owner 的回收、等待、waitpid/group absence、双 EOF、receipt 与输出 hash 接口原字复用。科学阶段另外两次 teacher/test Owner，不是复用 build 的四次结果。阶段先决来自 Root 明确闭合 H；源码批准不是实际通过。

## 5. 数据、标签、冻结与策略信息

data 阶段只消费原始 ZIP 的完整固定 SHA，并复用原 data 核：tra 7,494 / tes 3,498；重复原始 16 字节去重、跨集合相同输入剔除与冲突标签拒绝、固定 domain hash 排序、512 fit / 128 calibration / 256 exposed-test pairs。标签仅用于离线一致性、拟合 target 和最终评分；原 fixture 的预测字节不当标签。官方 test 已暴露，文案保留这一限制。

data 先完整读取原 archive，解码后再完整读回相同 bytes/metadata，然后写出 INFERENCE、LABELS、DATA_RECEIPT、DATA_RESULT 与 manifest。入口另写 ENTRY_RESULT / ENTRY_MANIFEST，旧 DATA_RESULT 不覆盖；晚期源码/收尾失败必须由实际 H 非零和 Root 的接受流程保留，不能只读早写的 passed 字段放行。

science 只有在 Root 填入真实 data_H 与 compile_H 后继续；再核 compile RESULT/MF、完整 eight wire cases/four commands、原 model 和 binary pin。Root 接受的授权是真实先决，不是自动发现所有历史输出的替代品。

teacher 以 1,280 个真实 digit 输入分别进行 fresh 的 4/6/8 三次付费 session；每次的共同四点状态严格同字。拼成 640 个 192 维 pair features：仅前 512 pair 参与一次 lambda=1、193 维 ridge，后 128 只选择固定 calibration baseline 并记录 critic proposal。critic.bin 与 FIT.json 写入、完整读回后才进入 test Owner。没有利用 test 输出调整系数、baseline 或菜单。

Rust request 使用 deny_unknown_fields，teacher/test 都不接收 labels；全部 16 输入字节本来已可见，不声称未计算后缀是新噪声。在线 learned actor 只读真实共同 (4,4) 的 192 个 F32 state words，再按固定顺序 F64 计算三个分数；该 profile 不等于仓中其他 64 维 Q24 接口。

## 6. 真正付费输出与评分接合

teacher 逐行验证真实原始输入、4/6/8 point count、stage、错误字段、四组状态字、每个 paid logit word、实际 spike 与 15 分量 used/remaining；共享四点 state 也全字检查。test 对 256 pairs 的四个实际运行 arm（固定 0/1/2、learned）各保存完整 receipt。learned 的 F64 scores 和 choice 与顺序 Python reference 逐字相等；其全部 latest portfolio receipt 必须等于相同输入上已付费运行的那个固定 arm，不能只比较类别。

正常固定费用独立复算：

- teacher：3,840 fresh sessions、23,040 points、3,840 paid heads；
- test：2,048 sessions、12,288 points、2,048 heads；
- 合计 5,888 sessions、35,328 points、5,888 heads、两次模型 load；
- 256 次 native critic 与 384 次保存值 reference critic；
- native 与 reference 各 52,992 个类别比较；
- Gram / RHS / residual 的点积项分别 19,071,488 / 296,448 / 111,747；
- 15 point 计数中 hit 相关三项保留实际上界，其余要求固定等值。load softplus、额外 gain audit、critic 运算及控制/I/O 不冒充零成本。

普通 math.exp(-2.5)/exp(-5) 两次只产生训练 target words。验收另固定调用原 Account.exponential(-5,2)、(-5,1) 各一次，完整 started/returned/reserved 账，与原 interval 源相接；相同 exponent argument 的带符号系数先合并，再取区间。实际 r=(correct_0+correct_1)/2，所以 0/1/2 个正确输出的联合计数进入同一 eta=5 moment，不作输出独立性假设，也不平均两个 CE。

同 mu 为 (511/512)U_256+(1/512)e_j。256 个 moment 顶点上界须严格负；两个输出错误率 support 须非正，才可记 quality_passed。原 uniform root ratio / zero-log CE bounds 仍只是 uniform 字段。15 分量操作差支持独立报告，完整物理价格与泛化通过均为 null；quality_passed 不等于完整物理资源优势，更不是全模态结论。科学负结果允许 completed=true、quality_passed=false，保留原始结果。

## 7. 数值 Epoch、I/O 与失败范围

science 使用原 recovered Reader 与 rescore Epoch。18 个本地 helper 实际由冻结 SOURCE 加载；NumPy linalg/原 unittest 依赖在 before 前触达。旧 14 critical + 当前 libc/libm/Torch definition pins 的 preflight、完整 loaded modules/files/maps 文件集合的首末检查原字复用，真实 metadata 在本次运行建立。没有把 Python 父进程 Epoch 冒称两个 Rust 子进程的全部动态映射；后者的 artifact/compiler/system 来源与实际 Owner 单独记录。

science 总写 48 MiB、含 Owner 目录 52 MiB；24 原始行 shard 上界 37,748,736 B，正常 payload cap 总和 47,259,232 B，低于 50,331,648 B，余 3,072,416 B。八个 Owner 文件另计 4 MiB，正常合计上界 51,453,536 B，低于 54,525,952 B。32 次输出尝试的总账在写前预约，完整读回原字节；这不是在任意 I/O 故障下保证最终 RESULT 仍能保存的承诺。FAILED_STREAM 的 3 MiB 上界受同一累计帽约束，旧 partial 不删除、无 retry。

source 每件上界 1 MiB，bootstrap 小读另记；原 byte reader 8 GiB / 200,000 calls 与 Python write 1 GiB；Epoch 单独 2 GiB / 16,384 calls；原 Meter 全 owned root 计量，96 次扫描等原帽保留。计划时间 build 600/540/580、data 120/90/110、science 600/480/540 秒（H/work/final）相接；同步 BLAS 或系统 I/O 的 wall time 不由 Python checkpoint 保证，实际 H 与终态仍必须验收。

Shards 逐原字保留 row，callback 失败的当前 raw 仍留在 pending；未完成 shard 在原 Owner close 中尝试保存 FAILED_STREAM。Owner 失败后 drain 的字节不一定交到 sink，record 显式区分 delivered-prefix 与 Owner observed hash，不能据此声称失败 stdout 全字已经保存。finally 核全部输入与 Epoch.after，entry 再核 source/AUTH/额外原件；receipt 文件与成功记录逐项 join。最终写或 deadline 失败保留晚期错误、首错和实际写前缀，退出非零；不得重跑来代替该失败。

## 8. 静态核验与尚待项

32 source 物化文件 / 2,463,545 B，freeze 的 31 payload、map、完整 manifest/index、三份 AUTH/request 全项相接；模板 approved=false，source publication 与新 actual 槽保持 null。原入口 failure-tail patch 5 hunks +9/−3 正反逐字等；两新 Rust 文件的新增 patch 逐字等。

待完成：作者的两产物独立保全后继、其完整 metadata/预算/MF/science 路径；Root 真实 data/build/science 执行与原件核收；实际词一致性、质量结果和执行成本。没有把本源码审阅转成其中任一实际通过。
