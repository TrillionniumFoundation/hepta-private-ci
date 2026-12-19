# Batch slot V2 已保存 490 原件归档合同
## 1. 范围与固定输入
本包只准备一次数据归档，不执行训练、评分、模型、AST/import 候选，不触 H、网络上传、Git tree/commit/ref。ROOT 后续独占正常启动与原件接收。
输入根为 /home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-three-root-hildreth-slot-batch-20261218-v2/run_01；对应 ROOT 报告成功的原科学 job 1a28e81903b-774e-8b86。归档结果不能替代该科学作业的验收。
父 manifest 固定 Git 27b09acbe7b081dee23363a7f89d95c3af121646，73208 B，SHA256 fb029e9b003a660138bc741ebeeb595e55731753a7d7f1b988356f664af5f213。
schema 精确为 hepta.neural-media.three-root-hildreth-slot-batch.parent-artifacts.v2；manifest_excludes_itself 与 external_input_and_source_originals_excluded 均须为 true。只接收四固定顶层字段及每行 bytes/sha256，重复 JSON key、非有限数、非法/越界路径均拒绝。
manifest 内 489 路径 76061749 B，加自身即 490 路径 76134957 B；其中 calculation/ 下 485 路径 76048739 B，另外 child.stderr / child.stdout / child_phase.json / parent_receipt.json 合 13010 B。
## 2. 完全由新 manifest 推导的内容表
按 (SHA256, bytes) 去重：包括父 manifest 为 271 唯一对象，原字合 40538762 B。未含父 manifest 时为 270 对象 / 40465554 B。没有沿用旧 V1 的 203 / 30238527。
checkpoint 精确路径集合仍为 initial 与四臂各四个 proposal，共 17 路径，每件 3308492 B；本次为 9 个不同内容，其中 1 个 initial 原字及 8 个 XOR 对象。不是旧 V1 的 6 个 XOR。
initial 固定 SHA256 d82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348；原字对象先写入，其他 checkpoint 对此等长字节 XOR，表示版本仍 xor-initial-v1。
本次 263 raw 对象＋8 XOR 对象＋INDEX.json / packer.original.py / RESTORE.txt＝274 ZIP 成员。所有路径与对象映射在 PLAN.json；XOR 的 encoded_sha256 此时为 null，只在实际读取原字后计算，不从旧运行猜值。
PLAN 是审阅数据，不是 packer 的额外输入或调度器。唯一输入准入仍由固定 manifest 原字和源码常量决定。
## 3. 对已运行 V1 的精确差分
唯一基线 source 75cbc7443918b44b453accd63ffb87ddfd51e8f4，373 行 / 18630 B，SHA256 f14887ce1413906f2551f7f0058597f0e80569e005c22a8a0ff75636f7f81482。
新 source 94136b3ab8dc6704c53c9e5c29c0c79c5ebc8f7b，373 行 / 18703 B，SHA256 d4cb9c511497541a0528253b6b14b88d00418233d27baaa3f8b49a4dbb2726c6。
EXACT_DELTA 6ac83ce98573d3262f86d7647e1c7a79745a4554 仅 10 处唯一文本替换：描述、全新 TASK、总输入字节、固定 RUN tuple、receipt/index schema、unique/ZIP/XOR 计数。正向重建新字节，逆向逐字恢复旧源码。
15 个未改顶层函数与两个类完整原字保留；collect_rows / verify_zip / main 只有上述固定身份或期望计数差分。NOFOLLOW/regular/nlink1/stat7、完整 SHA、XOR、ZIP CRC/复原、失败保留和关闭顺序均不改。
V1 实际成功启动原件 153c424c3348204301ee9b44d97ef56fd154a80b 与终态 75c263107bdf4c21d0018ffdd3f8d2e24b127dcf 已正常读；其成功不被转写为本次已成功。
## 4. 文件读取、内容复原与证据边界
每个原路径都会独立完整读取，并核精确大小/SHA、regular、nlink=1、描述符与路径 stat7 前后相等；内容去重发生在读取后，重复路径也不能跳过原字核验。
路径按目录描述符逐段 NOFOLLOW 打开；父 manifest 自身另核 Git blob，目录自身在结束时再次取得与比较 stat7。各原文件核验属于各次读取时刻，不声称跨 490 文件的同时快照事务。
INDEX 保存 run/path/原 SHA/size/stat7/object_key/representation；对象保存其 encoded SHA/size 和 base 引用。原始浮点字节完全不解析、不舍入，不将 hash 等同于丢失 payload 的替代。
ZIP 关闭后重开核 274 唯一名字、各成员解压长度、DEFLATE/无加密、CRC；读取全部存储内容并 XOR 恢复，再对全部 490 映射核完整原 SHA/长度/表示，最后完整重读 ZIP 算 SHA256/Git 并再次核 stat7。
只有完全验证后才将 originals.partial.zip 改名 originals.zip。任何失败不覆盖、不删除旧原件，不重试、不上传；已写 partial ZIP 保留，可写时出版 partial_index/receipt，硬超时或 I/O 出错不保证最终报告一定完成。
本 ZIP 自包含地恢复这 490 个已保存原路径；外部 source/input originals 与未保存的反事实 payload 不在 manifest 中，仍不包含，不宣称完整反事实轨迹可重放。
## 5. 资源与正常请求
新 TASK 为 /home/qian-qi/HeptaRuntimeTasks/ndu-three-root-hildreth-slot-batch-originals-490-20261218-v2；源码 create-only，output_01 独占新建。ROOT 应先创建/读取该任务目录与精确源码，不能重用已有 output_01。
PROCESS 采用已成功 V1 实际 /usr/bin/python3.12 和 -I -S -B -u，argv 绑定新 source SHA；稳定新 idempotency key，不含 shell/stdin/网络命令。
本次外层请求固定 180 秒、MemoryMax 536870912 B（512 MiB）、CPUQuota 100、nice 5。前三项按 ROOT 本次明确边界，nice 5 是请求的显式低优先级值；不从旧 START 未列出的字段倒推旧资源完整值。
源码原内部 170 秒 monotonic checkpoint＋SIGALRM 不变；finally 可写出版受外层 180 秒保护。不能据 V1 成功或静态数量保证本次不超时/不触发内存门。
ZIP 保持 64 MiB，单原件 4 MiB，INDEX/partial INDEX 各 2 MiB，pack 源 65536 B；RLIMIT_FSIZE 保持 64 MiB，不抬旧硬限额。
271 对象的未压缩编码长度与原长相同，合 40538762 B；再加实际 INDEX、源和 RESTORE。ZIP 压缩率、峰值 RSS、实际 wall/CPU 仍 unknown，运行时 CappedZip/FSIZE/readback 必须全部守住 64 MiB。
这些是各文件上限，不冒称整输出目录只有 64 MiB。成功正常有 ZIP、INDEX、verification、receipt；失败可能另留 partial ZIP/partial INDEX。预算独立于旧科学 600 秒 / 96 MiB，不改变旧科学预算或结果。
## 6. 本次交付状态
已做完整源文本阅读、manifest 原字身份/严格 canonical 重建、490 路径/271 对象/9 checkpoint 纯数据计数、10 处正逆替换、15 函数/两个类原字核及 CREATE/PROCESS 身份闭合。
当前只是可审准备：实际原文件 stat、XOR encoded SHA、ZIP 大小/SHA/Git、归档作业终态均为 null；未调用 H、未执行 packer、未改变 ref。
