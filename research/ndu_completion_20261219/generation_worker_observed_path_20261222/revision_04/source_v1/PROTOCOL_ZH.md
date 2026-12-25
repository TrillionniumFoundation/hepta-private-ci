# Worker-host v4：原正例目录修正与五根有界重跑

## 精确增量与历史边界

保留 v1/v2/v3 冻结源码、全部失败和已成功的2268缓存；仅新建 v4 隔离副本。
v3 H 1a2ac571375-d253-24c04 完整退出1：admission/copy完成，首条 NDU Cargo编译成功，
六名原测试原始stdout为5通过/1失败；positive owner fixture对不存在的join("valid")调用open，产生Store(Io(NotFound))。
框架 passed_cases 仍为0，worker编译/四borrow/四runtime/三memory均not_run；不把原五项当新17项通过。
原RESULT3964518B/33fd97d5…与939B OUTPUT_MANIFEST保留；完整失败及单独4809B receipt每次新run前后读取原SHA。
v3的唯一command实际process_group_absent=true、ECHILD/双EOF完整；历史v1的false照旧，v2仍为无子命令的准入失败。

Root已发表101d10a568823fd34f3cff3fba8caf175883d632的测试修正仅+5/−1：
positive例直接用已创建tempdir，并明确mode0700；生产store的“必须已有目录”合同和所有断言不改。
本包完整复用该11994B/f2c55404…owner_tests；PROFILE_OVERLAY对应原built父重新精确形成整段patch，四个其他profile文件逐字同v3。
新树仍10454件，字节从110242354到110242454；完整父SHA/候选SHA/exact_patch及树首末门继续。
原wrapper/borrow/observed_path、两memory候选、编译器、Cargo.toml/lock/default features、owner均不改。

## 五根磁盘与只读来源

新根 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v4；
source/checkout/cache/target/transport/output均为独立create-only新路径，不删除或覆盖旧根。
meter同时计original execution_assets_v1、retained_failed_v1、retained_failed_v2、retained_failed_v3、new_v4。
旧assets2GiB、新根6GiB、五根总8GiB，copy前520MiB预留及开始至少8GiB自由空间均保持。
三保留根各自strict元数据首末相等；按路径文件大小计量，采样非原子OS磁盘配额，也不是证明8GiB必够。
原closed cache2268件343508292B/384MiB复制帽、原remaining修复、两个cache首末读均不变；零GET/安装。
原物理输入/编译器/新旧树/source/authority/真实artifact完整校验继续；新v3失败语义读取三原件每遍3970266B；外部identity另读四原件每遍3979799B，两类首末合计15900130B，均计入原读帽。

## 进程诊断

只把v3精确unit及保留根加入既有UNITS/ROOTS常量，所有扫描/拒绝/unknown逻辑逐字保留。
copy前与首条Cargo前各一次，单次≤10秒并在总540秒内；4096PID/8192目录项/16384B cgroup/8192B cwd/64unknown帽不变。
所有可见PID cgroup必须可读有效且身份稳定；任一精确旧unit仍活动、可读cwd命中任一旧根，或相关身份未决均拒绝。
同UID cwd仅PermissionError记录unknown/cwd_coverage_complete=false；不提权、不读取env/cmdline、不kill、不把unknown当不存在。
这两次非原子观察不证明无持FD写者；安全复制仍以固定只读内容逐文件pin/身份及前后完整快照为条件。
已实际proc6仅为旧helper算法的历史有限回归；本次不重跑，也不把其原whole-source pin当新常量版本已运行。

## 同一八命令与十七项

1. 原codex-hepta-ndu --lib 六个explicit_profile_，必须本次全部真实通过。
2. 同一次Cargo --no-run固定worker-host --test generation_execution与--lib；
   独立核integration/lib-test manifest、src_path、kind、profile.test、唯一owned executable及两非test rlib。
3–6. 同一次rlib上的四条rustc借用检查，保留0/E0502/E0515/E0594和固定诊断位置。
7. 原integration binary四条observed_path_tests。
8. 原真实worker lib-test binary的model_worker::tests::ordinary_三名；
   不以integration artifact或零过滤测试代替，不把六内部迭代重记为六案例。
原worker_checks全文不改，成功需17名/8个完整原owner receipt；未知、部分完成、原错误及stdout/stderr照存。
仅验证固定Rust owner/借用/模型driver报告内存，不宣称physical MAC、decoder完成、神经后端或完整policy law。

## 原有限预算与执行前条件

H600秒/4GiB/CPU200，工作540、最终及stdout后580；两条Cargo共450秒。
四borrow各10秒、runtime30秒、memory30秒均受同绝对剩余时间限制，不等待满额、不超额重试。
45 payload+freeze共46件；bootstrap4MiB/64调用，Python读8GiB/200000次、写1GiB。
累计metadata8MiB、最终output≤256件/1GiB；两Cargo双流各16MiB，其他六命令双流各1MiB。
finish与实际五例修正逐字同v3，不重跑finish5/copy3/proc6，不把旧失败吞掉。Root按真实新freeze填authority后只派一次H。
作者仅做源码/字节读取、JSON和literal差分、不可变blob写入及全文回读；0AST/import/Cargo/H/Native/模型/host/ref。
