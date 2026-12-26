# 固定 Hepta 提交的一次性隔离获取器

## 目标与状态

本候选只准备获取源码。目标是正常 GitHub connector 已直接确认的 `TrillionniumFoundation/Hepta@efc25976cddc127aca6ec763aea404a723adc7e1`，固定树为 `afcb128d7e718332bf4995105c331b1ed75b969c`。递归树非截断：4,515 blobs、133,077,868 B，无 symlink/submodule。候选尚未执行、AST/compile、fetch、checkout、Hepta/Z3 导入、SMT 或 native 调用。

此前两批正常只读 job 仅在 12 个已观察目录内查找，未识别可用 Git 仓，不证明全宿主不存在。本获取器不继续扫描。来源证据为不可变包 `9ee9583bfacf2dd9dd6b690d342fafed6d41dddc`，不是重建旧 checkout。

## 独立目录与正常认证

固定目标为 `/home/qian-qi/work/ndu-hia-efc259-clean-29c21622-20261225-v1/Hepta`，证据为 `/home/qian-qi/work/ndu-hia-efc259-clean-29c21622-20261225-v1/first_acquisition_v1`。根需先正常物化已发布源码、创建 task parent；repo 和 evidence 两目录必须均不存在。任一存在直接拒绝，禁止删除、换名或重试。脚本只创建新仓对象、FETCH_HEAD 和 detached HEAD，不访问其他仓 remote/ref 或修改既有工作树。

Git executable 来自正常 PATH，实际 realpath/SHA 在准入记录并于结束复核。依次 init、固定完整 SHA 的一次 depth=1 fetch、detach checkout，不获取可变 branch 代替固定 SHA。调用者传入的 source commit 只是来源关联，须由根实际发布/回读，不是程序独立证明 Git 发布成功。

URL 固定为 `https://github.com/TrillionniumFoundation/Hepta.git`。不禁止正常系统 credential helper，不读取/输出/搬运 credential 配置或 token；保留正常配置，让 Git 按既有协议使用 helper。设置 GIT_TERMINAL_PROMPT=0 避免终端输入阻塞。不调用 OAuth、登录、keyring 修复或替代端点；正常网络/认证失败立即进入保全。单次 Git 内部 HTTPS/helper 行为包含在实际墙钟内，不声称底层只有一个 socket 请求。

对 Git repository 定位到其他目录的环境变量以及 raw tracing 变量做 names-only 拒绝，不读取被拒绝变量的值。保持 HEPTA_RUNTIME_JOB_ID 原值及父进程前后相等，子进程收到同一值；它仅为作业关联，不是认证证明。其他 HEPTA_* 按已审 helper 在读值前拒绝。无 env_clear、unset、owner 替换或服务重启。

新仓调用明确 git-dir/work-tree；禁用 hooks、fsmonitor、auto gc/maintenance、replace/lazy objects、外部 attributes 文件，避免新获取顺便执行 hook 或后台维护。保留系统 credential helper。正常 HTTPS 是唯一协议，禁用 HTTP redirect；原根 .gitattributes 已读，仅有 text/eol/whitespace 规则。不会更改系统 Git 配置。

## 实际字节验收

仅 exit 0 或空 status 不足以通过。原 stdout/stderr 与 return record 都先保存，再验收：

1. 保存 cat-file 的原 commit 对象，以 Git commit header 重算 SHA1，必须等于固定 SHA，tree 行也精确相等。
2. HEAD 和 HEAD^{tree} 原回复分别等于固定值。
3. 保存完整 NUL 分隔 ls-tree，严格接受 100644/100755 blob 路径，无重复、逃逸或 .git 路径。
4. 整个 checkout 排除自身 .git 后恰好具有这些文件。逐一 O_NOFOLLOW 打开单链接 regular file，检查执行位及读取前后 inode/size/mtime；以 Git blob header（后接 NUL）和实际字节重算 SHA1，另存 SHA256。
5. 4,515 文件、133,077,868 B 一致；核对八个已审 HIA 源的长度/SHA256/Git blob。
6. 最后保存并核空的全 untracked porcelain 状态，检查 Git executable 未变。

SHA1 仅用于 Git 既有对象身份与功能一致性。取得的是浅仓：完整固定 tracked tree，不声称完整历史。后续环境捕获须使用实际新路径并重新验证合同，本次成功不授权 Hepta 导入或运行。

## 资源边界

正常 h 外层固定 300 s、100% CPU、1 GiB MemoryMax、nice 15。ADMISSION 分开 requested host 配额和实际 getrlimit；根须直接读正常 h 请求/终态，requested 字段不是实际宿主证明。

入口 270 s 为内部工作准入/等待截止。Popen 紧前再检查；运行中每至多 0.5 s 轮询及累计目录扫描，失败仅终止本次 own child group。父 I/O 和调度非硬实时，硬外层来自正常 h；硬杀可只留此前已存在前缀。

至少 1 GiB free 是开始条件，不是磁盘预留。repository+evidence 的 512 MiB 和 32,768 entry 是监测及返回后准入门，不是磁盘配额：一次读写及扫描之间可能跨门；观察到即终止并保留前缀，不通过。完整原 ZIP 另有 514 MiB 门，不会删原文件以适应门。跨 512 MiB 后完整 archive 验收可能拒绝，此时仅能保存原目录与失败回执，不能声称完整归档。

## 首次失败与原件

每步保留 INTENT、两原 streams 和 RETURNED；先尝试两 stream 的 fsync/close/哈希及返回记录，再检查 return code，各动作独立尝试。保存 spawn attempt/success/returncode/elapsed，仅计九个选定的顶层 Git 调用，不把 helper 内部子进程说成未发生。

外层失败、job-after、EXECUTION、FILE_MANIFEST、完整 archive、receipt 各自尝试。任何错误使最终 passed=false。RESULT 的 work_completed 不是整个作业成功证明；根还须读实际 h exit 0、完整 durable logs、无 finalization 错误及原 ZIP。

原 archive 包含新仓 .git/工作树与 evidence 当时可保留的全部 regular files；逐成员重读核 SHA，源 snapshot 一起保留。不保证工具未持久化的瞬时内存、已删除临时文件或硬杀后的未落盘内容。候选不改变既有结果或失败原件。
