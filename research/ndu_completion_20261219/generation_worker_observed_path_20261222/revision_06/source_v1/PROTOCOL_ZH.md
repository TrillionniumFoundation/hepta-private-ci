# Worker 联合 v6：原 17 项与 audio 23 项

## 1. 范围与已发生失败

本包仅交付可审查源码、精确补丁、固定物化表和一次 H 请求模板。作者没有执行 H、Cargo、rustc、模型、AD、AST 或候选 Python，也没有写宿主或 Git ref。实际准入与执行由 Root 完成。
v6 保留原 17 项的名称、判断、默认 Cargo features、完整 lockfile、真实 worker-host crate、四个借用反例及三项 memory 测试。
另加已冻结的 audio 23 项，用同一次 worker-host 编译产生的真实 lib-test；不另建 target、Owner 或第二套调度。有限 driver/mailbox 测试不等于物理音频模型或 decoder 已完成，也不证明完整策略律或 HIA whole-affine。
v1–v5 原根及结果均只读保留。v5 H 1a2ac9afafe-d253-255a5 真实 exit 1，framework 已完成 6 项；第二个 Cargo 在 absolute_deadline 结束，returncode -9、wait/ECHILD 成立，但 process_group_absent=false。
v5 caller 因当时 deadline 未读回 receipt，其 receipt 字段保持 null；后继另读原 manifest 指向的完整真实 receipt/两流，不回填旧 RESULT。
v5 最后完整磁盘样本为 8,407,155,551 B；旧根各值见 SOURCE_BINDINGS。第 40 次扫描期间到 deadline，最终第 41 次扫描完整。没有旧 scan duration 字段，不推算为已有观测。

## 2. 唯一新根、原依赖与七区间

新根是 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6。
source_v1 为固定源码，transport_v1/BUILD_AUTH.json 为 Root 按模板填本 freeze SHA 后创建的独立实际授权。
dependency_run_v1/cargo_home、checkout_v1、target_v1、validation_run_v1 均为该新根的 create-only 位置。不会覆盖或清理旧 v1–v5 target。
仍从已实际完成的 2,268 件、343,508,292 B 缓存做独立只读稳定复制；384 MiB 复制帽、原 checksum/锁文件与链接规则不改。新增 GET=0。
实际旧构建父树 10,453 件先整树核验，再应用原 wrapper/profile/memory 和 audio 七件：lib 三行附件、六个原不存在路径。最终精确树 10,460 件、110,331,776 B。
七根是旧原始 assets、五个失败根 v1–v5、新 v6。每次完整扫描覆盖全部七根，按路径累计 regular size；没有删除历史根以换取余量。
新有限磁盘合同为 aggregate 20 GiB、新 v6 12 GiB，构建前可用空间至少 12 GiB。旧 assets 2 GiB 帽、每保留/新根 30,000 目录和 100,000 文件项帽保持。
历史基数加 12 GiB 为 21,292,057,439 B，比 20 GiB 少 182,779,041 B；这是使用已观测基数的算术余量，不能证明未来磁盘占用或编译能完成。
磁盘门是完整但非原子采样，不能宣称连续硬配额。各保留根的字节、项数、目录数、metadata digest 在本次首末逐次一致，变化即拒绝。

## 3. 完成时钟与进程观察

只更改已有 owned_command 的磁盘调用接线与计量；原消费 stdout/stderr、wait、kill、ECHILD、EOF、失败/收尾代码保持。完整 literal delta 六 hunks，47 加 / 8 删。
共享 meter 记录最近一次完整样本的完成时刻及来源。下一次命令中的采样，从该完成时刻经过至少 10 秒才开始；不再用扫描开始前的时刻形成连续重扫。
每次回调收到本条命令的真实 deadline。meter 逐目录/文件检查它，未完成样本计尝试与耗时、保留部分记录，不能更新 last_completed。
每份命令 receipt 单列本命令 attempted/returned/accepted、新样本耗时、最后一次返回和最小完成间隔；如果没有新返回样本，本命令 peak 为 null。共享的最近完整样本时间、来源、值另列。
准入、依赖复制后、编译后、audio 前、close 和最终输出仍有显式完整边界扫描；这些不是伪造的本命令新峰值。
原只读进程观察算法保留，before_copy 与 before_compile 各做一次有界当前观察；精确关联五个旧 unit 和五个失败根，包括 v5。
可见枚举中的 cgroup 必须可读、有效；发现相关 unit 或旧根 cwd 即拒绝。匹配 UID 的 cwd PermissionError 记录 unknown/coverage incomplete，不提权、不读 env/cmdline、不杀进程。
两个非原子当前观察与稳定只读快照不是无写者证明；cwd 不在旧根也不能排除持有其 FD。历史 group_absent=false 永不由新观察或 H 终态改成 true。

## 4. 独立真实 cadence 六例的消费

原 cadence 源 freeze 为 632 B / c7168ea2fb2fd0f5ae2516bfe67aed7b3c8ba95aa1db3ae804f14159f51ecd3c；候选 Owner 与 v6 字节相同。
Root 提供实际 H 1a2acbc3fd8-d253-25a99、digest eb7135747cdd0695a901d039068fc6931f7925cf2d856f7b1e376cf7a9ebe51e，exit 0 与完整持久终态/双 EOF。
RESULT 18,975 B / 3f2f5bd5762fe9134bae704284d331bd914ae27bc6b7e1f3d485addc1c9dc86b；OUTPUT_MANIFEST 6,281 B / 7a7b1577ca26ad7f0452cc06207a84df79aaff37b14c964a43e138f985598f1c。
作者使用 Root 给出的准确实际 pins，不冒称作者已完整读取这些实际输出。v6 准入和收尾各读取全部 35 个 manifest 成员、每个真实 receipt、source/Python 等值与 6 案例/5 child starts/3 正常 returns。
D01 原时钟与 D05 截止失败是指定反例，D06 在 Popen 前拒绝，其 group_absent=false 保持；D04 零新采样 peak=null。它们不能代替 v6 Cargo 或 40 测通过。

## 5. 一次请求与精确测试集

Root 只派一个 /usr/bin/python3.14 -I -S -B source_v1/run_stage.py FREEZE_SHA build ACTUAL_AUTH_SHA。
H 为 1,800 秒、4 GiB、CPU 200%；源内工作 1,680 秒、含 stdout 后最终门 1,760 秒。时间均为上限，不等待耗尽。
两个 Cargo 共用实际开始后 1,500 秒并受工作 deadline 限制；原 17 项不改语义。随后借用各 30 秒，worker runtime/memory 各 60 秒；audio list 10 秒、run 30 秒，仍受剩余工作时间。
十条命令固定为 profile 1、worker compile 1、borrow 4、runtime 1、memory 1、audio list/run 2。任何失败都保存原 command 证据、已观察的分组与 not_run，不重试、不续第二 H。
audio list 要求恰好 23 个完整测试名及 list 摘要；run 要求同 23 名和零 fail/ignored，选取同一 lib-test 的完整 executable pin。integration artifact 不能替代 lib-test。
原两条 profile.test=false rlib 门和独立 profile.test=true lib-test 来源门保留；末端再次核各实际二进制全 SHA。
结果分组 original17 与 audio23，各保留 expected 和 observed passed；不能只据 stdout 总 passed 宣称完整闭合。
两条 audio 命令完整新增 10 件 Owner 文件：各 argv、stdin、receipt、stdout、stderr。上游 TEST_PLAN 的 6 件仅指两 receipt 加四流，v6 不遗漏另外四件。
完整固定 40 名称与原手写 memory 内层边界在 FIXED_CASE_PLAN.json；不在本次执行 proc6、finish5、copy3 或 receipt8。

## 6. 有界 IO 与完整性

运行时固定 55 payload 加 SOURCE_FREEZE 共 56 件。bootstrap 还读原独立 Owner 7723 B，合计 57 次；原 4 MiB / 64 次门保持。
当前源码/外部依赖首末身份包括 44 个固定外部文件与 freeze 本身，共 100 个身份。外部新项明确包含 v5 失败原件及 cadence 源和两元数据；其余 cadence 成员通过完整 manifest 再核。
原通用读 8 GiB / 200,000 次、Python 写 1 GiB、metadata 累计 8 MiB、输出 1 GiB / 256 件门保持。增加真实证据读取和 audio 输出会实际计费；没有证明这些旧帽足以容纳未来编译日志。
完整输出 inventory 的 JSON 总大小与 metadata 写入累计是两个不同门；新 snapshot/receipt 精确 JSON 字节比较修复均保留，不把 tuple/list 当作相同 Python 对象。
所有新拒绝、未知、部分 IO、命令失败与 close 错误保持原首错；最终保存失败也必须非零。实际 H0、40 项、十份完整回执及原件首末全等仍待本 v6 运行。
