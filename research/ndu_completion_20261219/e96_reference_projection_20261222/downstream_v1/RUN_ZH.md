# 保存 E96 新块：唯一有限稀疏诊断请求（SOURCE ONLY）

## 1. 范围与来源

本包把已实际完成 E96 的三份原单位 4×32 新行映射为原 sparse-nullspace wire，随后分别调用原构造器与独立检查器。新运行只在 Root 全文审阅、正常分支发布并确认后才可派发。本次 author 只做 AST、字节写入与完整读回；没有执行本入口、映射器、消元或 checker。

固定原训练 512 行、原 STEP600、三个 seed=7103/8207/9301。INPUT_PLAN 的 13 个原件共 4,176,043 B：原实际 owner/driver RESULT、MANIFEST、三 projection、三 anchored cost、旧 strict INDEX 和三 strict certificate。它们前后各完整读取；原文件只读。该步不读取 USPS，不选择 ρ、不根据外部负结果改变输入或选择规则。

实际 E96 H0、complete/durable/confirmed 和双 EOF 由 Root 已独立核验。本入口保存其真实身份并再核原 JSON 文件身份；它不查询 H，也不把 JSON 的 passed=true 冒充新取得的 H 终态。

## 2. 最小接线与独立性

唯一 CLI 是 run_saved_e96_sparse.py。它直接复用已冻结的 e96_qual_owner_io.py 做有界字节读取、创建写入和完整库存，未复制新 owner、子进程监督器或资格框架。

sparse_nullspace.py 和 check_saved.py 是旧 15 项实际资格所用的逐字源码。新的独立进程将明确的 e96_sparse_budget.py 加载为它们所声明的 rational_budget 依赖；旧源/模块/结果均不改。四个依赖源和本包全文件在运行前后完整核 SHA。所有新加载名字必须尚不在 sys.modules，不能静默替换已加载旧对象。

构造器返回后先完整保存 CONSTRUCTOR；checker 用同一个返回对象独立重算等式，不导入构造器也不消元。结束时完整读取保存字节并核其 SHA 等于当时 canonical JSON。不是另一次构造器重演，也不把 checker 费用当构造器费用。

字段抽取另计 736 次规范 hex record 读取/seed，共 2208；高度再核 128 个原始 pair/seed。0 Fraction 属于这两项转码检查，不包括随后明确调用的构造器/checker。两 API 的实际 Fraction/registered operations、墙钟、max bits 各自保存。Python/GCD 位操作、JSON、hash/IO、解释器不宣称已逐指令计数。

## 3. 明示的新位长 profile

原 raw B/b0 输入门仍 4096 位。BIT_BOUND_ZH.md 在实际行高度 (110,112,104,3667) 下推导正确路径返回值上界 31070，故新返回 Fraction 和保存证明解析门显式取 32768。原每 API 50000 次 Fraction、200000 次登记操作、10 s 不变。

检查器读保存证明时必须允许新证明位长，不能与原始输入门混用。此修订与原 4096 profile 分开；旧资格里 8191 位返回拒绝不再是新 profile 的预期结果。旧 15 项有限资格没有被重跑，也不冒称新 profile 已资格通过。

只在此进程内将整数十进制转换上限设为 10000，finally 恢复原值。无需无限制设置。未知或超限保持 incomplete/rejected/failed，不提高任何 cap、换 key 或声称 Γ=0。

## 4. 固定资源与实际结果

建议唯一 H：90 s、128 MiB、CPU 100%、nice 10；程序从入口计总 85 s，最终 RESULT、MANIFEST、库存、stdout flush 之后还核同一截止。每 seed 之前预留 22 s，每个 API 前预留 12 s；任何实际 API 超原 10 s 自身门必须按失败停止。

上限最多 3 构造 + 3 检查，总 300000 Fraction attempts 和 1200000 registered operations。这是各独立 API cap 的和，不预称实际耗用。一个 API 未返回时其未报告工作为 unknown，不记零。

新输出根独占 create-only。每 seed 的 INPUT/MAPPING/CONSTRUCTOR/CHECK 合计≤4 MiB；每文件≤4 MiB；全根≤16 MiB/16 files，成功恰 14 files。读取总返回字节≤32 MiB/128 calls；本包 source≤1 MiB/32 files、前后各读，13 数据前后共 8,352,086 B，最后完整输出读≤16 MiB。helper bootstrap 5778 B 单列，非 book 计数。

失败不清理旧输出、重放或跳过 seed。保存能取得的部分结果与费用；后继 seed 保留 not_run。任何最终 I/O/库存/截止失败都令进程非零；已写 RESULT 中较早 passed=true 不能覆盖后续 H1。只有实际 H0、三终态、双 EOF，加终端/完整文件检查同时通过，才是本次完成。

## 5. 可推出与不可推出的结果

positive + independent passed 只给此固定原单位矩阵的 Bz=0、b0·z>0、||z||∞=1、support≤4。complete inconclusive 给 root row-space 表示，不能推出扩大旧+新块无改善或 Γ=0。未完则只保留失败事实。

不形成参数字、不运行 F64 rounding、96 维实际端点、LP、梯度、模型或新数据集。此诊断不改变之前 first-feasible 五门实验，不冒称 root 全局最优、真实 q+ 改善、holdout 泛化或生产部署完成。两 bias 块混合、ρ 与实际五门接线另行预先冻结。
