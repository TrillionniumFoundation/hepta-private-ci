# B2 统一留存容量：原 B1 失败与最小改版方案

状态：仅静态设计与原 metadata 算术；没有 B2 build、资格、Reader、native 或正式数据模型执行。原 B1 保持失败与全部原件。本稿不授权执行。

## 1. 已确认原件事实

原正式 job 为 1a2a5ead068-d253-17847，终态 failed/exit 1，非取消、非超时。故障发生在首个 hia_local 单元、第二代第 048 步：17 个 native 调用均已实际返回，然后原 128 MiB 留存门拒绝。不是 Reader/HIA 数值错误、1200 秒超时或未知调用。

原 358 条成本记录为 357 COMPLETE 加 1 FAILED，UNKNOWN 为 0；实际确认 1,921 native、4,517 Reader。8 个 frozen 单元完成已有两代路径，首个 HIA 单元只完成前缀，其余 47 个单元没有启动。未生成 E_RELEASE_EVENT，也未进行 E 模型调用。独立 curator 的既定 E 身份目录不等于 learner E 解封。

原 17 个不重叠 envelope 的 gross 合计 1,391,222,390,586 ns；加原 shared science 2,739,326,130 ns 为 1,393,961,716,716 ns。再加已观察 measurement metadata 607,244,045 ns，等于原起点至终态采样的 1,394,568,960,761 ns。最后不超过 8,192 B 的终态记录写入仍未被该采样覆盖；physical writes 为 null。以上不是历史 raw-to-result 总成本。

## 2. 原容量计数到底是什么

runtime_measure.retained 遍历该单元原根目录，累加每个独立 regular file 的 st_size，拒绝 symlink、hardlink 与非普通文件。单位目录内的 stdout/stderr、原 native 输入/返回、A2 输入/原件、参数、journal/witness 和所有控制记录都计入。

这是边界采样的“现存逻辑文件字节”，不是累计写入字节、磁盘已分配块、物理 I/O 或连续峰值。原 create-only 行为使已记录值不下降。全局共享文件和 h 外层日志不在单元目录内；其实际工作时间属于共享/外层记录。短 Unix socket 路径不是 A2 原件的迁移位置，A2 原件仍在本单元中。

失败阶段前为 134,099,498 B，阶段后为 134,903,561 B，envelope 记录后为 134,961,820 B。原上限 134,217,728 B；最后超出 744,092 B。

## 3. 第一 HIA 单元的完整类别统计

| 类别 | 字节 | 文件 |
|---|---:|---:|
| native eligibility 子进程原件 | 77,349,908 | 21,696 |
| native update 子进程原件 | 7,614,096 | 1,356 |
| A2 实际留存输出 | 36,276,021 | 7,445 |
| A2 派发与成本控制 | 3,338,599 | 1,230 |
| A2 原输入与训练绑定 | 3,910,780 | 236 |
| host 阶段控制与输出 | 6,070,090 | 2,298 |
| 参数头版本链 | 297,963 | 226 |
| 其他单元元数据 | 89,798 | 9 |
| 单元 envelope | 14,565 | 2 |
| 合计 | 134,961,820 | 34,498 |

F0_BEGIN、F0_RETURN、INPUT_PROVENANCE 与 stdout 文本各占约 16–18 MB；相同总字节数本身不能证明内容逐字相同。原格式有身份和诊断上的重复表示，但删除任何现用原件必须改变消费者合同，不能凭文件名认定多余。

元数据清单仅通过 lstat 和 PHASE_BEGIN 读取生成，未读取正式 feature/label payload，没有压缩试验或重新调用模型。

## 4. 固定完整方法的条件性容量估算

只使用已留存块的最大字节数及固定名册进行算术外推：

| 组成 | 原观测规模/最大值 | 完整 HIA 固定数 | 外推字节 |
|---|---|---:|---:|
| 每批 16 eligibility 加 1 update 及全部控制 | 113 块，最大 804,285 B | 128 块 | 102,948,480 |
| train Reader 与派发/输入原件 | 113 块，最大 198,749 B | 128 块 | 25,439,872 |
| ordinary committed Reader | 421 窗，按最大小块每窗上整 63,287 B | 1,907 窗 | 120,688,309 |
| gen2 真 owner 头读回 | 39,945 B | 1 | 39,945 |
| 已观察其他控制 | 590,717 B | 当前已发生 | 590,717 |
| 条件性合计 | | | 249,707,323 |

1,907 ordinary 窗来自两代 parent+candidate 验证 572 窗和合法 E 解封后的三 slot 共 1,335 窗。这里没有读取 E 内容。计划训练 Reader 是 2,048，native 是 2,176。

对应外推约 66,006 个文件和 6,387 个目录。A2 的 131,072 项门计文件与目录全部项，仍需保持。

这不是形式化最坏情况上界：尚未发生的 E、其他臂、跨 seed 文本长度和最终控制留存可能不同，已观察“其他控制”也不是完整终态上界。256 MiB 相对此估计只有 18,728,133 B 余量，不能据此证明全部固定方法会完成。512 MiB 提供约 2.15 倍该估计的留存预算，但同样不保证完成，也不改变时间、内存或失败门。不得把条件估计写成运行结果。

## 5. 两种存储路线的实际代价

### 路线一：完成后归档；或另设计压缩存储

原失败归档已经完整生成：73,493,203 B gzip tar，52,038 个原始普通文件；所有成员在归档重开后逐项验证 bytes/SHA。原路径没有删除或修改。归档包括研究二进制，不是仅第一 HIA 单元，因此其压缩比不能冒充各方法的可用在线压缩率。归档属于失败后的证据保存，不回写原科学成本或使旧 128 MiB 门通过。

在线压缩后删除原文件不是兼容修补：
- FilePin 直接打开原 path 并比较原 bytes/SHA；
- A2/native retained checker 与 optimizer 完整来源链会重新读取这些原件；
- owner 的 CURRENT、journal、witness 和冷读要求原布局；
- 旧 cost ledger 明确拒绝 create-only retained output 的下降。

要在线无损压缩，需要新“原字节身份/编码字节身份”双记录、严格解压上限、安全索引、关闭阶段的原件读取适配与缓存计费；活跃 owner/journal 不得随意打包。压缩、校验、解压和临时双份都必须落在原科学阶段或共享科学计量内，不能移出受计目录隐藏占用。这远大于一次容量常量改版，不宜为当前 B2 增加此新机制。

### 路线二：新研究统一 512 MiB，保留原件路径

建议 B2 采用此最小路线。56 单元与全部 7 臂使用同一个新 A2 二进制和 536,870,912 B 单元留存上限；不恢复 B1、不继承 B1 的“成功单元”。算法、种子、候选数量、阈值、T1 normalizer、Q/K、E 准入、1,200 秒及 2 GiB 均不变。若 B2 再次触及任何原门，仍失败停止、保留原件。

不更改默认单文件 128 MiB 读取/写入上限、160 MiB 固定资产复制总额、原日志上限或 A2 131,072 目录项上限；它们不是本次单元聚合容量问题。

## 6. 必须显式版本化的实际路径

| 路径/符号 | B1 | B2 必要变化 |
|---|---|---|
| source/runtime_measure.py::LIMIT_OUTPUT | 128 MiB | 512 MiB；既有 session/phase/envelope 消费同一值 |
| references/cost/ledger_schema.py::OUTPUT_LIMIT_BYTES | 128 MiB | 新参考版本 512 MiB；cost_ledger 原逻辑不变 |
| source/reference_loader.py 的 ledger_schema SHA | 原资格源 SHA | 绑定新源，不冒称旧资格覆盖新常量 |
| source/science_gate.py 的 GO 容量门 | 硬码128 MiB | 显式 B2 storage 合同及 512 MiB |
| protocol 的容量合同 | 原 PROTOCOL/ACCOUNTING_B1 | 保留原件，新增明确 B2 存储覆盖条款与前瞻合同 |
| A2 research contract.rs::MAX_OUTPUT | 编入原 V9 ELF 的128 MiB | 新隔离 research 源/ELF 的512 MiB |
| A2 files.rs::directory_bytes | 扫整个 unit_root | 函数与131,072项门不变 |
| A2 Ledger create/begin/finish | 对整个累计 unit_root 扫描 | 继续原路径，不能仅改外层Python |
| science_gate 的 A2 source/binary/资格门 | 原 V9 的133 Reader/30人工案 | 新明确 delta-lineage 与容量资格；原PASS不改名 |
| inputs/GO/source/assets/history manifests | 原 B1 固定身份 | 全部新身份，旧B1失败及已知/未知费用纳入历史 |

新构建和有限资格的实际成本也必须留作历史工程阶段；不以此次静态设计声称它们已执行。

## 7. 宿主空间观测

ROG /home/qian-qi 在原 metadata job 1a2a6126279-d253-17b37 中 statvfs：
可供用户 290,309,308,416 B；可用 inode 49,551,909。56 × 512 MiB = 30,064,771,072 B（28 GiB）。另预留 8 GiB 用于共享源、资产、全局记录和操作余量时，总需求 36 GiB，在这次观测下足够。

这是时点观测，不是空间预留或未来保证。新正式启动前须再次只读确认；空间不足明确拒绝，不能删 B1 原件。物理文件系统占用仍另有 inode/block 开销，逻辑容量不等于物理块。

## 8. 最小有限资格与未授权阶段

计划只验证本次容量差异和实际新 binary 身份，不重复 B1 正式学习：
- Python 原实际 cost/runtime 的 cap-1、cap、cap+1 判定，以及旧 cap+1 在新门下可接受；保留 unknown/nondecreasing 门。
- A2 原 directory traversal 的同边界与项数门；使用独立稀疏 padding 文件测试逻辑 st_size，不冒称这些是模型输出。
- 一条固定人工真实 A2 train/owned 纵链在旧 cap 之上运行，核原 Reader/committed输出及零重试；不读官方数据。旧 V9 数值资格仍单独原件保存。
- 新 binary/source delta 与原 V9 source/binary/资格的完整 lineage；只允许 MAX_OUTPUT 常量变化及明确测试附属，不能把原133次直接改成新binary133次。

具体有限名册、源、命令及资源先冻结交 root 审阅；当前全部尚未执行。B2 正式56单元仍另需 root 的新 GO，不能复用旧 key、输出根或原 lease 再开始一半研究。
