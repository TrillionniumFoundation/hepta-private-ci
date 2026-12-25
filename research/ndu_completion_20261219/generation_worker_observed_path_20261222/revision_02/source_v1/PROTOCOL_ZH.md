# Worker-host 独立 v2：固定缓存、三根磁盘、六加八项真实验证

## 本次准入与历史分界
本入口只能由 Root 在完整源码正常 ref 核收后派发一次。旧 v1 保留。
原 v1 实际外层 RESULT.first_error 是 actual_expected_exit；原 compile command.receipt.first_error 是 aggregate_old_assets_plus_new_root_2GiB，returncode=-9。
两者及 historical process_group_absent=false 均原样保留；八项 worker 验证未运行。
原失败 RESULT 3,595,166 B / 9713d92e81c4bc94186132f8a41de343962dc4daf0f965e65a8229481efbbcbc 已由作者在固定 Git ref 完整核读。
现有 dependency H 和完整 2,268 文件输入已成功，但不等于新编译成功。

## 唯一后继树
新根固定 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v2；源码 source_v1、输出 validation_run_v1、checkout_v1、target_v1、dependency_run_v1/cargo_home 全部新建。
原 built v5 的 10,453 文件树仍整树首末验证，只复制到新 checkout。
在副本应用原 observed_path/TEST_ATTACH 两个精确 patch、新 test module 和 Root 已发表的五文件 scalarization patch。
五个实际旧宿主父文件均已完整读回，逐字等于 PATCH_MAP 原父，五目标源码及各段 patch 已逐字重建。
新树仍 10,454 件，合计 110,237,756 B。Cargo.toml、Cargo.lock、默认 feature、编译器和原 owner 不改。
旧 wrapper13 的正文全复用，只有当前接线/资源模块改变；Rust ABI 不复制轨迹，不伪造物理观测。

## 零网络缓存复用
原 RESULT/CACHE_MANIFEST/BUILD_AUTH/source freeze 均按实际完整 pin 读取，固定原成功 H，不改为新路径成功。
从保留 v1/cache 只读复制 2,268 原输入，共 343,508,292 B；每项 read_file 的 limit 取固定 bytes、64 MiB、剩余 384 MiB 三者最小。
原十对 Git pack 硬链接例外仍只认原 pairs 的两名字/相同 inode/完整 SHA；新目的文件实际新写，初始单链接。
新 cache manifest 显式记录 original_dependency_H 和 new_dependency_H=null；它只是当前作业内 copy 的原件。
新 cache 在构建前后各完整读取；原 cache 输入在 copy 与收尾各完整读取。实际 partial IO 留账，原始错误不由 cleanup 覆盖。
没有 GET 分支；run_stage 只接四参数 build 模式。历史 worker_dependencies.py 不进入新执行闭包。

## 当前进程观察
原 owner 没有保存 PID/PGID。不得把 unit not-found 或本次观察改写为原命令已证明 process_group_absent。
当前两次观察分别在 copy 前、首条 Cargo 前，每次最多 10 秒且计入原 540 秒。
枚举可见 /proc 至多 8,192 项/4,096 PID；读各 PID 的 cgroup，只有 UID1000 另读 cwd；不读 env 或 cmdline，不发信号。
精确旧 unit 组件或同 UID 的旧根 cwd 一旦出现就拒绝；权限、编码、格式、容量、身份错误保留为本次失败。
进程自然消失单列计数。两次均是非原子当前关联观察，不是原 PID 身份恢复，不排除不可见/已逃逸关联，也不证明未来不再启动。
Root 必须继续独占旧根；本程序不会更改或清理旧进程。

## 三根磁盘与原时间帽
每次采样完整包含旧 execution_assets_v1、保留的失败 v1 全根和新 v2 全根。
旧 assets 原 2 GiB 门不变；新根单独 6 GiB，三根合计 8 GiB；开始复制前另保留 520 MiB 的 cache/tree/metadata 空额，并要求 8 GiB 可用空间。
保留根 strict 元数据序列在各完整采样必须相等。原路径各 30,000 目录/100,000 项、64 深度、4,096 字节路径门不扩大。
8 GiB 是新有限合同，不是已知足够完成的容量；采样不是原子配额。原失败根不会被删除来制造空额。
内层工作/最终 stdout 后/H 仍为 540/580/600 秒，4 GiB 内存、CPU200。两次 Cargo 合用一个最多 450 秒窗口。
四条 rustc 各最多 10 秒，worker 四路径测试最多 30 秒；全部仍受同一绝对工作截止约束，不顺延等待。

## 固定七命令与十四项
第一条真实 Cargo 在新 checkout/cache/target 中运行 codex-hepta-ndu --lib 的 explicit_profile_，必须恰六个固定名称全部通过。
随后真实 codex-hepta-infer-worker-host/generation_execution --no-run --profile ci-test，保留 --locked --offline、target x86_64、-j2 与全部默认 feature。
四条 rustc 消费当前真实 worker-host/ndu rlib：一个借用正例和三个指定 E0502/E0515/E0594 拒绝，诊断必须指向各原冻结源码第六行。
最后执行当前真实 generation_execution binary 的四条 observed_path_tests，实际名称/数量/退出/原双流/owner ECHILD/group 均按原检查。
七条命令共享原 owner；没有第二套调度、替身 crate、预填 PASS、自动重试或自动采用。
六项 NDU 测试不取代 worker 八项；全部 14 通过才有本次完整通过。部分通过/未运行/首错/清理照实保存。
profile 测试只核已声明标量化/绝对成本上限；模型、AD、physical MAC、decoder completion 和完整 policy law 仍未宣称。

## IO、收尾和完整证据
原有界 Python IO 为总读 8 GiB/200,000 次，总写 1 GiB；metadata 总帽 8 MiB，输出 1 GiB/256 件。
两次 Cargo 各 stdout/stderr 16 MiB，其他五条各 1 MiB；所有原 stream、receipt 和异常保持。
CURRENT /proc 的实际 read/readlink 费用进入同一 IO，并单列完成/消失/失败范围。
finish 函数逐字使用 repository 已实测五例修复：先严格 JSON snapshot，再同序列化字节与对象完整回读；真实 tuple 不再与 JSON list 错比。
已发布 finish 五例只覆盖该函数，不代表本新合并源码或 Cargo 已通过。
最后必须收完整 integer exit0、complete/durable/terminal、双 EOF、无 timeout/cancel、原全 source/tree/compiler/cache 首末、14 项及全部输出。
原核 SOURCE_BINDINGS/ORIGINAL_* 文本中历史资格只作为其原版本记录；本次真实结果尚不存在。

## 作者行为
作者只读固定原件、生成源码及不可变 Git blobs，并逐字回读；0 AST/import/H/Cargo/Native/SMT/模型/GET/宿主写/ref。
