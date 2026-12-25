# Worker-host v5：完整回执字节修正与六根有界重跑

## 原失败与唯一执行语义修正

保留 v1/v2/v3/v4 源码、失败原件和已成功的 2268 缓存；只建立独立 v5 副本。
v4 H 1a2ac7d69b3-d253-25131 完整退出 1，首错 returned_and_persisted_command_same。
原六项 NDU explicit_profile_ 已实际全部通过，但框架 passed_cases=0、profile=incomplete；
worker 编译、四 borrow、四 runtime、三 memory 未执行，不能把六项原生通过记为整轮成功。
原 RESULT 3969682 B / 2f0fe412…、938 B manifest、5536 B receipt 与两路流全部保留。
唯一原 command returncode=0、wait/ECHILD/process_group_absent/双 EOF 均真；历史 v1 的 false 不改。
v2 准入失败与 v3 原 positive owner fixture 的 5 pass/1 fail 继续单独读取，不追改。

原 WorkerDisk 的 license stat 为 tuple，原 write_json 将它编码为 JSON array；
成功返回的原 Python report 与 JSON 解析对象直接比较因此失败。v5 只改 worker_checks 一 hunk：
按原 sort_keys=True、separators=(",",":")、默认 ASCII 与末尾换行重建完整 UTF-8 字节，
显式 allow_nan=False，先核原 1 MiB 单回执帽，再与 receipt_raw 逐字相等；原 stdout 仍逐字相等。
所有字段均受约束，不能忽略计量字段，也不能用“JSON 语义相等”接受追加空白。
原非零退出分支、双流/close/ECHILD/进程组门和 owner/writer 均不改。
独立八个真实 owned-child 反例源码已冻结，尚无实际通过预填；不是 mock 或旧资格继承。

## 六根磁盘与固定只读输入

新根 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v5；
source/checkout/cache/target/transport/output 均 create-only，不删除、复用写入或覆盖旧根。
meter 同计 original execution_assets_v1、retained_failed_v1/v2/v3/v4、new_v5。
旧 assets 2 GiB、新根 6 GiB、六根总 8 GiB、copy 前 520 MiB 预留、至少 8 GiB 自由空间不变。
四个保留根严格元数据前后相等；按路径大小采样，不是原子 OS quota，也不保证预算必够。
闭合缓存 2268 件 / 343508292 B、384 MiB copy 帽、原 remaining 修复和两次 cache 读不变。
零 GET/安装；完整 10453 父树和原 10454 件 / 110242454 B 候选树、Cargo.lock/default features 不变。
原 wrapper、全部 Rust 源、三 memory 测试、已修正 positive fixture 与 17 项计划逐字复用 v4。
新 v4 语义读取每遍 3979771 B；external identity 六件每遍 3990179 B；
两类首末总额 15939900 B 计入原 8 GiB 读取帽，不把旧读取当免费。
manifest 中 PATCHED_TREE_MANIFEST 的原 pin 保留，不为这一修订额外重读该 1781271 B 内容。

## 进程与费用边界

既有算法仅加入第四个精确 unit 及 v4 根常量，仍只在 copy 前和 Cargo 前各一次观察。
每次 10 秒、4096 PID、8192 目录项、16384 B cgroup、8192 B cwd、64 unknown 上限均不变。
相关 unit 命中、可读 cwd 命中旧根或相关身份未决仍拒绝；
无关同 UID cwd PermissionError 保持 unknown 与 cwd_coverage_complete=false。
不提权、不读取 env/cmdline、不 kill；当前非原子观察不证明无持 FD 写者。
固定内容逐文件身份与首末快照继续作为复制合同。历史 proc6/finish5/copy3 不重跑、不升级范围。
所有未返回、未运行、部分费用、原首错和 cleanup 错均保存；原 finish 严格 JSON snapshot 修复逐字保留。

## 同一八命令与十七项

1. 原 codex-hepta-ndu --lib 六项 explicit_profile_ 必须本次全部实际通过。
2. Cargo --no-run 同时产真实 worker-host integration 与 lib-test，并分别核 manifest、src、kind、profile.test、owned executable 与两非 test rlib。
3–6. 四个真实 rustc 借用检查，原 0/E0502/E0515/E0594 及固定诊断位置。
7. 原 integration binary 的四个 observed_path_tests。
8. 原独立 worker lib-test binary 的三项 ordinary_ memory 测试。
不是零过滤运行，不用 integration 代替 lib-test，不把六内部迭代重算为六案例。
仅验证固定 Rust owner/借用/driver 报告内存，不宣称 physical MAC、decoder、神经后端或完整 policy law。

## 原有限合同

H 600 秒 / 4 GiB / CPU 200；工作 540、最终及 stdout 后 580；两条 Cargo 共享 450 秒。
四 borrow 各 10 秒、runtime 30、memory 30 均受同绝对剩余时间限制，无自动重试或等待满额。
45 payload + freeze 共 46 件；bootstrap 4 MiB / 64 调用；Python 读 8 GiB / 200000 次、写 1 GiB。
累计 metadata 8 MiB、输出 256 件 / 1 GiB；两 Cargo 各路 16 MiB、其余六命令各路 1 MiB。
Root 填新 freeze 与 AUTH 的实际 SHA 后唯一派发；新 H/Cargo/tests 仍为 null。
作者仅源码/JSON/literal 差分、不可变 blob 与全文回读，0 AST/import/Cargo/H/Native/模型/host/ref。
