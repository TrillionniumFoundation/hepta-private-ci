# joint 跨主机声明字节 schema 与最小接线草案

本包仅将已审迁移方案推进为严格 manifest、只读全字节核查及有限无损装包核心。它不是新的 joint producer，不是云任务 carrier，也没有发出可执行科学 normal。父源固定 `f4cb89f7522f49060332c1ef4b922f842409444d7af86f7917549a2a9476a3ca`；原数学、预算、来源和接受门不改。

## 已写源码

`source/cx_manifest.py` 严格解析独立 manifest：拒绝重复 JSON 键、NaN、额外字段、非规范路径、重复逻辑/物理路径、类型混用和未声明链接。单件最多 512 MiB、声明原字总量最多 2 GiB、最多 50000 文件、manifest 最多 32 MiB。`closure_scope` 固定为 `declared_files_only`，`complete_transitive_closure_claimed` 固定 false。即使所有声明文件都读过，仍不能在本 schema 中写“全部项目依赖已经迁移”。

`source/cx_bytes.py` 对每个物理路径独立 nofollow 打开全部祖先，完整 SHA/EOF、路径与 fd token 前后匹配，装包完成后再访原路径。具有相同内容的两个实际路径仍须分别核验，不能用一个已算 SHA 掩盖另一路径丢失或变型。

`source/cx_environment.py` 逐行保留原完整 inventory 的 regular、directory、显式内部目录 link 三类。新的 content-only 关系保留路径、mode、文件内容和相对链接目标；它明确不继承旧 device/inode/uid/gid/mtime/ctime 身份，不声称 native/Python/NumPy 数值兼容。它不能替换旧 `fd_restore_transition.admit_current` 的精确本机恢复合同；后续新 profile 需显式调用新关系并另外产生新运行环境准入。

`source/cx_pack.py` 是未执行的装包库，不是独立 entry。它以完整 manifest 原字和每个原正文创建单个 `INPUTS.zip`，固定日期、成员顺序和 DEFLATE9；完整 ZIP 包含 manifest、中心目录的总字节必须 ≤64 MiB，再全读所有成员 CRC/SHA/EOF 和第二遍完整 ZIP，才可记 `private_64m_fit=true`。任何失败保持 null，留下有界 partial。库要求未来 caller 提供不同 work/absolute-close guard、OS CPU/AS 和外部 watchdog，并在 finally 保全完整 report；本包没有冒称这个尚未组装的运行外层已经存在。

## 64 MiB 结论由原件决定

现已完整核对的 f4 源 ZIP 是 4977410 B，确实小于私有 64 MiB；这只证明源码档自身可装。当前原有 B ZIP 是 93625984 B，两份 F frames 共 44497274 B，checkpoint 7039982 B，worker 590392 B；加 B report 的六个主要原件共 148545517 B。当前环境 inventory 完整列 23135 行，其中 21151 个 regular，合计 1083870556 B。

这些未压缩或既存压缩文件的字节数都不能证明“任何无损再压缩必定不行”，也不能证明“完整依赖能压进 64 MiB”。目前没有对所有所需正文执行一次完整装包测量，所以完整 private fit 仍 null。`data/DECLARED_INPUT_PLAN.json` 仅把现有明确 pins 映射成逐物理路径的可审计划；它仍不等于所有传递依赖。`data/INPUT_EVIDENCE.json` 分开列源码档已实际完整核验、环境完整库存事实、选中大原件已保存身份和未本地取得正文的边界。

原恢复计划还保存 exact Torch wheel 196253677 B 的身份。若选择“原 wheel 原封上传”路径，这一个上传文件已超过 64 MiB；它不是本轮新数值必需读入的模型，也不能据此推断安装内容的最优压缩下界。若 Kaggle 接受既有私有 dataset 版本引用，可以另作多 dataset 的来源闭合；当前没有这样的已准入 dataset id，不填假值。

## 最小 source 层适配

| 现有实际入口 | 后继需要的最小变化 | 必须保持的关系 |
|---|---|---|
| `source/jw_sources.configure/after` | 单独新 profile 加载明确逻辑→物理映射；源树/hash 和 loaded-module 前后仍完整核验 | 不改旧 source identity，不把外国路径标作原 `/home` 当前路径 |
| `dependencies/W/source/ow_sources.read/descriptor` 与 `ow_inputs.load/unchanged/environment_after` | 新 namespace 的只读 original resolver，所有历史 JSON 正文仍逐字保存 | descriptor 的原逻辑路径、完整 SHA/size 与新物理位置同时保留；原历史 normal 不改 |
| `dependencies/W/source/ow_fcache.admit` | F02/F03 frames、44 groups、ACK/return、关闭/normal 全部关系继续在搬运原字上验证 | 原 H/mask/W 与同输入对应不能由 pack 成功代替 |
| `ow_baseline` 及原 B saved admission | 原 B 全档和 6144 词/旧 endpoint 来源仍按同一消费逻辑重核 | 不删历史档或用摘要冒作实际全部保存图 |
| `fd_environment.cached_environment` / `fd_restore_transition.admit_current` | 新跨主机环境分支，历史 inventory 完整保留，current token 自己采集；另验 ABI | 不沿用旧 7 inode/time＋5 parent 的本机恢复例外 |
| native worker 的创建/one-use tape/VJP 入口 | 新 host 的 executable + 动态库/架构/浮点条件重新验收 | 不把 ELF SHA 相同自动当 ABI、数学或时间保证 |
| producer 与 saved outer | 新 source/normal/key/输出、实际资源和独立 reader，外层完整失败前缀 | 14400+1800、完整图、双 seal、release 次数、paid J/U 双门和旧失败均保持 |

这里没有把以上列出的未来接线改进现网或冻结父源。最少需要新 carrier/source-input/source-after/native/environment 五类关系及配套独立 saved consumer，不能只改根目录字符串。

## 运行与输出界限

joint 完整要求仍为 72 GiB 空间、科学 AS6GiB/normal8GiB、14400 秒工作＋1800 秒关闭、完整图/两候选、32GiB evidence/35GiB archive。没有把缩短时限、裁剪图或丢掉失败保全当作迁移方案。Kaggle 底层 43200 秒声明可覆盖时间数值，但当前账号在 refresh 401 阶段，硬件和完整输出协议仍未实际资格。Colab 当前新 science profile 的有效工作时间/输出帽也未覆盖这一整套请求。

完整 migration manifest、当前 cloud observation、private dataset identity、current environment、native qualification、producer/saved actual 和 root review 都保持 null。以后若只做装包测量，也须先完成有限 caller：建议 CPU1/nice15、AS512MiB、work600/close60/absolute660/normal720，声明原字≤2GiB、partialZIP≤96MiB、report≤32MiB；这些是一次完整测量的失败帽，不是能在期限内完成的性能承诺。本包没有执行该测量或提供待误发的 science normal。

## 下一步的可检验退出条件

第一步不是分配大云任务，而是根审核准确且完整的迁移输入清单，并取得所有正文作有限无损装包。只有全清单/整档/前后原件关系通过，才能回答所选 64MiB 私有入口是否容纳它；失败应报告完整 partial 和具体帽，不换成不完整输入。随后才能依据新 host 的真实容量、ABI 与输出合同选云 carrier。当前有据 desktop fallback 不证明云永远不能支持。
