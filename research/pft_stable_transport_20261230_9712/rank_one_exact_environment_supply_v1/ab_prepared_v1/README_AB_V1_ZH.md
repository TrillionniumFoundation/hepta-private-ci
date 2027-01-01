# 固定环境 A/B 实际入口（SOURCE_ONLY）

原 science16、软件锁、类文件 SHA、52个供应对象及总335617260B保持不变。计划 tree e15ff8741612a506871abf11fdaa64099720fc60 的 A/B 已落实成 owning parent + 单个标准库 worker；C/D尚不在此入口。

A先取原 Transformers5.24.1 wheel并立即核三个原类文件 SHA，失败就停止；通过后继续其余文件。文件先写 create-only .part，完整长度/SHA/fsync通过后用无覆盖 hardlink + unlink 发布。HTTP最多56次open（52个对象获取+4次原模型重定向），不重试、不续传、不写signed query。

B必须消费同源已完成 A 的完整 owner/manifest。全部52件先/后各完整hash；39wheel静态元数据/路径/tag/依赖检查；完整CPython tar安全扫描后在新source目录复制原内容。原12科学资产仍opaque，不开NPZ/safetensors、不导入模型。三个类文件CRC/SHA再核。成功只是静态供给，不是build/install/alias/model通过。

owner全源前后核，唯一 Popen -I -B -S、1CPU/nice15、AS512MiB，A CPU60/90、B30/45；正常截止从owner首个monotonic观察算585/50秒，预留原5秒cleanup与finalize，正面整阶段须在600/60秒内；H最后守卫610/70秒包含阻塞收尾，不把迟到终态转成成功。原cleanup5292B/SHA68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2逐字复用。Popen无返回handle时cost明确null/UNKNOWN，不声称0工作。

stdout/stderr每流4MiB写入前cap；完整JSON、partial日志、source hashes、intent、wait4、EOF/fsync均保留。不可避免的文件/管道/进程终止可能阻止final receipt，须联合H终态判读，不从一个completed字段独立宣称成功。

任务树4GiB是每秒监测停止阈值，不是硬quota；活跃 .part 的正常消失被计数，最终在child terminal后再扫描。tar≤512MiB/20000成员，wheel声明展开合计≤2GiB/100000成员。SOURCE_EXTRACT_MANIFEST最多8MiB，保留每个原文件hash/类型，另于1MiB简洁receipt。下载及source文件内容保持原字节，执行权限仅在任务树复制为owner可执行。

仅做UTF8/hash及三源AST解析，0执行这些模块/函数、0下载、0安装、0科学或旧资格。请求模板只替换两个已声明路径常量；Root审后唯一准入，source staging须create-only并核bytes/SHA/version。B只能在A真实完整正面终态后启动。供应不会修改系统Python、SDK/cloud owner/profile，未来模型另需新的已审运输入口。
