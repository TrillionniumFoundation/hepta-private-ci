# 三策略 internal-law 外层限定独立源码审阅

## 结论与范围

本次限定源码审阅未发现新的确定阻断。它支持 Root 继续审阅和准备两个分开的有限请求，不等于 18 项资格已经运行、三策略 capture 已通过或物理 law 已获得认证。作者的实际资格槽与 capture 实际结果仍为空。本审没有 H、宿主写入、候选导入、AST、Torch/模型、资格执行、求解、训练或 Git ref 操作。

对象是 DELIVERY_INDEX dda50938ef423603812f84383bd89d0a364e5438 所列 43 件，以及原入口和索引自身，共 45 件、456027 B；所有全文第一次与末次回读逐字相同。完整身份保存在配套 READ_IDENTITIES.json。原十九件核心的已有独审范围不被本报告冒充为重新证明；本次重点是三份新 Python、最小入口差分、直接使用的数据/模型/NPZ/runtime 接口与所有新元数据接合。

新入口 run_internal_law.py 为 312 行；其相对固定父 run_rescore.py 的 ENTRY_DELTA.patch 共 8 hunks、+146/−145。本次以纯会话 JS 按原文正向和反向重建，两个方向均逐字相同，没有执行 Python。新 study 为 143 行，阶段检查为 81 行。

## 1. 冻结、请求与两阶段

1. SOURCE_FREEZE 精确列 30 个运行 payload，合计 311152 B；加 freeze 和 MF 后为 32 个 native 文件、322741 B。MATERIALIZATION_MAP、MF、冻结清单逐项名称、完整 bytes/SHA 和目的路径相接。
2. 原 core MF/freeze、六个旧 capture 来源、十三个 v4 依赖与候选实际保存原文的身份相接。这里只认证冻结字节和程序中所检查的来源关系，不从源名称推断未来机器执行。
3. qualification 与 capture 为两个新的、不同 key/output/AUTH 的请求。均使用固定 physical-recovery venv 的解释器，完整保留 -I -S -B 与本阶段的 -X pycache_prefix；H/work/final 为 300/240/280 秒，2 GiB、CPU 200。
4. AUTH 模板没有预填 source_review_complete、source publication 或未来真实 H 成功。capture 必须消费新 18 项资格的实际 RESULT、MF 和完整终态字段；它不重跑 18 项，也不能以旧 16 项或旧模型运行替代新资格。
5. 资格阶段可导入固定 Torch/runtime，但不构建或评分模型；capture 才读固定 14 个实际输入并准备三套权重。预载 evaluate_saved_law 不等于 capture 调用了 q+ law 消费器。

## 2. 十四输入、IDs 与旧表比较

固定顺序为 initial_baseline、mean600、full_root600。14 个实际输入合计 1156185 B：八件权重/数据与六件旧 P1078/C512 表。INPUT_PLAN、EXECUTION_PLAN、SOURCE_BINDINGS 的路径、bytes/SHA、列顺序、18 参数和三个 buffer 身份全部相接；本次静态比对 54 个参数 pin 和 9 个 buffer pin，没有读取 native 模型数据或重新评分。

P1078 与 C512 的 x、target、label、id 必须具有既定 dtype/shape/有限值/域和唯一 ID。C 表按实际 ID 找到 P 行，四份数组逐字相等，且明确要求 C512 就是认证 P1078 的前 512 行。因此 study 对新 P 表取前 512 行的实现不是只凭行号猜测 cohort。

旧表的八个字段按原格式完整验证；M、−Q、pixel 与对应独立列接合。raw MAC 和已保存 F64 normalized MAC 各自保留，不能将 F64 除法结果说成精确有理 rawMAC/18000。比较输出保留七个标量字段全部旧/新 u64 words 和普通 F64 差，共 45276 个比较元素；相同字段未被预设为同字，也不删除不利差异。它是来源与数值差异记录，不会悄悄替换旧实际结果。

## 3. 三模型与 51 批工作

固定模型构造器、类型、ParameterDict、模块、18 个命名参数、三个 buffer、CPU f64、requires_grad、无 hooks 等门在 capture 核中保持。每个模型完整参数/buffer 身份在评分前后检查，且没有 .grad；失败时未完成的后照保持未完成，而不是伪填相同。

三列各 1078 个 context，各 17 批，合计 3234 个 context、51 批。每批只调用一次原完整 tree，并用同一次产生的节点概率、叶 mass、reward/pixel、exp 参数及 exp 值构造 law_snapshot；没有第二次 image forward，也没有训练、反向、优化器或挑选候选。leaf 成本仍是固定原五路成本，10/100/100/10/100 个叶；派生快照不增加路由或物理选择开销。

本次根据冻结维数独立复算的正常路径计量与预算相等：

| 项目 | 固定正常路径 |
| --- | ---: |
| forward linear MAC | 2090561088 |
| exp | 1034880 |
| metric scalar 计费 | 112585392 |
| snapshot F64 words/context | 2170 |
| 三份 snapshot 原 payload bytes | 56201664 |
| 参数/buffer 身份读取合计 | 719184 B |
| 已计复制 bytes | 113094192 B |
| C512 表复制 bytes | 184320 B |

这些是源码推导的预期，不是本审实际跑出的费用。实际 started/returned/completed、partial work、runtime 与拒绝都必须由后继 H 原件给出。原 128 MiB snapshot copy 门和其余固定费用门没有被当作免费副作用。

## 4. 数值 Epoch 的准确边界

入口先核源码、AUTH、冻结与输入；Epoch.preflight 认证 14 个 critical 文件、当前 libc/libm 和两个 Torch virtual 定义源。普通 Reader 算法未变，Torch 虚拟别名沿已有精确 type/singleton/static sentinel/source pin 门，其他相对路径仍拒绝。

所有新 helper、cp437、NumPy/Torch 及预载消费模块均在 prepare 和第一次完整 numerical snapshot 之前加载。capture 的三模型准备也在 before snapshot 之前。其后在规定 CPU 线程数、deterministic setting 和舍入设置下执行固定评分；评分后检查数值设置并完成整个 after snapshot，才开始 NPZ 序列化。

完整 before/after 的 modules、maps、files 与 critical 关系按原 Epoch 门检查；2048 个文件、4096 个模块、8 个各至多 512 opens 的原 Reader，以及全局 4100 opens/16384 calls/2 GiB 字节账保持。逐请求预约覆盖失败短读。before 完整文件大小还用于预约第二遍全文件读取及剩余两份 maps，不能只以文件数推定字节预算充足。

本报告明确不扩大数值 Epoch：after 之后的序列化和可能 lazy import 不属于已封数值照的覆盖范围。它们仍受外层输出、截止、首错和来源回读门约束，但不是已证明与模型数值阶段同一个模块集合。当前 profile 的历史 metadata 与本次运行观察也分别记录，不预设 inode 跨运行不变。

## 5. 大快照与严格回读

每列输出 P1078、C512、old_field_words、LAW_SNAPSHOT，正常共十二个 NPZ。三份 snapshot 各十四成员，共 42 成员；id/label、原 320 成本及 2170 F64 words/context 全部保存。三快照原 payload 为 56201664 B，小于固定 60 MiB decoder 总帽；单 raw NPZ ≤24 MiB、单成员 ≤3 MiB、NPY header ≤1000 B。

解码器检查唯一完整成员集合、ZIP store/deflate 与无加密、CRC、NPY 1/2 版本、小端 dtype、严格整数 shape、C-order、精确 nbytes 和完整 payload。原普通输入 decoder 允许正确 C/F 布局并转 C-copy；新快照则主动写 C-order 并要求严格 C-order，这两个边界没有混用。

每份快照完整文件被 checked 回读，逐成员重新解码；与原数组的每份 payload 完整 SHA 接合，合计原/回读 payload hash 112403328 B。id/label、固定 costs 也独立核。验证失败保留失败，不把压缩成功、ZIP CRC 或任一部分成员通过冒充整份同一快照。

## 6. 输入与输出的两个独立账

普通 checked 在实际 read 前预约 expected bytes+1 哨兵，核 exact canonical path、regular/nlink1、before/open/after metadata、size 与 SHA。固定 capture 正常普通来源/输入读 98 次，保守预约为：

2×311152 + 2×(4582+7007) + 2×1156185 + 2×65536 + 2×(6 MiB+4 MiB) + 98
= 24060542 B < 32 MiB。

qualification 对应 66 次、776620 B。原 192 次普通读取帽保持；普通单件 4 MiB，实际资格 RESULT 单件 6 MiB。真实 runtime 的大库读取使用独立原 2 GiB Reader 账，不藏进普通 32 MiB 账。

输出独立预留 16 次 write attempts 与 16 次完整文件回读。qualification 为 8 MiB、capture 为 96 MiB 总写，回读相应另记总字节加 16 个 EOF 哨兵。单 snapshot 24 MiB、RESULT 6 MiB、其他 4 MiB；保留 64 KiB 失败尾文件。FiniteBuffer 在 write 前检查 end-position 及累计写入，累计不得超过两倍单文件上限。输出为 create-only、fsync 后全回读，不覆盖旧文件。

上述保守预约可证明账面上限一致，不能保证新 H 的所有文件集合、真实时间和结果序列化一定成功；达到任一限额必须实际拒绝并留部分费用。

## 7. 失败、资格准入与尾部

work 首错先保存；work、模型前后观察、NPZ 逐项完成位与输出失败分别记录。finally 对已读的固定输入、源码、资格两原件及 AUTH/freeze/MF 作末次核验；失败不能通过复写 first_error 变成功。

正常 capture 成功还需要实际资格来源闭合、三模型/51 批与全部固定 work 完成、十二 NPZ 输出完成、三快照严格解码同 payload、before/after epoch 完成、首末来源相等、无 I/O cleanup 错误。部分数组可按固定计划留下，但没有满足全部门时 RESULT 不能 passed=true。

RESULT/MF 已写后的 late failure 用新尾文件保留，并使进程非零；原 RESULT 不被改写。原 post-output deadline 和 stdout flush 后门仍在。这些是源码可见的失败语义，本审没有模拟任何失败路径。

## 8. 本报告不支持的推论

- 18 项资格和三策略 capture 尚未由本审实际执行。
- 已保存 soft 节点/叶快照不等于真实整数路由、root ticket、decoder 或调度成本已经实现。
- 本次 forward 费用和旧 policy MAC 各自有定义；额外 encoder、coin、dispatcher 的真实费用未被本包免费加入旧列。
- 三策略旧/新评分可能不同；所有实际差异应保留，不能以源相同替代新的运行照。
- 固定 P1078/C512、固定三权重的结果不能推广到未覆盖输入、一般 encoder Markov 充分性、全局 NDU 最优或外部域保证。

审阅结论为“未发现新的确定源码阻断”，不构成未来执行成功或真实物理桥闭合的保证。Root 仍是唯一实际 H 与 ref 发布者。
