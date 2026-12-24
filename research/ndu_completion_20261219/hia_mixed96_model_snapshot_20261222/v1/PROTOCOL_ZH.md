# HIA mixed96 真实模型字节事务：最小后继合同

本包为 SOURCE ONLY。Root 审阅、实际源码发布与正常 ref 全文回读后才可派发唯一请求；本次没有运行 Python/AST、NPZ 解码、HIA、Native、SMT、模型或事务。原 R3、原 64 字 ABI、现装 x230、Final Native V3、旧 UNKNOWN 和全部原结果保持原件。

## 1. 固定对象与可观察出口

固定 seed 7103、mixed96 k0；它在实际端点结果出现前被选为事务样本，不根据收益选择。消费已发布 mixed96 保存字值与 form/verify 原件；本任务不重做稀疏求解、不验收五个科学门，也不使用 USPS。字值 qualified 不能解释为模型质量被采用。

| 对象 | 原完整模型字节范围 | 事务选区顺序 |
| --- | --- | --- |
| parameter::theta.image_refiner__2__bias，64 个 F64 字 | [75672, 76184)，512 B | 0–63 |
| parameter::theta.image_refiner__0__bias，32 个 F64 字 | [52376, 52632)，256 B | 64–95 |
| 其余 19 个参数/缓冲角色 | 原各自固定范围 | 不进入写选区 |

完整模型为排序后的 21 角色、119864 B；实际 R3 完整基线 SHA256 为 116d4a470398ca3fe540b04e837f7ca1aa7d4a4d4f61c955bcc0424e8e85aaf8。入口由原 STEP600 的 18 参数逐字对照 generator/actor 导出，核 3 缓冲及 metadata，核每个角色和完整基线 SHA，再散写两个不相邻选区。完整候选 SHA 仅在未来字节装配时计算保存；当前已固定全部 21 个候选角色 SHA，其他 19 角色与基线相同。

新 32 字块保存值实际只有 4 字变化；其余 28 字是有意的同值提案，仍真实调用并计费。旧 64 字块的实际变化数由同一固定字值逐字比较记录。96 是调用位置数，不是声称 96 个参数均数值改变。原 checked_edits 的 64 字/不许同值规则不修改；新的 checked_edits 限定完整 0–95 顺序及有限 u64 字值，允许同值槽。

## 2. 原 ABI、正常 fresh 准入与真正事务

原同一纯 u64 字函数 ndu_f64_word_proposal_v1、三 u64 入参/一 u64 返回不变。Core SHA ad153491aab647dd864dac38609ea444f5cb4c46854fbdcb263cbae2910277e5；13728 B ELF SHA 1fee966958990f0331a89307382ebf0a42d81eaf092e0e8c89c9d10bc8a4cc6b。它只返回条件字值提案，不执行浮点 continuation、模型前向、硬件 CAS 或跨 96 字原子修改。

复用原 R3 的正常 repaired HIAAgentService、原 objective 的 allow_unchanged=true / require_net_benefit=false 和私有自有副本。先按原 104 文件闭合 store 做逐字复制；旧 180 s context 和 R3 context 不获得新期限，不修改其时间、journal 或 receipts。正常创建新 context；原 source/objective 与明确 192 次 cost 声明经既有工具路径生成新 receipts。计划仍为 8 个正常准入工具调用、2 build、4 linker、5 SMT queries、2 reference 和 2 Native cases，然后正常首次 adopt 新测试 slot，持同一 lease。

仅原 host SnapshotOwner 的 flock、完整 head CAS、SQLite FULL/WAL、durable intent/receipt 承担串行事务。MixedModelSnapshotOwner 复用 initialize、_model、_binding、_staged、commit、_publish、_poison 与 close；只新增两个选区的 stage/restore/_apply 与明确 192 调用账本。stage 逐字得到完整候选并全角色验证，原 parent head 仍 active；commit 切换完整候选 artifact；restore 在相同 lease 下逆向 96 字并核完整 119864 B、21 角色，generation/epoch 单调增加。正常成功才 release 同一 lease。失败不自动 inverse、不换 key、不自动 release；intent/unknown 继续禁止新工作或重放。

## 3. 预算与费用口径

| 层 | 新声明上限 |
| --- | --- |
| 每次 Native | 原 10000 ms / 268435456 B 不变 |
| 正向 + 逆向预留 | 96 + 96；192 × 10 s = 1920 s，另 5 s 清理预留 |
| 独立 host transaction | 1970 s；stage 前 worker 至少余 1975 s |
| fresh context / worker | 2300 s；准入阶段仍 300 s cooperative return 门 |
| 原 owned-command child 收尾界限 | 2310 s；preflight 后须至少余 2320 s |
| outer / H | 2350 / 2400 s |
| H memory / CPU | 1 GiB / 200% |
| retained output / 最终文件数 | 原 64 MiB / 2048，含最终 RESULT 和 OUTPUT_MANIFEST |

这是新独立事务的显式预算，不回填 R3 的 1330/1700/1750/1800 s。300 s 只是一层返回检查，不当作同步 service.call 的抢占中断保证。1920 s 是原 per-call cap 的完整预留；实际较快也单列原测量，不能用实际经验承诺必在较短预算完成。超时/空间/文件数超限一律不能成功，partial 与未决调用保留。

新 MixedWordLedger 继承原 durable per-call intent、observation、after_call、transition、epoch 和未知隔离；新 schema 固定 lifetime 192、每方向 96，仅用于新 DB。旧 128/64 policy 原字节未改。同值槽也消耗一次调用。每次完整 stdout/stderr 与真实 Native receipt 沿 repaired service 既有 process_output 保留；没有 tap 或伪造 native completion。逐调用 host wall 与实际 Native measured ns 分开，未观察值仍为 null。

父端要求实际 child exit0、两 EOF、原 Owner wait/ECHILD/group absence、13 个主机合同检查、192 个 settled lease calls 与另 2 个准入 Native；最终成功 stdout 报 final_count 和完整最终字节。model_forward_calls 和注册 Linear MAC 为 0；控制字函数不是生成器费用观测。质量、生产采用、硬件原子性及 general NDU 仍 false。

## 4. 固定来源与完整性

MODEL_INPUTS 固定 13 件、1658862 B：3 原 NPZ、原模型/loader 源、R3 完整基线表与实际 mapping/result、mixed96 原 candidate/verification/original-words/manifest/result。这里只把 hex 字值解码为原 F64 存储字节，不重新进行 RN-even 或任何矩阵/优化计算。mixed96 RESULT 只做完整原字节身份绑定，实际数值证明不重新执行。

SOURCE_BINDINGS 固定 41 件、2069729 B，包括 9 新运行模块、2 配置、原 R3 的 2 个 snapshot 模块、6 原 owner 模块及旧修复工作流入口。原 4453 文件/131730647 B repaired tree、45 runtime identities、104 原 store 文件的首末规则仍走原入口。原 checkpoint_snapshot.py/模型加载源码不被修改、导入模型或执行。

本次只读核到 3 NPZ 与 mixed RESULT 仍为 nlink1，完整 SHA 同原 pin；9 源与 2 配置已全文回读。9 模块尚未 AST/导入/实际运行，不把文件复制或静态阅读叫资格通过。原 R3 128+2 Native 的实际成功只作来源与可复用接口证据，不能充作本次 192+2 的结果。

## 5. Root 唯一派发

依 SOURCE_MANIFEST 与发布组审阅；全部新源及 SOURCE_BINDINGS 经真实正常 ref 全文/blob 回读后，填写 PUBLICATION_RECEIPT.template 的实际 commit、逐文件 map/readback 和观察，不预填未来通过。将实际 receipt 创建为本 root/PUBLICATION_RECEIPT.json；只填 TRANSACTION_REQUEST.template 的实际 receipt SHA，原 source-binding SHA 和预算保持。唯一定义 key 为 ndu-hia-mixed96-model-snapshot-transaction-282018167c22-v1。

本包不新建 12+4 runner、qualification 层、安装步骤或模型实验。完整执行出口限于真实已保存两 bias 在隔离完整模型快照上的 apply/commit/restore；任何后继真实 F64 continuation、在线生成器 forward、科学五门或生产 adoption 都需要它们自己的真实接口与证据。
