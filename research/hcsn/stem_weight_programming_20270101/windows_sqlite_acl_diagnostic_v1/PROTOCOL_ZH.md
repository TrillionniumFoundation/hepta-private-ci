# Windows SQLite ACL 诊断冻结协议 v1

## 状态与目标

这是尚未执行的 Windows 诊断候选，不是通过记录，也不是权限修复。
只运行一个已在原日志失败的 Rust 用例；不得自动扩面、重试、改变阈值或放宽 ACL。
历史失败 run/job 为 53259156778 / 164935142179。
基线为 7516ab2b0caf42b53957974556ba3da2b27caab9。
完整只读发现与原日志身份见 READONLY_DIAGNOSIS_ZH.md。
本协议冻结时 Windows 执行数、CI 触发数均为 0。

待回答的问题：

1. fresh owner-only TEMP 的普通 CreateDirectoryW(NULL) 后代实际得到哪些 ACE？
2. 唯一原测试前后，同根/同 probe/fleet 的身份和 DACL 是否变化？
3. 原拒绝分支若再次触发，具体 offending SID、flags、mask、control 是什么？

不预设单测一定复现；不把静态沙箱扩权路径当作已经发生的原因。
端点快照不能排除两次读取之间的瞬态改写，也不能独立归因到某个进程。

## 来源与不变边界

原 owner、allow principal 集合、未知 ACE、reparse、immutable identity、拒绝返回全部不变。
security.rs 仅在既有拒绝分支内增加 12 行有界诊断，不更改状态、参数或 SQL。
日志包含的三个 SID words 各自至多 68 字节的已验证副本，没有新增 SID 指针读取。
HIA map 的 exact_blob、sourceBase、84 个观察路径和 qualification 要求保留。
source commit 后仅将对应新 blob 和 observedAtHead 更新到真实祖先身份。

旧 windows_parent_identity_probe.py 保持字节不变。
它的四项 SOURCE_HASHES 在基线已经漂移，不能通过改旧值或禁用校验冒充原资格续用。
新观察器只导入其 Native 类；不调用旧 source_identity、main、worker、private_security 或 prepare_child。
新 SOURCE_LOCK.json 由冻结源码产生；每次执行先核它与外部 ExpectedHead 中的真实 Git blob 相同。
实际 checkout 应在检出前设置 core.autocrlf=false、core.eol=lf；不在执行前改写源码来凑摘要。
随后逐项核 actual worktree bytes、Git blob bytes 和冻结 SHA256/长度；要求整个 checkout clean。
锁文件不将自身纳入哈希列表，避免自引用；外部 ExpectedHead 对其内容负责。
来源清单是直接诊断输入及指定测试/构建入口，不声称逐个审计了整个 Rust 依赖图。
完整 checkout HEAD/tree 和原 HIA 84 对象身份另行保留，不能伪造部分 checkout 的 HEAD。

## 允许的执行环境

实际 Windows 64 位；使用原 setup-ci 的 Dev Drive 和可用 Bazel/Python。
Bazel 版本由 .bazelversion 固定为 9.2.0，并在 fresh 根创建前保存实际 --version 输出核对。
Rust 仓内工具链为 1.96.0；Python 观察器要求原生 Windows 3.12。
记录实际解释器版本、路径、launcher 文件摘要及 PowerShell 版本。
不允许在 Linux 模拟 Windows API，不安装/操作用户设备、手机或已有应用。
本阶段不新增自动触发 workflow；根代理审核后才决定一次实际执行入口。

## 单次顺序

1. 在源码 checkout 外独占创建全新 Output 目录；若存在则拒绝。
2. 保存 INPUTS_BEFORE 与实际 Bazel 版本；原样调用 setup-private-windows-temp.ps1。
3. setup 的 GITHUB_ENV 指向本次独占输出文件，不覆盖整个 job 的已有环境文件。
4. 保存原 setup stdout/stderr；从其唯一 JSON 回执读取新根；只将本进程 TEMP/TMP 指向它。
5. 新 Python 子进程执行 initial：
   - 再验来源，才加载 Native 绑定。
   - 用句柄读 root 的文件身份、owner、descriptor control、完整有界 DACL 与各 ACE。
   - root 必须与原 setup 的 owner-only protected DACL 回执相符。
   - 依次调用 CreateDirectoryW(NULL) 创建独占短名 probe 和其 fleet。
   - 子目录观察失败时停止继续创建；不设置/重写任何已有 ACL。
   - 读回 probe、fleet，再读 root；记录身份与权限是否因创建而变化。
6. initial 非零时不启动 Rust 用例；仍尽量保留后验和原始错误。
7. initial 成功时仅执行下面的一个原测试，cache/retry/sharding 均显式关闭。
8. 保存 initial.json 的独立摘要；final 进程必须与该摘要、源 HEAD、根路径相符。
9. 无论测试通过或失败，finally 读取同根、已有 probe/fleet，保留当前实际 DACL。
10. 独立保存 INPUTS_AFTER、RUN.json 及所有可获得错误，恢复调用者进程环境。
11. 保留本次新建根/probe/fleet 和输出；不做权限修复或递归清理。

GetSecurityInfo 的 ACL 按 Windows 最大 65535 字节和实际在用长度有界复制。
常规 ACE 的 SID 先核 header/长度，至多 68 字节；非普通 ACE 仅记录其原始有界 bytes。
观察器可记录一个含额外 allow ACE 的 DACL；这不代表产品接纳它。
真实产品仍执行原权限拒绝；ACL 观察成功也不等于 Rust 测试通过。

## 唯一用例与命令

Bazel target：
`//codex-rs/hepta-memory:hepta-memory-unit-tests`

libtest exact name：
`local_lease_outbox::outcome_tests::store_tests::real_sqlite_replay_keeps_per_event_decode_owner_and_transition_error_order`

该用例来自 local_outcome_transition_store_tests.rs，原样使用 TempDir 并打开真实 CognitiveStore。
不替换该测试、fixture、断言、SQLite store 或 tempfile 实现。
Bazel 参数固定包含：

- --test_output=all
- --nocache_test_results
- --runs_per_test=1
- --flaky_test_attempts=1
- --test_sharding_strategy=disabled
- --test_env=TEMP=<本次新根> 和 --test_env=TMP=<同一新根>
- --test_arg=<上述名字>、--test_arg=--exact、--test_arg=--nocapture、--test_arg=--test-threads=1

根代理批准后的入口是 scripts/run_windows_sqlite_acl_diagnostic.ps1：

```powershell
pwsh -NoProfile -File scripts/run_windows_sqlite_acl_diagnostic.ps1 -Repo $env:GITHUB_WORKSPACE -ExpectedHead $env:EXPECTED_SHA -BuildRoot $env:CI_BUILD_ROOT -Output (Join-Path $env:RUNNER_TEMP 'sqlite-acl-diagnostic-attempt1')
```

ExpectedHead 必须由根代理选定的实际不可变 checkout 提供，不得从待验目录自行签发。
一轮应在原 test stdout 中看到恰好一个被执行用例；零测试或编译失败均不是通过。
test_command_attempted 只表示尝试启动命令；是否实际运行 Rust 用例，以原始日志为准。
脚本仅负责一次调用和保存退出状态，最终审阅还必须核对实际测试名称/计数。
不存在测试结果驱动的自动第二轮。

## 结果解释

- root 初始正确而 probe/fleet 初始异常：支持普通继承/文件系统分支，仍需实际 ACE 解释。
- 初始三者正确，后验 same_object=true 而 same_security=false：观察到区间内权限变化。
- 真实拒绝日志与后验某新增 SID 相同：支持共同权限变化机制，仍不单凭端点确定修改进程。
- 根/后代 identity 改变或读取失败：保留失败，不能把新对象当作原对象比较。
- 窄用例通过且前后相同：仅说明孤立单测这一次未复现，不关闭历史并发失败。
- 构建失败、零测试、来源漂移：记录具体阻塞；不能填造 offending SID 或产品结果。

只有实际结果支持共享根污染，才提出下一阶段进程级私有 TEMP 隔离并另行冻结/审批。
本协议不授权第二轮 CI、额外沙箱目标、全仓测试或任何权限放宽。
