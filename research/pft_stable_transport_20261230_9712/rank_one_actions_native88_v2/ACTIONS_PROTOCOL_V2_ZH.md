# Native88 Actions V2：固定系统元数据读取修补

状态：SOURCE_ONLY；新的 ADMISSION.json 为 root_admitted=false，fresh parent 由 Root 后续填写。本包没有创建 CI run，没有执行控制、模型、环境下载或旧任务。原 V1 失败保留，V2 是不同 namespace 的一次新请求准备。

## 1. 已确定事实与尚未观察的链接

原 run 53119762639 / job 164492149232 明确失败。Root 下载的 2,152 B 主 ZIP、2,850 B delivery ZIP 和完整日志已保留；本包只引用原件身份，不改其终态。RUN_RECEIPT.json 为 2,006 B / SHA 9a87ad43e2bb9dc0d23312cadfad049aa1bc96ad59cb5a3976d3adcd239182d7，phases=[]、read_open_attempted=1，没有 read_open_returned，errors=[OSError/errno40]。ownership 已启用且写入回执，runner_image 尚未写入。

已对固定实际 commit a493f7a5fe8c8768dc22f423a425dfc6823bbbd1 的 source/actions_once.py 全文读回，和准备 blob 2cbd1bb7891a04d888c12d1d021199cbe5ed8259 完全相同。原 557 行首次 bounded read 是 /etc/os-release；read 在 113 行以 O_RDONLY|O_NOFOLLOW 打开。Python 可执行文件直到 593 行才 Path(sys.executable).resolve()，本次未到达。因此 errno40 的具体调用点可以定位到 /etc/os-release 的 open，不能归因于后面的 Python ELF 读取。

[systemd 官方 os-release 合同](https://www.freedesktop.org/software/systemd/man/latest/os-release.html) 说明 /etc/os-release 可以是指向 /usr/lib/os-release 的相对链接；前者存在时应优先使用它。这说明拒绝所有该系统入口符号链接与允许的系统布局有兼容性冲突。原失败没有记录 lstat/readlink，所以“此次实际目标就是 ../usr/lib/os-release”仍未被原观测证明。V2 会记录它，不补造 V1 目标。

完整原日志记录 setup-python 成功，Python3.13.18，PFT_EXACT_PYTHON=/opt/hostedtoolcache/Python/3.13.18/x64/bin/python。它支持解释器 setup 成功的事实，不是 /etc/os-release 链接目标证据。原科学和供应 worker Popen 都为0。

## 2. 最小来源差异

24 件 owning source 中只有 actions_once.py 改动；其他23件逐文件 SHA/长度不变，其中16件原科学源使用完全相同 Git blob。原科学 freeze 仍为 3c4dbda3640d6d5d56f39fd243a32b5793e6fc197f524feda3df8e09d01aec46。原 worker、52个供应对象/12个科学资产、软件锁、88 forward / 1136 reserved positions、模型和科学门均不变。

owner 只增加 read_os_release，替换一个调用点，并做独立 namespace、owner/admission/freeze schema 及 freeze 文件名的版本化。原通用 read 函数全文完全相同，O_NOFOLLOW 和 fd 内 before/after stat/完整 SHA 没有删除或放宽。owned-child cleanup 也逐字不变。

新 namespace 为 pft971240-rankone-actions-native88-v2。包目录为 rank_one_actions_native88_v2，建议新的 workflow 文件名 pft-rankone-native88-v2.yml。原 V1 workflow 和 namespace 不编辑、不重跑。临时 environment 子目录仍叫 pft971240-rankone-exact-env-v1，是原 worker 的冻结 basename；它位于全新 V2+run_id 的 create-only owning 根中，不会指向或复用原 run 的环境。

## 3. 受限链接读取

生产调用固定为 read_os_release(Path("/etc/os-release"), Path("/usr/lib/os-release"))。参数化仅方便在独占临时目录进行真实文件系统控制，不来自 workflow 输入或网络数据。

入口允许两种形态：

1. /etc/os-release 本身为普通文件：保留优先语义，只读它，不与 vendor 合并。
2. 入口为符号链接，readlink 必须精确等于 ../usr/lib/os-release 或 /usr/lib/os-release；strict resolve 的最终路径又必须精确等于 /usr/lib/os-release。最终 lstat 必须为普通文件、长度≤65,536 B，然后仍由原 read 使用 O_NOFOLLOW 打开。

其他链接目标、vendor 再指向第三文件、目录、FIFO、超长或缺失文件均拒绝；没有通用“跟随任何链接”或全局去掉 O_NOFOLLOW。没有新增 shell 命令、权限提升、系统修改或动态批准路径。

读取前后分别比较 entry 和最终目标的 dev/ino/mode/size/mtime_ns/ctime_ns；符号链接还前后比 readlink 文本和 strict resolved path。原 read 自身始终核同一 fd 的前后身份和完整字节数。失败留下已经取得的路径/身份/计数，completed 只有全部门通过才为 true。读取次数及新增 lstat/readlink/resolve 尝试和返回单列；resolve 内部的全部 Python/系统调用成本不伪称被这些注册动作计数穷尽。

此验证限于该读取期间和受信任、稳定的 runner 系统目录。它不是抵御恶意 root/内核、ABA 攻击或整个600秒系统镜像变化的证明；没有冻结整个 OS。后续 Python executable 仍沿原 resolve 后普通文件读取及 before/after SHA 门，未因本补丁额外放宽。

## 4. 固定六个真实文件系统控制：仅准备

qualification/test_os_release_v2.py 固定六场景，生产 owner/helper 源与原 owned 模块先按 SHA 绑定。import 只定义 owner 函数；不调用 main、OWN.enable、Popen 或任何供应/科学模块。

| 场景 | 固定预言 |
|---|---|
| entry 为普通文件 | 返回固定29 B payload及其 SHA |
| 正确相对 vendor 链接 | 原 generic read 一次真实 ELOOP；新 helper 返回同一 payload |
| 正确绝对 vendor 链接 | 返回同一 payload |
| 链接到另一个 fixture 文件 | OS_RELEASE_LINK_TARGET |
| 链接文本正确，但 vendor 又链接到第三文件 | OS_RELEASE_RESOLVED_TARGET |
| 真实读取返回后替换 fixture 目标 inode | OS_RELEASE_TARGET_CHANGED |

期望 helper 6 attempted / 3 returned / 3指定拒绝；额外 generic read 基线 1 attempted / 1 ELOOP。第三个拒绝使用显式 fault injection：委托真实 generic read 后，在该私有 fixture 中 os.replace 一个新普通文件，随后交回生产 helper 的真实后置检查。它没有假造 read 返回值或修改生产门。临时 hook 在 finally 恢复。

fixture 在新 out 下创建，只有固定的小型文件/目录/链接，不读取主机真实 os-release，不运行模型、下载、child 或旧 suite。最后检查源字节不变及当前进程 fd 数相同，移除仅自己创建的 fixture 目录，完整记录结果与失败。3/4 s CPU、AS128 MiB、FSIZE64 KiB、NOFILE128、一核、5 s alarm；alarm 在结果/fixture cleanup finally 前关闭，外部调用者仍应提供最多10 s的完整收尾观察，不把该内部 alarm 当所有文件系统故障的硬实时保证。结果文件与 stdout 同一序列化原文各≤65,536 B；每项 partial record、errno/拒绝码都留存。cost_before_output 截止于最终 JSON 编码、文件写入及 stdout 写入之前，完整进程成本只能来自 Root 的外层终态观察。资源设置或最终输出本身失败时，不补造完成回执，应保留实际退出码与已产生的输出。控制尚未运行，不能提前填PASS。

建议 Root 另准入一次如下新本地命令，实际路径应来自其固定 materialization，不是科学入口：

python -I -B -S qualification/test_os_release_v2.py --source source --out NEW_CREATE_ONLY_CONTROLS_DIRECTORY

原 model/CI 运行不是这个控制的一部分。控制通过也不表示 Actions 系统目标已观察、真实环境安装/模型推理成功；新 Actions 仍需独立正式准入。

## 5. 新 Actions 入口和费用保持

完整 owning 生命周期仍是原7个直接 Popen；无柄 UNKNOWN、subreaper/pidfd cleanup、wait4、逐阶段截止、600秒科学 envelope、26 MiB科学ZIP、32 MiB主artifact、4 MiB总日志、512 KiB owner receipt、独立≤200 MiB供应失败prefix全部保持。原科学16件无变化，不再求解或重算候选。

新的 source freeze 为 SOURCE_FREEZE_ACTIONS_V2.json，24件名单不变。ADMISSION.json false、有fresh parent占位；workflow 的 admission SHA 与 freeze SHA 指向该准备版本。Root 审阅、实际小控制及正式准入后才可以填写 fresh parent/root_admitted 并同步 workflow SHA，以一次新push启动V2。不能使用旧 run 的 rerun 按钮，不能把旧 UNKNOWN request 接成这个新 namespace。

workflow 使用与原 V1 相同的官方 checkout/setup-python/upload-artifact 完整 commit，contents:read、persist-credentials:false、Ubuntu24.04、run_attempt=1。只修改新ADMISSION路径触发，setup action仍可能使用缓存或其已披露的内部网络重试。供应CPU/网络与科学600秒分开。旧 V1 setup成本未完整测量；owner回执记录user .044625 s + system .008925 s、wall从模块START至receipt .00226012 s、RSS20652 KiB，这些不是整个Python启动或GitHub step总时长。

V2尚未执行。旧 V1失败两ZIP、错误和0科学事实继续作为历史，不能因源修补准备完成而改成成功。最终完整日志/原件仍按实际新run的upload/download身份核验。
