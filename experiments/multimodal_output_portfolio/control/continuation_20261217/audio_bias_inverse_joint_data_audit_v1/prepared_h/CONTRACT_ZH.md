# failed59＋recovery44 联合保存数据验收合同

## 固定对象与状态

1. 本工具只处理两份已经正常生成且版本固定的 XZ；不启动、恢复或重放科学作业。原失败作业 1a290260670-774e-9c4d 的 failed/exit1 与恢复作业 1a29038a7a0-774e-9d1a 的 succeeded/exit0 分别保留。
2. failed59：XZ 3,961,184 B，SHA256 27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130；解压 ZIP 23,360,175 B，SHA256 ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67；业务 59 件 / 23,352,245 B。
3. recovery44：XZ 3,934,436 B，SHA256 f4fc8690efe32b156747d74d27077a24096507af98c5fc20672622ce1b4d7e5c；解压 ZIP 12,000,600 B，SHA256 d5895d67f845f72511f07213c0343a0f76b0e518e7483afedf325ad34ab1c8b6；业务 44 件 / 11,994,898 B。
4. 两个 namespace 合 103 路径 / 35,347,143 B；恢复目录复制的失败原件仍逐路径计数。两份 normal terminal 是 INPUT 中独立绑定的原始 UTF8，不混进 59 业务文件。
5. INPUT 保存全部两 manifest 原字及 103 个 size/SHA pin、BANK 原字、原 RUN 原字、两 normal terminal 原字和完整 XZ version。嵌入原文为字符串，保留原 JSON 大整数与原序列化；在 Python 中 JSON 整数保持任意精度。

## 纯数据检查

6. 先 NOFOLLOW 打开指定 XZ，要求 regular、nlink=1、固定完整 version；读取前后 fd 的 dev/ino/size/mtime_ns/ctime_ns/mode/nlink 全等，再核完整 SHA。末尾以同 version 再读两 XZ；不声称多文件原子快照或保护任意祖先目录。
7. 每份 XZ 仅允许一个 CRC64 流，decoder memlimit 64 MiB；有界输出到固定 ZIP 长度＋1，要求 eof、无 unused_data、固定 ZIP 完整 SHA。两份解压按顺序处理。
8. ZIP 精确 namespace、无重复路径、无目录/绝对路径/空或点段、无加密/数据描述符、仅 STORED、无 extra/comment、无 ZIP64 前后缀；逐件完整 CRC/size/SHA，最大原件 4 MiB，不将成员写回原科学目录。
9. 两 manifest 的 files/list、自身排除、total_before_manifest，及两 receipt 的 completed_before_receipt/字节/exit/complete 全量一致。失败仍 complete=false，恢复仍 complete=true。
10. 恢复四份 failed_* 原件、原 failed_worker 及五个原推理依赖必须与 failed59 原字相同；这些 .py 仅哈希，不 import/compile/AST/exec。
11. 核原失败的 endpoint-dict ValueError 与没有 decision/retained/dev 文件的真实边界；保 5,472 inverse head、1,216 fresh training head、16 training trees。恢复另核 inverse/training=0 与新增 608 head / 8 dev trees，不抹去原花费。
12. 三份完整 checkpoint 各 3,308,492 B / 827,123 F32 词，逐词 finite/原 [-4,4] 盒、完整 layout 连续覆盖。incumbent 95899…，proposed/retained 677d…；原 115 个 policy 词 460 B 全等。
13. 独立核只有 head2_b 的 64,000 B 区间可变；实际 128 个改词与保存 diff 全等。按 exact F32 整数单位 2^-149 重算差平方和；这不施加原协议没有的 R8。
14. 核 64 个完整原菜单对、level0、同 bin、不重叠、整数 residual 的全部 16,000 项及 15 个 bin 零和。不得把未完整结果补零。
15. 三 cohort 共 24 棵树 / 24 bundle / 1,824 个完整 payload；每树 76 offsets 连续、段长度 ≤32,768 B、逐段 SHA 及整 bundle SHA；总原媒体 21,818,270 B。
16. 每树 9 个保存 policy F32/合法菜单重新整数化为 16 counts，核全部 73 canonical leaves、机会分支、STOP/FAIL、每 context 1024 / 每 cohort 8192 法则。不是新的 actor forward，也不声称 NN 在别的信息集可达。
17. 保存有理质量重新组成每条叶 payoff/费用/RNE Q32、完整 strict interval_input 原字、uniform 584 路径均值及 own-law 均值。完整媒体原字验证不等于重新 codec 评分；target 媒体正文不在此检查输入中。
18. 以原 RUN 已预声明 32 floors 核 baseline 精确等值、candidate 自身 law 的 32 差与 conjunction。旧 strict-all-B 从保存 uniform 内容重构，保持本次 false；不将其改为接受条件。
19. CE 端点仍为 numerator/denominator 对象；只作精确有理差/宽度及既有 2^-32 判别，不再算 exp/log 或验证区间引擎内部。
20. 直接核训练 old/new 的保存 h/p/menu/counts、分支和叶 law；456 个非音频 payload 原字不变。152 个音频固定 WAV 中的全部 2,432,000 个 PCM 差必须等于保存 residual，15 个整数 bin 和保持。不导入 codec、不重算目标 SSE。
21. method.passed 仍明确是已保存的目标评分证据；本工具独立核其 interval-width 加法与 conjunction，不能把未重算 target-SSE 的内容标成新独立评分。
22. 重建原 functional JSON 的完整 checkpoint/model/codec/tree-route 身份及末 LF 哈希；COMMIT 时 retained 全字等于 proposed。两状态、实际 source/input、receiver 与 saved verification 均分别绑定。
23. 新 dev 完整 8 树及其 interval_input/content 均核；原 dev 的 interval 内嵌对象按原序列化重建并对原 role pin。旧 dev 树正文外置，不虚构已包含于这两归档。
24. 判决后 dev 顺序根据冻结源和保存 flags 描述，不冒称重新观察了旧时钟。开发差的四个区间端点只作保存有理差，负结果保留；不作独立最终测试声明。

## 正常执行与资源

25. ROOT 先用正常工具创建空父目录 /home/qian-qi/HeptaRuntimeTasks/ndu-inverse59-recovery44-data-audit-20261218-v1；程序只创建此前不存在的 output_01。已有 output_01 直接拒绝，不覆盖旧结果。
26. normal PROCESS：desktop，/usr/bin/python3.12 -I -S -B -u，固定源码 SHA 参数；120 秒 / MemoryMax 268,435,456 B / CPUQuota100 / nice15；stdin 原字 128,248 B，cap262,144 B。
27. 内部 work100 秒、alarm110 秒、CPU100/101 秒、AS256 MiB、NOFILE64、CORE0、每输出 FSIZE1 MiB；实际能否在限额内完成仍待一次正常观测，静态不预填 RSS/时长。
28. 两固定 XZ 每份前后各一次读，总 XZ I/O 15,791,240 B；source 45,942 B 另计。输入/原归档只读，无网络/子进程。
29. 独立新输出只有 REPORT.json ≤1,048,576 B、FINAL.json ≤65,536 B，合 ≤1,114,112 B，create-only/flush/fsync。成功 exit0，数据谓词失败 exit2；若输出/信号阶段中止，只保实际已写 prefix 与正常终态，不能声称完整报告必达。
30. CREATE 使用本轮工具声明的 data_base64、expected_version="absent"；源码 base64 解码逐字核同。PROCESS stdin 字符串与 INPUT 原字全同。作者不派发 H、不触 CI/ref。
31. 成功表示这些固定保存数据满足本合同，不授 owner/deployment 权限，不认证远端来源真实性、自然总体质量或一般模型能力。

## 复用与审阅边界

32. 基线为已审/已实际执行的 memory101 checker d5d016abca83211a3539ea6706f053c6a69251c9；check/JSON/Fraction/NOFOLLOW/计数/叶 law/floor 共 14 个原定义逐字不变。
33. 精确差分为 3 处 doc/CONFIG/OUTPUT 字面替换和 1 处旧 audit/main 后缀替换，正反恢复完整原字。新增两归档、恢复字段及实际 PCM/权重检查；不把旧实际 PASS 沿用为本包通过。
34. 原失败 59 与恢复 44 的完整传输分别完成；本 checker 仍仅准备，任何后续实际结论必须附正常 job、完整 REPORT/FINAL 与退出状态。
