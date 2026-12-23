# Pocket4 配置链接最小元数据事件：原终态与下一步边界

**本事件成功读取了固定 8 个配置引用的元数据，并识别服务 fragment 的链接本体；没有读取配置正文，也没有恢复生产服务。** 原 H job `1a29c27df81-d253-7e98` 为唯一一次启动，原状态为 durable `succeeded / exit 0`，完整 stdout 4996 B、stderr 0 B。此前 A 的 `CONFIG_FILE_COUNT_LIMIT` 和 configrefs 的 `SYMLINK_REFUSED` 均保留为失败，不用本次成功回填。

## 1. 实际观察

观察时间为 **2026-12-22 00:09:49 America/New_York**（原 UTC `2026-12-22T05:09:49.388434+00:00`）。固定引用来自此前 2026-12-21 23:38:46 America/New_York 的已保存 service 配置引用；本次没有调用 systemctl，因此**不是新的服务运行状态快照，也不是多文件原子配置快照**。

| 固定角色 | 本次元数据 | 正文读取 |
|---|---|---:|
| fragment | 符号链接，链接长度 146 B，uid/gid 1000，mode 0777 | 0 B |
| dropin_0 / 50-CPUWeight | 普通文件，146 B，mode 0644 | 0 B |
| dropin_1 / 50-MemoryLow | 普通文件，150 B，mode 0644 | 0 B |
| dropin_2 / paper-hold-rearm | 普通文件，317 B，mode 0600 | 0 B |
| dropin_3 / risk-stop-continuity | 普通文件，28 B，mode 0600 | 0 B |
| dropin_4 / current-main-native | 普通文件，141 B，mode 0600 | 0 B |
| dropin_5 / progress-observer-startup-guard | 普通文件，189 B，mode 0600 | 0 B |
| execution_environment | 普通文件，1162 B，mode 0600 | 0 B |

fragment 的允许词法路径投影为：

```
/home/alex/.local/share/heptatrader/releases/a36fe87cd3cefd638140e1ac4e982e000aec89c4/share/heptatrader/user-systemd/heptatrader-execution.service
```

本次没有打开或 stat 此目标，尚不知道其实际文件大小、是否存在或是否为普通文件。输出仅经过白名单词法检查的服务路径及链接 SHA，未做 `realpath`，没有跟随符号链接。六个 drop-in 合计 971 B，连同环境文件共 2133 B；这只是下一次读取的尺寸依据，不是其内容或有效配置语义已经核实。

## 2. 身份和只读边界

最终源码为 `probe_link.py`，13036 B，SHA-256 `1d47d6c422c2f9d09d5cd51aa479763a00ee39b8f75d8386ef5aa7ac242e3e30`。最终协议为 3370 B，SHA-256 `6cf7cbfef6dafb07ee848ed0282c9ee0f497a66e9218533390e6fab7ad2a0182`；原请求为 21784 B，SHA-256 `296a0a63a344ad1709bc850d719fc173b109012256997b6fb569d917c7f03c64`。根审阅并批准后只机械改变协议状态，源码、固定 8 路径、预算和隐私投影没有变化。

链接本体读取使用已绑定 Linux x86_64 LP64 ABI 的直接 `syscall(267, fd, "", buffer, 4097)`。267 来自 Linux v6.18 原始 syscall 表，原表 15793 B / SHA-256 `ae37c49896f869681c077b14a4722b7ea3909c1906de31a2e273eacdd496102b`；原字与 GitHub 返回一起留存。[官方表](https://github.com/torvalds/linux/blob/v6.18/arch/x86/entry/syscalls/syscall_64.tbl) 是 ABI 出处，不代表 Pocket4 运行的内核版本就是 v6.18。

本次实际计数：61 次路径组件 O_PATH 打开，8 个 endpoint 元数据返回，1 次 readlinkat，4097 B 请求缓冲、146 B 链接本体返回。每个对象持有同一 fd 前后核身份。配置正文、目标打开、proc、HFX、OMS、journal 正文、子进程、systemctl、broker、模型调用、显式生产写入均为 0。未知链接目标不会导出原路径，本次唯一允许目标满足固定服务路径投影条件。

O_PATH/NOFOLLOW 避免隐式跟随，直接 readlinkat 只读链接本体。内核 atime 或缓存更新没有被排除；这是已授权的只读审计边界，不能声称物理状态完全未变。同 fd 身份稳定也不证明历史服务读取过同一字节，更不证明当前 manager 已加载这些磁盘内容。

## 3. 资源、原终态和资格范围

| 项目 | 本次记录 |
|---|---|
| 主机 / UID / CPU affinity / nice | Pocket4 / 1000 / `[0]` / 15 |
| Python | 3.14.4，x86_64 |
| Python CPU 上限 / alarm / H supervisor | 2 s / 4 s / 6 s |
| AS / NOFILE / NPROC / 单文件上限 | 128 MiB / 32 / 1 / 64 KiB |
| 终末输出前 self CPU 快照 | 0.017474 s |
| 终末输出前 guarded wall 快照 | 0.0027065216563642025 s |
| waited-child CPU | 0 s |
| self max RSS | 21320 KiB |
| 原 H 完整输出 | stdout 4996 B，stderr 0 B |

CPU/wall 快照在 TERMINAL 序列化前记录，不能写作完整进程最终消耗。源码在 TERMINAL flush 后还执行 CPU/wall 验收，alarm 保持到尾部；独立 H 原终态 durable exit 0 是最终通过的必要组成。H CPU/memory 请求已保存，**实际 cgroup 没有独立核实**。

独立 HIA 静审结论无源码阻断，审阅 note SHA-256 `194a795efecd2d7f14fd260c5e6a54591eafb8ff25d1857f65bfed40602b1667`。该消息在本次执行之后收到，因此作为交付补充审阅保存，不追称为此前冻结输入或执行前完整审批门。

## 4. 对 catchup 根因定位意味着什么

这次闭合的是“固定引用数与 symlink 本体使安全读取提前拒绝”的调查障碍。它没有读取执行模式、账户匹配、baseline、journal 或其他 INVALID 条件，故不能选择任何具体 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID` 分支，更不能说明服务已经恢复。

下一步应先准备一个独立、受限的**配置投影事件**：显式允许上述 fragment 目标，核其普通文件身份和固定 cap，读取已知六个 drop-in 与环境文件，在 Pocket4 内存中按允许语法只投影 catchup 必需键；账户、凭据、自由文本和未授权路径不导出。它仍只能是 `configured_only`，除非另有真实运行进程或 manager 绑定。生产 journal/HFX 的纯解析 B 需要在配置角色及实际文件身份确定后另行提出，当前不获正文读取权限。

原模型 552 尾部的 CPU/NOOP FAILED、原训练/历史审计集合界限均不改变。其他线程已封存的 WATCH226 属于独立 evaluation-only 证据；本次不能把全项目 future-window 数量写成 0，也不把那 226 行用于选参或拟合。

## 5. 保存与复核

完整档案包含源码草稿与最终原字、全部协议、根批准、原 request/start/status/read、原 stdout/stderr、解析结果、Linux ABI 原表、固定 8 引用 seed、静审及本交付的保存字核验。打包后每个逻辑成员重新读回比对 bytes/SHA。没有新模型运行、配置正文读取或任何额外现场探针。

原失败事件独立保留：`wsp0b80-pocket4-catchup-meta-v1` / H `1a29bf9a45b-d253-7b95`，以及 `wsp0b80-pocket4-configrefs-meta-v1` / H `1a29c0b7367-d253-7ce6`。当前唯一事件的 key 为 `wsp0b80-pocket4-configlink-meta-v1`，禁止换 key 重跑。
