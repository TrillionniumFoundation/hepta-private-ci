# 两次训练 980 个已保存原件：纯数据去重/XOR ZIP 与单次 immutable blob 上传

## 固定范围与状态

1. 本包只准备源码；本次作者没有执行 Python、AST/import、模型、科学计算、H 或 Git tree/commit/ref。
2. 只读取两固定 run_01 下清单指定的文件。两清单原字分别为 67200badc908a2a83c1e7012fbfd2b0eec849225 和 cc78e2e454c019b8eab5ccfdee802baafb94dcbe；其 SHA/字节在 PLAN。
3. 每份清单列出 489 项并明确排除自身；加入 ARTIFACT_MANIFEST.json 后各 490 项，共 980 项、149,903,260 B。不是“490 个清单条目再加自身”。
4. 按 SHA256+size 去重得到 405 份唯一内容、59,739,360 B；13 份唯一 checkpoint 内容含 1 份初始原字与 12 份 XOR 差分。所有原路径仍分别全读、全 SHA 核验，不因去重跳过另一路径的真实磁盘核验。
5. 不补外部 source/input 原件，也不把树中只有 hash 的反事实 payload 声称保存。980 项正是两份父清单保存范围；没有执行模型/优化器或重新生成任何原件。

## 读取与可逆表示

6. 自根目录逐组件 O_DIRECTORY/O_NOFOLLOW 打开；每个叶 O_NOFOLLOW，必须 regular、nlink=1、精确 size，单件≤4 MiB。
7. 每次读前/后对 fd 与同目录叶路径核相同七项 stat：dev/ino/mode/nlink/size/mtime_ns/ctime_ns。atime 不在该版本中；任何不符拒绝。
8. 两清单的外层键、schema、bool、489 数量、各叶精确两键、真整数 size、64 位小写 SHA、路径组件、17 个 checkpoint 路径/长度及总字节均严格核对；重复 JSON 键拒绝。
9. 两份清单已读字节作为各自的原件进入归档，不再从磁盘重复读。同一 checkpoint 的初始原字 SHA 固定 d82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348，长度 3,308,492 B。
10. 其余唯一 checkpoint 只作同长度逐位 XOR 后 ZIP DEFLATE；实现的 little-endian 整数 XOR/to_bytes 与逐字节 XOR 相同，不解析 F32、不做数值/科学运算。初始对象保留 raw。
11. 每条 INDEX 映射保 run/path/原 SHA/原 size/stat7/object_key/representation；objects 给实际 ZIP member、编码长度/SHA 和 base。其它唯一文件逐字 raw ZIP；重复内容引用同一对象。
12. 原件每路径读一次恰 149,903,260 B；源码、后续 ZIP 验证和上传读回 I/O 另列，不把它们伪称包含在这项原始输入字节和中。
13. 只核已声明路径，不遍历或声称审查整个 root 的额外文件。各文件是其读取时点的版本；不冒称跨 980 文件的原子文件系统快照。

## 归档、失败与完整验证

14. 固定 task 下仅 create-new output_01；已存在则在 OUT_FD 建立前拒绝，不写旧输出。原 run 和原文件不修改、不删除。
15. archive.partial.zip 写每一块前检查 offset+length≤64 MiB；seek 也限界。父 FSIZE 64 MiB 仅在原 soft/hard 不更低时收紧，不上调既有约束。ZIP64 关闭。
16. 归档共有 405 对象＋INDEX.json＋packer.original.py＋RESTORE.txt=408 members。输出索引≤2 MiB，源码≤64 KiB；所有对象的解压长度均已由固定原清单约束。
17. 关闭并 fsync 后，重新打开 ZIP，核完整成员集合/长度/压缩方式/无加密；全部原字读取完成会校验 ZIP CRC。INDEX/packer/README 与当次原字相等。
18. 重新读取初始 raw 对象，逐唯一对象恢复原 bytes，完整 SHA/size 逐项核验，再核全部 980 路径映射。然后全读 ZIP 算 SHA256 与 Git SHA1 的 blob framing；stat7 前后相同。
19. 完整验证后才在独占新目录 rename 为 originals.zip，立刻更新 retained_path，再 fsync 目录。失败时保实际 partial/final 文件、已完成索引和读取观察，不把未完成对象认成完整。
20. 这些检查只证明与固定原清单字节一致，不重做科学验收，也不证明清单中的科学主张。

## 唯一上传与真实预算

21. 单独交付预算：正常 desktop H 180 s、MemoryMax 1 GiB、CPUQuota 100、nice 5；不是任一科学 run 原预算的一部分。
22. 内部共用 170 s 绝对窗口/ALRM；压缩、验证、请求构建与 gh 都在该窗口。调用前 remaining 必须严格正；gh communicate 使用余量，不在过期时补一个最小超时。
23. 仅一个 /usr/bin/gh api --hostname github.com --method POST repos/TrillionniumFoundation/hepta-private-ci/git/blobs --input -，无 shell、无 caller retry、无账号/凭据切换、无 tree/commit/ref。ROOT 已正常观察该 gh 对本仓库 push=true；此事实由 ROOT 提供，作者未重新探测。
24. 上传前 ZIP 再完整读并核 SHA/Git；base64 JSON 在内存中经 stdin 发送，不写超过 FSIZE 的大请求文件。只使用普通 gh 凭据配置，清掉 debug/trace 日志开关，禁交互；不打印环境或 token。
25. gh 独立进程组，stdout/stderr 写独占新文件；子 FSIZE 收紧为各文件 1 MiB。没有给 Go 子进程设置会误拒虚拟地址预留的 RLIMIT_AS；总物理内存由正常 H cgroup 约束。
26. deadline/异常后仅清理自己 gh 进程组：TERM 1 s、KILL 2 s；没有杀任意 PID。180 s supervisor 仍是硬外层，最终 fsync/收据也在其覆盖内；不能保证极端 IO 阻塞时优雅收尾。
27. 正常返回 exit0 且 response.sha 精确等于本地 ZIP Git SHA1 才标 acknowledged_same_git_blob。超时/非零/响应缺失为 unknown，保 intent/ZIP/原 gh 日志，不重试、不把 unknown 解释为服务端未创建。
28. gh 的内部 HTTP 行为来自所装普通 CLI；这里只保证一次 caller 进程/一次指定 POST 操作，没有实现额外重试、换路由或绕过 429。
29. 本地最坏输出按 ZIP64 MiB、INDEX2 MiB、失败 partial_index2 MiB、双日志各1 MiB、verification/intent/receipt 各64 KiB，共70.1875 MiB单独列明；source staging 另≤64 KiB。不能把 ZIP 上限等同全部本地输出上限。
30. 正常 API 原 stdout/stderr 保在新目录，H stdout 只输出固定结构结果/摘要，不输出请求 base64 或凭据。若 gh 在异常前未有完整日志 hash，则只保原文件，不冒称已完整核验。
31. 最终 passed 要求全部原件→可逆 ZIP→完整验证→同 Git SHA 上传确认均成功。任何步骤失败不能重跑训练，也不能自动重复上传；ROOT 可按保留 identity 做后续正常只读接收。

## 源码身份及未执行事实

32. 唯一当前源码 Git 81075d09ef34c114a76fc48f885d6e949675dc59，22366 B，SHA256 84246f908af6c2ade13504d913551b1049c78b76c1670e946ead20a37ce64390，462 行。PROCESS/CREATE 只引用这份源码，ROOT 决定是否启动。
33. 目前 actual input disk versions、ZIP 实际大小/哈希、上传 API 回执均 null；清单静态计数不等于原磁盘再次验收或上传已成功。
