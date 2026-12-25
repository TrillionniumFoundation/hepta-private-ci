# 三策略内部 law 快照：原 v4 外层后继

## 当前交付

本包补齐已冻结十九件内部 law 源的实际入口。原十九件、原数学核、原模型和三个权重均不改。
新增三个 Python 共 536 行；入口从已实际完成的 v4 run_rescore.py 作八个 literal hunk，+146/−145，逐字正反重建。
两个工作由同一个固定入口的两个显式 stage 执行，各自独立 AUTH、idempotency key 和 create-only 输出目录。没有新的通用 Owner 或子进程调度。
所有 actual H、资格 RESULT/MANIFEST 和快照结果目前均未知；源码审阅和 immutable blob 回读不是实际运行。

## 固定文件位置与装配

源根：/home/qian-qi/.cache/ndu-internal-soft-law-282018167c22-v1/execution_source_v1。
资格输出：同父根 qualification_v1；快照输出：同父根 capture_v1。
MATERIALIZATION_MAP.json 精确列三十个执行 payload、SOURCE_FREEZE.json 与 SOURCE_MANIFEST.json，共三十二件 322741 B。
Root 只在这一个新源根 create-only 物化并全文核 bytes/SHA。旧 v4、旧十九件和旧结果均不修改。
执行入口自行 create-only 建 stage 输出目录；Root 不预建这个输出目录，不删除已存在的输出以重试。
AUTH 文件位于父根 AUTH_qualification_v1.json 或 AUTH_capture_v1.json；两份 proposed 模板给出固定路径、profile、源清单、预算和待回填实际字段。

## 第一阶段：十八项新资格

只运行 law_cases 的十四项及 law_format_cases 的四项，完整名称固定在 EXECUTION_PLAN。
预期八个正常返回、十个指定拒绝。旧十六项 Q32 资格、旧布局九例、六维和十二维 LP 均不重跑。
该阶段没有实际模型输入，没有构造模型、forward、训练、反向、科学随机抽样、exp 或 log。
为逐字复用原 v4 Epoch，它会导入固定 Torch/NumPy 及全部本地 helper；因此不称纯 stdlib 运行。
所有资格 helper、cp437 和执行模块先加载，再取 before 的完整模块、maps、文件 SHA 快照。
每组仅在整个固定函数返回并核对全部名称后标 complete。若组内中断，该组的逐例完成前缀与细工作量记 unresolved，不补零或补 passed。
真实部分组报告、首错、外层 elapsed/IO 和 runtime 首末检查保留。
成功时保存 RESULT.json 与 MANIFEST.json，并完整原字节回读。只有真实整数零、双 EOF、complete/durable/terminal 全闭合的实际 H 才可成为第二阶段前件。

## 第二阶段：一次三个固定快照

Root 将第一阶段真实 H 的八字段、RESULT 与 MANIFEST 的原 bytes/SHA 回填 AUTH_capture。
入口实际读取并核同源、同 freeze/MF、十八项全返回、零模型工作、完整 runtime 和无收尾错误。末端再读两件原资格文件；不重跑资格。
实际输入是已有八份数据/权重及六份旧 P1078/C512 表，共十四件 1156185 B。
INPUT_PLAN 固定原 1103 初值、mean600、full_root600 权重，原十八参数与三个 buffer 身份，完整 P1078/C512 ID 和顺序。
原 data_gate 保留：C512 是同一 P1078 的真实前五百一十二行；投影仍逐字核 ID 和全部字段。
构造的三个模型仅复用原 JointLowCost/set_arm；没有重新初始化选择、训练、反向或调参。

每个策略恰十七批，合计五十一批、3234 个上下文。
新增付费 full-tree 工作为 2090561088 linear MAC、1034880 叶 exp、112585392 metric scalar；训练、反向、科学 RNG 和 root log 均为零。
原 capture_policy 在同一次 tree 中保留六组节点 soft probabilities、五组叶 payoff 数据，以及 id/label/cost，共十四个 NPZ 成员。
其参数和 buffer 在每个策略前后分别全核，原十八参数与三 buffer 不变是成功条件。
新 P1078/C512 表逐输入与已有同策略表比较全部旧字段的原字值和差值；不同即如实保存，不假定跨时刻 F64 完全相同。
每个策略输出 P1078、C512、law_snapshot、old_field_words 四件；总十二个 NPZ，加 RESULT/MANIFEST 共十四个正常原件。
实际尚未形成这些新文件；模板中的 future slots 不冒充现存结果。

## I/O、运行库与收尾

两阶段都沿原 300 秒 H /240 秒工作/280 秒终末，2 GiB 进程内存、CPU200。
原 rescore_runtime.Epoch、recovered_runtime.Reader、bootstrap 逐字不变。
十四 critical 文件、当前 libc/libm、两个 Torch virtual-def 源合计十八件 preflight 在本次 H 内完成；AUTH 不要求未发生的外部 runtime_preflight_complete=true。
原每 Reader 1024 opens/8192 calls/2 GiB 门保留；八个至多五百一十二文件 shard，全局 4100 opens/16384 calls/2 GiB 逐请求预扣不变。
第一快照完整哈希后，原 _after_budget 先用实际集合大小和两个原 reserve 公式证明第二遍与余下 maps 可放入剩余预算，才允许工作。
字节、模块、maps 与来源首末门不被旧资格或本次表值代替。

普通命名输入仍为 192 次/32 MiB；capture 正常九十八次保守预约 24060542 B，qualification 正常六十六次保守预约 776620 B。
快照输出较大，因此另列完整回读账，而不挤入或隐藏于这 32 MiB。
qualification 总写 8 MiB；capture 总写 96 MiB；单快照 24 MiB、RESULT 6 MiB、普通文件 4 MiB；总输出尝试不超过十六。
每次写和回读先预约剩余额度，成功须整原字节相同。回读包括每文件一字节 EOF 哨兵，硬上界分别为 8 MiB+16 或 96 MiB+16。
整体显式读取分三本账：原 loaded-runtime 2 GiB、命名输入 32 MiB、stage 输出回读。不能把第一本账的 2 GiB 称为全进程读取总量。
原输入解压仍至多 256 成员/16 MiB/单成员 2 MiB。
新快照输出另核三档案/四十二成员/60 MiB/单成员 3 MiB、CRC/C-order/全部固定形状与 id/label/cost。
全部解码后 payload 哈希逐件与序列化前数组核同；准确额外 hash 输入 112403328 B。
新的 FiniteBuffer 只包裹原 np.savez_compressed 内存写端，单文件容量及累计两倍写量在每次 write 前检查。
数值 epoch 的 after 快照在 NPZ 序列化之前，沿原 v4 范围；之后只有压缩、格式核验、哈希和 JSON 输出。不能宣称它覆盖任意后续 lazy import。
首次错误、final_errors、资格 partial、捕获 work 的 attempted/returned、解压和写入账分开保留。晚期失败不改原 RESULT 字节，另尝试保留 FINALIZATION_FAILED 并返回非零。
64 KiB 写余额专用于此失败原件；已有输出不覆盖，不删除、不自动重试。

## 验收边界与后继用途

这个 capture stage 形成连续 soft law 的完整保存量，不执行内部 Q52 sampler，也不运行离线真实表的 Q52 验收或任何 decoder。
冻结 nineteen 的 evaluate_saved_law 只被预加载及合成资格调用；真实快照消费需要后续明确的固定输入与实际请求。
Q52 节点 TV、同一已验 Q32 根混合和同 μ 的数学界保留原十九件，不把连续期望直接称为真实物理轨迹。
保存的叶 payoff 仍是原 F64 batching 结果；单路径/单样本机器输出、概率相关的中间特征、认证 exp、root/内部抽签、装载、非线性和 decoder 的完整费用均另有证明义务。
已有 constant Q32 与新可见两状态 root portfolio 可复用同三个策略快照，但本入口不新增条件抽签或重新优化。
全部数据是已知训练域 P1078/C512；不称新 holdout，不用已曝光外部域调参。

## Root 派发顺序

先审阅本包与 unchanged nineteen，发布固定源，再按 map 物化三十二件并核全文。
填 qualification AUTH 的真实 source_publication/source_review_complete，按唯一 qualification request 派发一次并完整收齐结果。
只有该真实结果闭合后，填 capture AUTH 的资格八字段与两原件 pin，按唯一 capture request 派发一次。
本交付没有 author H、host 写、模型/import/AST 执行或 ref 操作；只有不可变源 blobs 与全文读回。
