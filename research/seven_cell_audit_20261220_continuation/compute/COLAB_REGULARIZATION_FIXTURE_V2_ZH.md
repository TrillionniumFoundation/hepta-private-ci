# 正则化 V2 固定夹具的 Colab 包装器

只准备执行一次已发布的固定功能夹具；不运行正式研究种子或 fit/calibration/confirmation。完成源码审阅、发布、私有输入转存和根批准后才允许执行。

## 来源

| 项目 | 固定身份 |
|---|---|
| 科学 source manifest | `5ff6bc1445cecec4b6266d2227d07969570c0996390888c00c748d483a3bc331` |
| 科学发布 commit | `11ff7131961e1ced5de05c59c79c6e90e90f82e1` |
| PROTOCOL SHA256 | `fefd58050329868c3e3154d1f875317bb2a03e06e3de56f457b6dc316bcbad34` |
| 私有 ZIP SHA256 | `3442c72b755fa28d14376d585540bb944470a462a3c3704301522d1520a81f9a` |

新包 487,883 字节、146 条目：141 个冻结源文件、SOURCE_MANIFEST、PROTOCOL、ROOT_FREEZE_CAPTURE、LICENSE、BUNDLE_MANIFEST。所有成员实际回读相同，源与元数据前后未变；位于工作区 `continuation_20261220/compute/regularization_fixture_v2_rebuilt/`。原 ENOSPC 残缺包原样保留：450,560 字节，SHA256 `812aeccc8e5c09d9d0c6ea858ee8cf2bec738eddbf275c5a958c7c08eabb8da8`，读取仍为 BadZipFile；没有覆盖或冒称成功。

## 执行与资源

使用正常 `hepta-runtime` 私有 `private-cpu-process-60-v1`：外部墙钟 60 秒、CPU soft/hard 45/46 秒、地址空间 1 GiB、每文件 4 MiB、NOFILE 64、CORE 0、单 CPU affinity、nice 15。wrapper 只读核验实际限制，不改变 rlimit、优先级、affinity、账户或配额，不另起子进程、exec 重启或自动重试，不声称 cgroup 或跨进程总配额。

同一已受限科学子进程通过标准库 runpy 调用 `run.py --phase fixture --root <新解包根> --source-pin <上述固定pin>`。wrapper 只依赖标准库；NumPy 在来源核验后由冻结科学源导入，不安装依赖、不访问网络。正常 plan 应声明 `--colab-private-inputs-v1`、CPU、timeout 60 和完整私有输入 manifest，保持正常账户身份绑定。

## `-B` 语义

runtime 负责全新科学子进程。wrapper 记录实际 `sys.flags.dont_write_bytecode`，项目导入前设置 `sys.dont_write_bytecode=True`，这是 `-B` 的缓存写入开关；不能据此声称 OS argv 带了 `-B`。冻结研究门检查该属性，未被修改。

单独 `-B` 不禁止读取旧字节码，因此另要求全新解包、无 pycache/pyc/符号链接、源文件集合精确匹配、无预加载项目模块、全源字节和实际导入来源匹配。freshness 由正常 runtime 新子进程及其回执支持，不由单个属性证明。

## 输出与收集

正常 artifact 列表为 `regularization-v2-evidence.tar.gz`、`regularization-v2-report.json`、`regularization-v2-collection.json`、`regularization-v2.stdout`、`regularization-v2.stderr`，加 runtime 生成的 `hepta-input-attestation.json` 和 `hepta-process-resources.json`。证据包包含完整源、fixture、PHASE_RUNS/fixture、日志和逐文件索引，内存构包、逐成员回读并确认不超过既有 4 MiB 后写出。collection 绑定整包 SHA/大小/条目并记录打包后成本。

wrapper 区间从标准库导入后开始，分别截至打包前、collection 写出前；累计 CPU、峰值 RSS 也标明取样点，不冒充完整进程 wall 或包含最后写出/退出开销。既有 runtime 限制仍覆盖整个科学子进程。

成功或失败均终检来源，保留原错误、终检错误及失败前缀；只有原 fixture 和原阶段成功收据一致、无实际阶段失败、来源终检及完整打包通过，collection 才 PASS。夹具明确标识的合成失败收据不混同于真实研究阶段。

硬超时或 provider/runtime 丢失仍可能阻止 finally/collect，缺少完成回执保持未知，不自动重试。wrapper 提供正常可收集工件，不绕过 runtime 查找或账户身份限制，不把脚本成功等同于本地完整回收。
