# F32 raw sidecar：Rust 1.96.0 隔离 Actions 准备 V1

## 结论与未执行范围

已准备完整可审入口、资源合同、冻结身份和原始候选五份 Rust 源码。当前状态仅 SOURCE_ONLY：没有编译、运行控制、CI 派发、H 调用、模型调用、commit 或 ref 更新。ADMISSION.json 故意为 authorized=false，expected_before 是待 Root 绑定的新父提交；它不能直接通过入口。

生产候选仍是 tree 45840cac9555eecefd63b701d122961713cc67f5 的原字节。真实底座固定为 TrillionniumFoundation/hepta-private-ci@92d7285263766dce888f7d18ec46f4e5f1960fa1。新候选解决原 F32 全词表 201216 B 原始结果不能塞进 65536 B journal 的持久留存问题；这次控制不声称真实 Torch/Pythia backend、驻留 tensor lease/rollback/CAS 或 native producer 已完成。

## 发布位置与最终准入

整个本包写入 research/pft_stable_transport_20261230_9712/f32_raw_sidecar_actions_v1/。另将本包 pft-f32-raw-sidecar-once-v1.yml 的原字节复制到 .github/workflows/pft-f32-raw-sidecar-once-v1.yml。

Root 全文审阅后只需在 ADMISSION.json 设 authorized=true 并绑定一次新 push 的真实 expected_before，再把更新后的 admission SHA 同步到 workflow 中的两处检查/argv，并更新公开 manifest。SOURCE_FREEZE_ACTIONS_V1.json 不包含 admission/workflow，原候选、owner、协议及其 freeze 无需因父提交变化重写。最终工作流只由这一个新 admission 路径的 push 触发，固定研究分支、run_attempt=1、contents:read、无 schedule、无 workflow_dispatch、无凭据持久化。准备过程没有创建 ref，也未授权自行派发。

workflow 的两个 checkout 都固定 actions/checkout@11d5960a326750d5838078e36cf38b85af677262。第一个仅取本包；第二个取固定生产 commit 的 .cargo 与整个 codex-rs，保留原 workspace、全部 path patches/vendor 和原 Cargo.lock。原研究目录与历史大包不会被复制。upload-artifact 固定 ea165f8d65b6e75b540449e92b4886f43607fa02，保留 30 天。

## 原版本和依赖闭包

codex-rs 的完整递归树库存为 13063 entries、11829 blobs、122054873 logical B，未截断；这是路径/身份库存，不冒充所有源码已全文审阅。实际选中 crate 的 manifests、原 workspace、原根和 codex Cargo 配置、toolchain 文件以及 lock 已全文读取并逐字绑定。

Cargo.lock 为 426853 B，blob f63387c35f512f071e74c5e2f45ee4083e477dc3，SHA256 e761f34c0388cfaad6f981e8a77acca463ac788bf435025399019792ed86dbc5。元数据解析有 1544 个 packages、1320 registry 记录和 7 Git package 记录。cargo fetch --locked 覆盖原 workspace 的已锁依赖，不能称只为一个 crate 获取依赖；没有生成缩水 workspace，没有删除原锁依赖。

原 toolchain=1.96.0、edition=2024。官方 release announcement 与 rust-lang/rust 的 1.96.0 tag 已只读核对；tag object 4bbe10842669dda78dfd4968905cf16177be9842 指向 commit ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96。static.rust-lang.org manifest 在准备时的浏览读取不可用，不能据此说版本不存在，也不能提前说实际供应成功。未来一次 rustup 必须取得该确切工具链，实际 rustc -vV 的 release/host/commit 和 cargo -V 全部通过；否则停止，保留失败，不改为 stable。

来源：
- https://blog.rust-lang.org/2026/05/28/Rust-1.96.0/
- https://api.github.com/repos/rust-lang/rust/git/tags/4bbe10842669dda78dfd4968905cf16177be9842
- https://rust-lang.github.io/rustup/concepts/toolchains.html
- https://doc.rust-lang.org/cargo/commands/cargo-fetch.html
- https://rust-lang.github.io/rustup/dev-guide/tips-and-tricks.html

新的 task-owned CARGO_HOME/RUSTUP_HOME/TARGET/TMP 与 runner 旧缓存分开。只调用 runner 已有、先 resolve 并记录完整 SHA/size 的 rustup；没有额外 installer fallback。官方工具链 minimal profile 加原文件指定的 clippy/rustfmt/rust-src，一次命令，无 self-update。RUSTUP_MAX_RETRIES=0 与 CARGO_NET_RETRY=0 已显式设置；rustup 官方文档允许有进度的 resume 不计该重试数，因此本包只承诺一次 owner 命令和总时限，不伪称网络层零重试、零 resume 或已量出完整网络字节。

## 真正调用的范围

先在独占的生产 checkout 核 baseline HEAD、clean status 与 11 个原件身份；再替换两份原 Rust 文件、create-only 增加三份 Rust 文件。每个原件和候选都入留存包。原 baseline 自身与 source-only 候选 tree 不被修改。

一次 cargo test --locked --offline --no-default-features -p codex-hepta-infer-core --lib --no-run --message-format=json --jobs 1 只编译。它可能编译原 lib test bodies，但不执行旧 suite。必须从 Cargo JSON 找到唯一 codex_hepta_infer_core test executable，核并保留完整 binary 后，才以原路径运行一次固定 filter：

durable_control::f32_raw::tests:: --test-threads=1 --nocapture

预期 13 个被选 libtest entries：12 个父测试 passed、1 个仅供拥有者显式启动的 ignored child entry。四个 SIGKILL 子进程属于其中四个父测试，不是新增四个额外父 case。父控制明确在四个持久阶段等待 READY、发一次 SIGKILL、等待原子进程终态、冷打开原 journal/raw；无生产回调、无 UNKNOWN 自动重放。必须保留全部 12 个 CASE_RESULT.json，并与 12 个完整 stdout JSON 逐个相等。

## 有界资源和费用

| 阶段 | 最大调用 | wall | 每进程 CPU soft/hard | AS | 每条 stdout/stderr |
|---|---:|---:|---:|---:|---:|
| 官方工具链供应 | 1 | 300 s | 120/150 s | 2 GiB | 2 MiB |
| 原锁依赖 fetch | 1 | 600 s | 120/150 s | 2 GiB | 2 MiB |
| offline build | 1 | 600 s | 450/480 s | 6 GiB | 8 MiB |
| 固定新 controls | 1 | 40 s | 30/35 s | 512 MiB | 1 MiB |

另六条只读元数据子命令各 wall20 s、CPU10/15 s、AS512 MiB；总 phase cap12。控制子进程继承单 CPU affinity、nice>=15、CORE0、FSIZE1 MiB。其它阶段 per-file cap512 MiB。owner 的 8 GiB hard AS/1800,1830 CPU 上限不阻止子阶段设置上述更低限额；main1730 s、finalize60 s、工作流 owner step31 min、整 job45 min。

运行前要求可用磁盘至少10 GiB。task mutable tree 用原始 logical bytes 轮询，cap8 GiB/400000 entries；这不是内核硬磁盘 quota，固定 baseline checkout 与 Git/action 自身额外成本分列。所有阶段均独立 wait4，保留原始 user/system/RSS/context-switch 字段和拥有者清理记录。RLIMIT_CPU 是每进程门，不写成整个树的内核累计 CPU quota。四个 Rust 内部 crash-child 成本原协议为 null，不能给 test-parent wait4 再加一遍。checkout/upload/网络 CPU/RSS/完整下载 bytes 未独立可见时保持 unknown。

## 失败、UNKNOWN 与完整原始留存

复用已审、原字节 5784 B 的 Linux subreaper/pidfd helper，不依赖 PGID 来判断所有权。每个 phase 只有一个 Popen；前后检查 wait4 期限，cleanup 得到的晚终态不能把失败变成成功。无 handle 时即使以后未见 child 仍保留 UNKNOWN；只记录、清理自有子树，不再次派发。

所有达到的 case raw sidecar、journal、READY、CHILD_INTENT、case JSON、原日志、phase wait4、准备源码、原 lock/config/source 与完整编译 binary 都保留。cases<=16 MiB、binary<=64 MiB、达到的 regular files<=120 MiB；ZIP_STORED<=128 MiB，receipt<=1 MiB。实际 symlink 只在 portable ZIP 的 manifest 中保存精确 link text/mode，不产生可解压的活动绝对链接；hardlink 每个路径保留完整 bytes/inode/nlink。真实原始 fixture tree 另由 artifact 收取，seal 会把其 link 目标字节计入总量。

终态失败也走只读最终 inventory/打包。历史 UNKNOWN 且当前 owned tree 为空时，只允许明确标为 snapshot 的留存，不产生 completed 声明。超限、I/O 失败、来源变化、尚有自有进程、作业取消或平台强杀可能使收取不完整；保留已达到的 .part/日志和错误，不承诺任意环境故障均能最终写 receipt。没有把有限摘要当成未保全 raw 的替代品。

seal_artifact.py 只做末端元数据/字节身份核对，不调用编译器或控制。它把 retained 原件、ZIP、公有 manifest/receipt 与 outer stdout/stderr 合计限制在256 MiB；完整收取门失败时只上传已存在的有界 failure identity，并明确 incomplete。source/lock 前后身份、12父/4终态、所有原件完整性均需实际成立后，才有 completed_passed。

## 后续仍未闭合

本次将首次真实验证 Rust 编译与上述临时文件系统控制；当前不能预写它们已通过。它不建立真实模型 backend、held lease、完整 native head graph、resident tensor rollback 或生产 owner adoption。Q24 旧字段不被解释成 F32；每项 actual 原件都必须与新 F32 版本和原完整 payload 身份绑定。真实 Runtime/Pythia 接线由另一独立任务继续。
