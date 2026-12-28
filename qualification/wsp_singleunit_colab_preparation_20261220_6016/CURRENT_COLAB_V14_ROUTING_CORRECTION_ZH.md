# 当前 Colab v14 普通私有输入路由修正

2026-12-20 核对到 ROG 当前普通 hepta-compute 包装器实际进入 v14-colab-private-inputs-process-v1。包装器 SHA-256 为 0bef35e8979494b225d2524eb262d3768e8377b33eea10d20bce80c996eedefe；runtime-files.json 为 8f26aac634a488a1072263977e7f4eb0437796c2239f3024b68a4db48b089769。完整版本证据已保全；旧报告依据 v13 所作的 inline-only 判断不代表当前安装版本的能力。

正常 plan/execute/inspect/collect 路径支持显式 --colab-private-inputs-v1：CPU、60 秒子进程墙钟、1–16 个完整私有文件，每文件≤4 MiB、总量≤8 MiB。子进程 CPU soft45/hard46 秒、AS1 GiB、FSIZE4 MiB、NOFILE64、单核 affinity、nice15。这些是单进程限制，不是 cgroup 或整棵进程树的累计配额。

本任务 15 份完整输入共 4,598,436 字节，已恢复并逐个核验。第一次仅解包阶段在 /tmp 遇 Errno122；完整错误、正常退出1和部分文件摘要保留。/tmp 是带 usrquota 的 tmpfs；用户普通 home 磁盘具有可用空间。随后在原用户普通磁盘目录新建隔离任务目录，保持全部科学输入/worker/protocol 字节不变，完整解包15份成功。没有修改配额、认证、路由或现有运行环境。

第一次正常计划因 qiqian 当时存在一个运行环境而拒绝，没有创建科学 job 或 allocation。另一次只读 readiness 发生 SSH 连接丢失，原 key 保留 unknown，后续只读确认其 job 目录缺失、系统与用户 unit 均 not-found，不把它记成已成功评估。之后正常 plan 按当前可用槽位评估，三个 Colab 账号都显示无运行环境；路由选择 qiqian，完整15输入、源程序和进程限制绑定成功。

科学 request_id 为 wsp601614-singleunit-necessary-colab-20261220-v1，计划 digest 为 37da2a7b8437d6eaaf5e91770b00c09cce72e61143c8d9326b13711abef8c208。唯一 execute 控制器请求已经发出；当前回收遇 SSH closed/deadline。此文件的状态是“已计划并发出执行，实际科学终态待原 key 回收”，不主张完成、成功、无调用或获得模型改进。原操作不自动重复；没有本地科学重跑。

旧隐藏表示读回、旧 LP、Theta 的已完成实验也没有为修正资源文档而重新运行。本路由修正是工程事实更新，与算法质量结论分开。
