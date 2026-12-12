# 删除死诊断候选：一次真实 Linux 重放

## 已观察到的结论

候选完整重建了与原版完全相同的 child，70 个张量的 keys、dtype、shape 和 C-order bytes 均通过比较，仍是 803975 个权重中的 257 个值发生变化。实际 canonical child SHA 为 `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`，实际 raw delta NPZ SHA 也与原版相同：`8057047b4015f31fd76ebc03411d0e5f8e0bac37ed747bdfe63354329fc3c005`。

**本次没有观察到时间优势。** 相同 driver 的真实 `update_s` 从原版 128.0504143126309 秒增加到候选 151.1566130979918 秒，增加 23.106198785360903 秒；原版/候选比为 0.8471373609675839。该负结果永久保留，不因后续交错计时被替换。

这一次不重新读取完整测试集。原版对公开已发表测试的实测为新命令 0/2568 → 2563/2568、旧命令 996/1000 → 996/1000；候选相同完整参数和同 forward 支持继承同一确定性模型的已有结论，但不能将其计作新增独立测试观测，更没有新增 Hepta holdout。

## 科学执行身份

唯一候选 durable job：`1a25a7e100c-e37d-2290b`。request digest 为 `3fe530d3abe8e8d5e22d40e75da46692f3440a6e64d1605acc3eee2803113c75`。已读取 authoritative 终态 `succeeded`，exit 0、无 timeout、无取消、无自动重试，stdout/stderr 均完整持久化且未截断。

冻结候选程序 SHA 为 `c9ac84fd786e8ffeb9c8ff973a2f4c0f00642ffe6947dc6929a46e066496f1a8`；冻结 launcher SHA 为 `05a1f0e88ed701ea322b05c5bd7ef6d71b62a56817baf671bd918869f1314478`；source/input pins SHA 为 `24f736cc2d135ec89bb12a358abd4f10e52e2f3c508397a4799e43c824d777f5`。launcher 从每个 blob 都核对过的独立源码副本导入 WeightCode，严格核验原始 Update.record 的所有非程序输入 byte hash，逐张量比较实际原版 delta 重建 child，最后再次检查源与输入未改变。

外部 telemetry wrapper SHA 为 `1ab63d96d50ba92a133bb8a08976d1cd48d0448d499921c264cc4ca8f1835187`；它按冻结 argv 调用一次 launcher，只增加外部资源和耗时回执。外层没有修改数值、程序时限或 runner。

正式执行前的独立文件预检 job 为 `1a25a7ba08f-e37d-228d9`，exit 0，0.8598445779643953 秒，0 模型调用。它与科学执行分目录，不当作第二次科学尝试。科学输出位于 desktop 的 `weightcode-scan-reproduction-0910/candidate_v1_once_001/`。

## 范围一致和范围不同的成本

| 指标 | 原版一次重放 | 候选一次重放 | 解释 |
|---|---:|---:|---|
| driver 真实 update_s | 128.050414313 s | 151.156613098 s | 相同定义；本次候选更慢 |
| 程序进程 wall | 128.288 s | 151.373 s | 同一 sandbox runner 范围 |
| 完整 CLI/launcher wall | 179.368075830 s | 160.335331701 s | 原版包括完整测试重建/读取；候选不包括，不能求速度比 |
| 外层完整 cgroup CPU | 489.443779 CPU s | 352.844503 CPU s | 两者包含的评估工作不同，不能据此声称编辑程序节省 CPU |
| RUSAGE_CHILDREN 观测 | 148.981902 CPU s | 6.185138 CPU s | 没有覆盖全部后代；与 cgroup 分开保留，不相加 |
| cgroup memory peak | 642846720 B | 565563392 B | 实际峰值，均没有 OOM |

候选 actual cgroup 为 `cpu.max=400000 100000`、`memory.max=8589934592`，nice 10，4 线程，原程序 300 秒预算，外层 1200 秒；与原版限制一致。程序可见 virtual-v1，实际 clock_reads=0；表中 driver update_s 使用预先保留的真实 monotonic，并非虚拟时间。开始 load 为 5.1201/5.9648/7.4541，结束为 12.3208/8.6143/8.2026。该记录说明环境随时间变化，不能从一次观测确定一般速度效果，也不能仅用负载变化解释掉已观察到的负结果。

独立 Torch 环境下载、安装和 import 在候选 authoritative 终态之后才启动。后续已冻结 ABBAABBA 的 8 次交错计时方案将直接括住每次 run_update 的 cgroup CPU 和 wall；那是单独的后续工作，不修改本报告的原始结果。

## 小原件与大归档保管状态

已精确回收的候选原件位于 `candidate/originals/`，包括外层执行计划、外层完成回执、部署预检回执、原始 Update.record、child/parent 逐张量身份、experience 记录、launcher stdout 和程序 out/result.json。`candidate/originals/DOWNLOAD_MANIFEST.json` 列出每份远端原始 byte length、SHA256、版本和相对路径；9 份均已在本地逐字节 hash 核验。

候选的大型完整 CANDIDATE_RESULT.json 仍以远端原件保管；outer 回执指向其 SHA `ab6b0fdb4e4bd6bef7316021ba3f1940037de877e02a3262ad8c407a54b335c6`。完整候选目录仍在该同一 Linux task 路径，没有声称此时已把全部大型原件下载至本地。

原版完整归档在远端为 `WEIGHTCODE_OFFICIAL_COMPLETE.tar.gz`，11073307 字节，SHA256 `c11c0c826335042e9c246a26bec8ef373fe93f16eda33ee55a2c14c9c8a38fa8`，646 个 tar member，645 个索引文件。其固定版本分块传输正在进行，尚不能宣称整包本地回读已经完成。原版的小原件、25 KB raw delta 和 257 个非零 delta 明细已另行完整回收并验证。

本报告不会将远端文件存在与本地完整回读混为一谈，也不会将软件返回的 identity 回执提升为抵御恶意宿主机的硬件证明。
