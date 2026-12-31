# pocket4 observer 首次资格：真实编译失败，完整保留

本次唯一资格 `hcsn-observer-qualify-e2830d13-pocket4-20261231-v1` 已由正式过程状态确认 **failed / exit 1**。Job 为 `1a2cd5e16a9-13a23-54be`，输出已完整持久化，未超时、未取消。此前 source-only 准备与版本门通过；失败发生于真正的 Cargo 编译阶段，不将准备成功写成资格成功。

## 失败与范围

冻结运行时基线为 `ee6104c5008e589a57405c9857360b9ac10e8391`，资格源码 SHA256 为 `e2830d13f46628c9afb52d4665767a1aef0097b8718efaac7aeb5f8ab1c5788a`。

`cargo +1.95.0 check --locked --all-targets --no-default-features` 返回 101。锁定的 sha2 0.11 返回类型未实现 LowerHex，生产文件 `jobs_record_observe.rs` 第 161 行的整块摘要格式化触发 E0277。独立源读取另发现测试文件第 65 行含同一表达式；编译尚未到该测试路径。两处都需以逐字节固定两位小写十六进制表示替换，不能据此改动摘要输入或算法。

实际成本为 2 次工具版本进程、1 次 Cargo check，0 次 Clippy、0 次 nextest list、0 次夹具测试。计划中的 18 × 2 项测试尚未执行，不能称为 36 项失败或通过。0 活 JobRecord 读取、0 远程夹具、0 HIA 重放、0 部署。

## 真实资源与回收

总耗时含归档为 260.5338108310243 秒，外层终态已确认。编译进程墙时 259.3860340269748 秒，用户/系统 CPU 为 77.420637 / 10.203575 秒。父进程最大 RSS 为 126536 KiB；累计子进程最大 RSS 为 1845312 KiB，它不是 cgroup 聚合内存峰值。

实际 cgroup memory.max 为 4294967296 字节，cpu.max 为 100000 / 100000，亲和性为 CPU 1。父 AS 软限 256 MiB、硬限 3840 MiB，命令 AS 3840 MiB；1800 秒含归档与 1860 秒外限未超出。初始可用盘空间为 848800571392 字节。三个子进程握手均读回 PDEATHSIG=9，真实终态均已 wait/reap 且组缺席检查通过。922 件源在前后检查的整体摘要一致，没有在失败后修改源。

## 产物身份与公开副本

原 ZIP 为 15580 字节，SHA256 `881c118efa87a91927d617d46c3fb0091da2ccf2ed22b361052cd61109b3e13f`。其 8 个成员已独立检查；原件保存在已授权运行时与用户的个人 Library。仓库为公开仓，因此公开副本仅将运行环境的 home 前缀改为 `$PROVIDER_HOME/`，保留全部日志、科学内容与异常。公开过程状态省略 launch nonce。完整变换、原件及公开副本摘要列在 `PUBLICATION_MANIFEST.json`；两套摘要不可混用。

`COLLECTION_ORIGINAL.json` 与 `TERMINAL_STDOUT_ORIGINAL.jsonl` 是原字节；`VALIDATION.json` 和编译 stderr 是上述路径替换后的公开副本。`OBSERVER_QUALIFICATION_PUBLIC.zip` 集中保存这组公开文件，SHA256 为 `2f4346d8f489abe98e142ee385da6e67c260868f7af725448345c97f699e655c`，不是原 ZIP 的别名。

原失败保持为失败；后继修复必须独立冻结源、输入清单与新请求，不能复用此 key 或补写此结果。原 HIA source-registration UNKNOWN 与旧 Colab UNKNOWN 仍保持各自身份，本次资格失败不改变它们的状态。
