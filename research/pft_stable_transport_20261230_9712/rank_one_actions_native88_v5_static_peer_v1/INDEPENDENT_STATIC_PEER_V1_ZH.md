# Native88 Actions V5 环境供应独立静态审阅

## 结论

V5 的 worker 根 METADATA 修订和 owner 新门静态通过；未发现新的必须修正项。随后 interval 指出 bundled pip 的 installed-metadata 路径仍使用旧的全 suffix 唯一性规则，Root 批准在同一尚未发布的 V5 命名空间作局部一致修复。本审阅已只修改 actions_metadata.py，并保存旧原件、精确差分和新全文。

修后的源码没有剩余静态阻断。SOURCE_FREEZE_ACTIONS_V5.json、admission、owner、worker 和 workflow 按 Root 指令保持原字节，必须由 Root 统一刷新 metadata 新 SHA 后才能发布。不能把尚待刷新的 freeze 称为本次修后全包已经通过。

本轮没有候选 import、编译、控制执行、下载、安装、模型、H 调用或 ref 更新。静态结论不保证未达到的官方 tar、剩余 wheel、安装和科学路径一定在原预算内成功。

## 1. 来源和读取覆盖

本地来源：/workspace/scratch/9712401570d1/rank_one_actions_native88_v5。完整身份见 SOURCE_BINDINGS_V1.json。

全文读取 env_supply_worker.py（41,418 B，847 行）、两份 V4_TO_V5 diff、工作流及来源绑定；读取 owner 的新准入门、阶段启动与终态观察、worker 回执核验、A/B、安装和原科学调用相关段。追加全文读取原 actions_metadata.py（10,969 B），仅对其 bootstrap selector 作授权修订。没有把这些定点工作写成重审原 16 科学源或整个旧 owner 生命周期。

两份初始 diff 均从保留的 V4 原源逐 hunk 纯文本重建，结果与 V5 原字节一致。worker 为 5 hunk（+54/-6），owner 为 6 hunk（+7/-6）。本次 metadata 补丁为单 hunk（+10/-2），修后全文等于原文的一次精确块替换；没有加入 import、运行入口或控制。

初次比较 V4/V5 freeze 的 24 项，只有 worker/owner 两项变化；其余 22 项及全部 16 科学文件身份相同。初次 V5 本地 24 项实际字节全部匹配 freeze。后续 metadata 单文件修订故意没有擅自更新该 freeze。

原锁仍为 69,357 B / SHA256 49a7279c9cfd8158008eee9587c2f02f15302126257685ed25cc2e269fb19059，52 对象 / 335,617,260 B 没有改变。

## 2. V4 实际失败事实

只读取并解析 V4 main/logs/B.stdout（92,104 B，SHA256 eceebc5275a4ae92f73308fcd1eec8525a39af2119e3ddeb7cc688a335c6df1f）和空 B.stderr，没有打开 PRIVATE_DOWNLOAD_CONFIG。

原回执 completed=false；verify 阶段 SupplyFailure / WHEEL_METADATA_ROSTER。12 requirement 控制和 12 tag 控制已过；wheel_checks 共 29 条，前 28 条 validated，第 29 条 setuptools 80.9.0 是未通过的失败前缀。没有把它写成 39 wheels 完成、安装完成或模型执行。

large_file_content_executed=true 的明确范围是 hash 固定的 packaging 25.0 requirement/tag parser，不能解释成模型或 CPython source build。bundled pip 的旧 selector 这次只是预先静态发现，原实际 V4 尚未到达该路径；没有编造第二个已发生的失败。

## 3. Worker 根 metadata 选择与原门

worker 551–564 行先收集所有 .dist-info/METADATA suffix，最多 256 项；根必须恰有一个 slash，且 dist-info 前缀非空。根加 nested vendor 允许，零根/双根/空 distribution 名拒绝，所选根要求 0<size≤1 MiB。完整 suffix、根名单、nested 数量先记录。

真实调用前已经完成 ZIP 全成员路径、类型、压缩、大小与 duplicate 门。selector 没有替代它们，嵌套 vendor metadata 作为原 payload 保留，不当成另一个安装 distribution。

以下门逐字保留：METADATA parse defects、规范化 Name、精确 Version、精确 Requires-Python；Requires-Dist 两边原文保存后由固定 packaging 25.0 Requirement Counter 比较，含 multiplicity、marker、specifier 和 extras。没有调用 marker evaluation 来删依赖。WHEEL 来自同一所选根目录；完整 WHEEL UTF8/SHA、原始 Tag 和 filename Tag 在相等门之前记录；有界展开后比较全部 tag 集合。validated 只在上述门全过之后赋 true。

8 个新 roster 控制的字面预期正确：单根、根加 nested 两个正例；仅 nested、双根、缺失、仅 WHEEL、超限 metadata、空 dist 名六个拒绝。owner 明确要求整组 passed。本轮没有运行这些控制。

## 4. Bundled pip 单文件修复

actions_metadata.py 原件由 V4 freeze 确认：
10,969 B / SHA256 8c7031ebe2045106d4951c3e245b473bcc01b8c9691b7968ab74f6878bb62a59。

修后：
11,544 B / SHA256 fd4186ac23c6b4ee79fce6e10f4f6d6fb691bd5e8743abb1dc3e47959d99dcfa，
计算 Git blob 5bae330108ac540bd60a178671ab09f6b69e2bf6。

修订仍在原 bootstrap ZIP 的 ≤10,000 members 范围内，局部实现相同的一层根规则：非空 dist 名、唯一根、0<size≤1 MiB。先把全部 suffix 和 root 路径、nested 数量放入 bootstrap_metadata_selection；通过唯一根/大小门后记录 selected_metadata_path，再读取该根。

原 BOOTSTRAP_METADATA 错误分类、msg 对唯一 Name/Version 及 parse defects 的门、Name 必须为 pip、原版本记录和其余所有检查逐字不变。不从 worker 动态 import，不增加新资格或模型调用。完整 diff 1,362 B / SHA256 b88af499d03fea40c416925d5e6aab41056386de1362fc486a5a8f1d82f8c742。

本地 durable 保全目录为 /workspace/scratch/9712401570d1/rank_one_actions_native88_v5_static_peer_v1，保存旧原件、新全文与 diff。owner/worker/freeze/admission/workflow 修补后仍分别匹配修补前 SHA。

## 5. 后续 CPython tar 与安装路径

固定 Python-3.13.18.tar.xz：
23,243,936 B / SHA256 abb0102e6d4ae027509bcb82327d9dd85515b44a3ba8ad538cfc5e9847029f68。

B 在处理前后分别 hash 全部 52 对象，并再次校验 packaging parser wheel。第一遍 tar 只接受固定 Python-3.13.18 顶层下的安全相对路径、唯一成员、普通文件或目录；拒绝链接/特殊类型/setuid/setgid，限制 20,000 成员和声明总量 512 MiB。全第一遍扫描成功才记录 tar_scan.complete。

第二遍按固定名单复核 path/size/directory 属性；source 目录 create-only，父路径只能为真实目录，文件 O_EXCL/O_NOFOLLOW。每个文件以 64 KiB 块读取、完整写入并 hash，检查短读/超长/多余成员/总量，文件 fsync 后记 inventory；完整 manifest 和目录 fsync 成功后才设 inventory_complete。没有调用 extractall，也没有执行/编译 CPython 源码。

Actions 实际解释器来自固定 setup-python；归档用于原锁 source 核验及固定 bundled pip。后续仍是单次 offline/no-index/require-hashes/no-deps/only-binary 安装，再检查 pip check、已安装 metadata、原科学软件/类文件门，然后才允许模型加载。

本轮没有获取 tar 内容，因此没有证明它的实际成员已满足严格门，也没有证明 39 wheels、tar 双遍历与逐文件 fsync 必然能在既定预算内完成。实际超时或内容拒绝必须如实保留；不能提前放宽锁或以静态结论伪装成功。

## 6. B 截止和成本的准确范围

worker 使用同一单调时钟下 bstart+50 的 cooperative deadline，文件块/成员/主要步骤和 completed 前均检查。父 phase 用 bstart+60，在 wait4 前后及磁盘检查后核期限，晚取得的终态不能算预算内成功。

子进程 CPU soft/hard 30/45 秒、AS512 MiB、单文件1 GiB、单 CPU、nice≥15 均未修改。owning cleanup 有独立最多5秒窗口，完整 wait4/cleanup 成本另记。cooperative tick 不抢占普通阻塞 I/O；父监督与 workflow 时限是外层边界。

phase 完成后还会读取/比较 stdout 和 WORKER_VERIFY.json（各≤1 MiB），属于 owner 后续 I/O。不能把“60秒内观察子进程终态”写成“包含所有父回读、fsync 和保全的整个阶段硬≤60秒”。worker 的 compute_cutoff 早于最终 JSON/file/stdout，owning wait4 覆盖全 worker。

8 个新增控制在原 B 进程内，不增加下载对象、安装次数、worker 数或模型调用。A/B/安装/setup 成本与原科学600秒窗分开，仍是一次新 namespace/run_attempt=1、固定 Actions pins、无科学自动重试。

## 7. 最终范围

修后源码可由 Root 完成统一 freeze/admission 刷新并独占正式准入。需要真实终态确认的仍是全部39 wheels、tar/安装、精确软件门和实际88 forward；本报告没有预写这些成功。

旧失败记录、旧锁及16科学源保持不变。此次零 candidate import/compile/control，零供应、安装、模型、H、ref 修改。唯一候选源码写入是 Root 明确授权的 V5 actions_metadata.py 局部选择修正。
