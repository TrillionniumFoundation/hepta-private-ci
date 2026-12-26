# Joint 保全容量修订 v2：原失败、字节预算与封口范围

## 原始事实与修订范围

固定源 53bc2826bb9ed8f0eb13dd98e74acb7ce85742f6aebacc190cdf593186944141、实际发表 69dc71ead822d48c82151f353f67f1a420b070d4 的唯一首轮作业 1a2b17e8166-d253-2de63 是 FAILED。没有 RESULT.json。CHOICE_BEFORE_EVAL.json 和六份原 checkpoint 属于已保全的失败前缀，不能把它们改称完整训练成功。

首错误在 ntrain_study.py 的 eval_dynamic_score 中，经 score_tree、score_leaf 进入 decode 的 call_intent：事件原字已同步后越过 raw cap。该 decode 请求已登记而实际函数尚未调用，所以 requested 比 attempted 多一；不能将这一次补成已执行的解码。上层两个真实调用因该异常失败。finally 的 final_actual_counts 已写入，complete_return_index 被独立的 1 MiB 行政预留拒绝。

v2 只调整保全资源和配套元数据。所有原参数、初始化来源、目标、价格、NDU/CE、三试步、模式接受门、训练/部署菜单、eval 顺序、阈值、计数及六个原科学纯组保持原字。原计数增量日志可另立版本优化，本修订不采用；all-nine selector 也不混入此片。

## 唯一只读字节审计

normal 只读作业 1a2b1914092-d253-2e09e 逐帧扫描原 RETURNS.frames，校验完整文件 SHA、每个 record hash 和帧链，未导入原源码、NumPy、模型或 bank，未解码语义数组。完整文件 3,221,301,735 B，SHA ce19bf45d90d2604ecd99e66edf876e67b92f429d5db2a09e294982b8f6fe211。

共有 77,498 个完整帧：49,948 captures、27,550 events。保存了 27,528 次实际返回。NPY payload 2,129,989,352 B、node 181,406,868 B、graph 85,417,973 B、immutable bytes 98,916,835 B；begin metadata 合计 660,727,502 B。最大实际帧 32,646,353 B。各类之和另加固定头与 commit 等开销等于原文件长度，8 B 文件 magic 单独计入。

从已保存 complete-return 元数据按原格式计算的 index 长度为 3,197,170 B。计算只用相同长度的 64 字符散列占位以求长度；这不是原作业曾保存的 index 原字。长度已超过原 1,048,576 B 预留。原作者独立静审给出的正常 index 上界是 28,609×191+4096 = 5,468,415 B，仍小于 8 MiB 单事件 metadata 门，但不小于 1 MiB 尾部预算。这是两个不同的限制。

完整审计 RESULT 为 136,516 B，SHA 131771781c970d88484ec611328c7a3d5f5b003bece5ff4bcab76b145dcbace9，原路径在独立 ndu-natural400-joint-capacity-audit-29c21622-20261226-v1 下。为传输另生成 SUMMARY；没有改原结果。一次 binary_read 超时另保留，随后仅从已完成审计结果生成小摘要，没有重扫模型或数据。

## 完成规划与严格上限分开

原阶段剩余固定返回为：decode 658、score_leaf 165、conditional_actual 166、score_tree 4、objective_actual 4、c0_forward 40、pool_actual 1、hard_report 2、bank_postcheck 1，共 1,041。这些数由固定预注册矩阵减实际返回数取得，不补造实际成本。

对已出现的每种角色，将其 request、intent、return 各自最大完整帧长度相加，再乘剩余次数，得到 120,360,490 B。这个经验 envelope 不含尚未发生的 postcheck、C0/bank 回调、兼容检查和最终 readback/封口，也不能证明将来去重率或标量长度永远相同。

v2 在原实际前缀之外固定分配 1 GiB 给剩余主要调用（大于上述经验和的八倍），另 256 MiB 给剩余 callback、postcheck、兼容和读回元数据。这样规划量为 4,563,479,015 B，低于新 raw 5 GiB，剩余 805,230,105 B。此项是事前冻结、基于真实前缀的保守资源规划，不是假称某个经验最大值已经成为任意返回的数学上界。若它仍不足，原门照常失败；不得观察后自动放宽。

严格执行上限来自实际 Store/frame 合同：
- 每次实际算子之前检查 raw 边界。跨界后的下一实际算子被拒绝。
- 已返回值可以完整写完当前帧，单帧仍小于 64 MiB；不截断原数组来满足门。
- 跨界后仅行政事件有单独 64 MiB 总预留。所有事件仍受 8 MiB metadata 及 64 MiB frame 门。
- reader MAX_LOG 固定为 5 GiB + 64 MiB + 64 MiB = 5,502,926,848 B，容纳 raw、一次完整帧超出和行政尾部；读者不会因旧 3 GiB 范围拒绝一个合规的新原档。
- 65,536 captures、200,000 frames、2,000,000 immutable records、单帧和单对象界均不改变。未知尾、短写、失败帧、hash 或原件变化仍拒绝。

64 MiB 尾部可容纳正常 index 的 5,468,415 B、另 1 MiB 计数/固定封套、六个各 8 MiB 的异常行政消息，仍有 10,260,225 B。正常源标签有界、原固定调用栈有限；这不是任意外部异常字符串、硬杀、磁盘故障都可无限保全的承诺。任何未能封存的尾部和 finalization error 仍使实际过程失败，原 prefix 保留。

## 磁盘、文件和内存

raw 5 GiB；reader 5.125 GiB。另为子目录 checkpoint、controls、source 等分配 256 MiB，所以子目录规划 5.375 GiB。science ZIP 的完整写入后验门为 6 GiB，outer ZIP 为 12 GiB。child RLIMIT_FSIZE 的实际 set/get 同步改为 6 GiB，不能只改协议而仍运行旧 4 GiB 限额。ZIP_STORED 及 ZIP64、逐成员 EOF/CRC/SHA 校验保持原字；不按上限截包。

子目录、子 ZIP 与外 ZIP 同时存在的保守规划为 5.375+6+12 = 23.375 GiB；新工作前必须还有 32 GiB 空闲，不删除任何旧输入、失败原档或缓存。归档门仍是完整写入后的验收门，不能冒称系统一定会及时中断父进程 I/O。文件边界、空间耗尽与归档错误全部原样留失败。

operator memory 4 GiB、child AS 3 GiB 不变；没有放大任意单帧缓冲、数组形状或数值批量。更大的磁盘预算不等于已经证明峰值 RSS。1200 work、1560 child wait、1800 outer、1920 normal operator、1 CPU、nice15 及原 CPU1470/1500 全部不变。

## 独立四组小存储门

qualify_capacity.py 是单独源码门，不能自行启动。root 完整发表后可只执行其固定四组：最大正常 index 标签布局在 post-cap 区真实写入/读回；耗尽行政剩余额度时在追加前拒绝；跨 raw 事件已保全且下一 gate 拒绝；实际源容量常量、index 长度和越界 raw 构造拒绝。

它们只写小型虚拟 metadata，0 模型/codec/bank/训练，不重跑原六组科学门。第二组明确注入行政计数字段来制造预留不足，不把它说成真实已写 64 MiB。该资格不分配 5 GiB，不证明完整新训练一定成功。实际 normal terminal exit0、四个 CASE、PROCESS/RESULT、完整 archive 均由 root 核验后另行授权训练；训练入口不从一个未提供的资格参数自行推导已通过。

旧 source/作业/失败 ZIP 及原实际费用永久保留。若根授权 v2 新运行，则所有重复实际工作单列计费；它不是把旧 69dc 作业改为成功的续接。
