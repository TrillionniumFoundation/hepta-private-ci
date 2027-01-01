# 完整运行包物化协议（不激活）

此阶段接续已实际通过的离线资格 `453b594430bb5cc1fbea2bab263baae77d84010e`。候选数学/状态机源固定于 `6c0a7d80dd9dc7eb2bf63dc2f84fc27ba5525168`；不重新运行该资格，不调用 SDK 或 provider。

## 固定对象与复制顺序

`PREPARE_PLAN.json` 固定 70 个目标文件：control 的 34 个 Python 成员和 manifest；compute 的 29 个 manifest 成员、manifest 和 bootstrap；scope 的 dispatcher、候选 sidecar、两个候选启动脚本。control 中 29 个、compute 中 24 个成员从原只读发行目录复用；另外成员来自已核对的离线物化树。复制前逐字核对原 manifest 中的全部成员及新清单中的全部输入，随后创建三个独占新目录。已有目标目录即失败，绝不覆盖或自动清理。

每个目标以独占创建写入、fsync、0400 模式保存并完整读回；新目录为 0700。其后核对完整成员集合与所有源、原 manifest、入口、global release-map 和旧 outer dispatcher 的前后身份。源路径不允许符号链接、硬链接或不安全的组/其他写权限；只有已指定 SDK 解释器入口允许解析符号链接，最终普通二进制仍完整哈希，入口与解析目标均前后核对。compute SDK 二进制当前身份在此次首次记录，须由后续安装方案固定，不能冒称此前已审过该二进制。

这里的“immutable”指固定内容、独立只读文件及运行时哈希约束；不声称抵御同 UID 或 root 主动修改。原目录和配置完全不写。两个旧启动脚本另复制到本次结果目录供后续可审回滚使用。

## 执行边界

仅 host `rog`，固定 CPU 2。单 Python 进程；最早安装默认、解阻塞且不延期的 30 秒 ALRM，AS 硬软均 256 MiB，CPU 25/26 秒。外部 `timeout --signal=KILL 35s`，H supervisor 40 秒。固定源、计划和执行参数在启动前发布。三目标父文件系统必须持久、非 tmpfs/ramfs，且各有至少 8 MiB 可用空间。源单件最大 2 MiB、解释器最大 64 MiB。每次文件写尝试、完成、读回和失败前缀分别留存。

科学、候选模块导入、实时 ledger 读取/修改、provider 调用、入口激活均为 0。此代码不会查询原 R14 远端状态。原历史科学效果及计数维持 UNKNOWN/null；新包存在也不构成资源已缺席的证据。

## 后续安装边界

此阶段只生成物理包和身份收据，不写 active sidecar，不替换任何正式入口。两入口 CAS 安装器、锁/回滚假设以及执行计划另作完整源码交审，根节点审定前不激活。旧 global release-map、registry、observation allowlist 与原 dispatcher 保持原字节。
