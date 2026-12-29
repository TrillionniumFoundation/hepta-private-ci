# Q13 composed 保存值提取：独立实际读回结论

**已完整通过保存值与原字审计。** 本次有界本地只读进程 exit 0，86,898 项检查全部通过，stdout 79 B、stderr 0 B，外层 2.872191841 秒，内层 2.775614451 秒，CPU user/system 2.481759 / 0.351460 秒，最大 RSS 97,136 KiB。没有重新执行 Core、量化器、模型、codec、native、目标读取、H 或 Git。两次只读失败原件保留，未改写为一次直接成功。

## 固定实际来源

原 ROG 提取作业 `1a2b99378ec-49c7-1715`，原科学源码 MF `2d8856f6d9a9563472b7c3d470df23921328fbae1a994d483bd8556030ea8a6f`。原 outer ZIP 4,700,812 B / `5bc800337f8894433124a50cc7606e70302184b96d187a43b985f649899018d6`，receipt 351,307 B / `d6e6378d69a26287f8aa205e7303bcadf3796fb6f5bd00e99eb765504ab9465f`。新正常作业原请求、START、终态及完整 392/0 字节双流已互相绑定。保存的提取总 wall 12.981151713989675 秒，保全前 wall 12.507022407837212 秒，CPU 1.050697 / 0.324433 秒，原 maxrss 42,636 KiB，原 55/60 CPU、55 work、70 outer、90 normal 与 512 MiB 上限未变。

## 全部读回范围

- 新 ZIP 的全部 2,451 成员、26,515,419 展开字节，以及嵌套旧 Q13 ZIP 的全部 2,408 成员、21,276,552 展开字节均逐件流式核 SHA、CRC、EOF、命名空间、原 manifest 和 receipt；两层均没有只读抽样。
- 23 件新源码/manifest 与本机冻结原件、源前后逐字相同；98 件旧源码/manifest 与旧源前后全量一致。旧源清单的 role 字段只属于清单描述，前后采集清单按原 path/bytes/SHA 语义核对。
- 777 请求、777 完整返回及 777 对应 CHECKS 全部读取、核 pin 与预声明标签/输入。涵盖一次旧原件准入、752 类表示提取、24 次 batch 序列化。
- 保存的 25,066 行 CHECKS 全部解析并核连续 index、真布尔值、阶段和标签；777 次完整返回后的检查顺序与各返回的全部布尔检查相符，旧 2,408 成员的四项保全谓词逐一存在。
- 24 份 workload JSON、base64、MAP 和完整序列化返回逐字相符。共 4,512 planned case，参数严格为 5 个 u64 加真实 bool；MAP 的 u64 全为规范十进制字符串，解析不经过 JavaScript number。
- 每类六步逐项追溯旧原始 request/return/checks。四个 helper 期望取旧 calls[1:5]；第 5 步取唯一 entry opcode 17；第 6 步取旧 entry final。这里只解码已有 u64 的字段表示并比对原值，没有再次执行 sum4、仿射、点积、量化或 Core。
- 全局核 752 × 5 = 3,760 条保存连边，其中 48 条跨越 188-case batch 边界。所有期望 producer word 与保存 consumer argument 一致。跨批边清单单独保存。
- 旧正常作业 `1a2b958b133-49c7-13ea` 的完整 537/0 字节双流、旧 child 的 243/0 字节原流、receipt、两层全档及原 30,433-check 只读结果均绑定原字。旧 26,320 量化返回和 130,848 local Core opcode 返回仍为原历史实验；本片没有再次计算它们。

## 失败和存储路径

首次只读实例在 0 个检查时被 `no original symlink` 拒绝：root 已把 actual 原件移到 /dev/shm 并以 workspace 链接保留。随后仅显式绑定解析后的既有 canonical 路径，逐字/SHA 证明相同，不放松符号链接门。第二实例在 13,947 项通过后，workspace 余量不足，写完整 ZIP 索引发生 ENOSPC。失败前缀、部分索引、两次原请求/START/两流/RESULT 均保留。

成功实例使用完全相同 source MF `62e4f083eff07c16d88d39a099ea49ad8cdf53ad3d1ac797f77423524b2e67a7`，只将只读报告输出置于本任务独立 /dev/shm 目录。根明确授权该输出路径。原数据、源、接受条件与预算未变；不据 tmpfs 报告写入声称原生产磁盘持久性或性能改善。

## 正式 HIA 的独立边界

新增官方 native 返回已验数 **0**。本片只验证保存的期望值与请求关系，未核正式 native producer/consumer 返回，不声称 native proof、loaded execution 或性能提升。

另一冻结包 `runtime_hia_q13_composed_actual_reader_v1/HANDOFF.json` 的 MF 为 `cf8e0bfadea700e341952c9ef85b2b5046b57272875c12959e982905c7f7044f`。其共同原件/24 contexts/proof/pagination/global joins 已有源码，actual-case/custody decoder 因首批正式测量 schema 尚未取得而无条件 MissingData。应以 root 后续完整官方 measurements、execution/custody 和 query artifacts 页为依据，在独立新版本闭合；不得用本片保存期望值代替。
