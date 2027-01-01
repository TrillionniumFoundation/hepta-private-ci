# proxy.rs — listeners、scope 与 owner 退出
固定85f全文：codex-rs/network-proxy/src/proxy.rs，c723686fed75b1eb8cc3b447af15619543a75432，101540 B，2757行，所有连续范围已读到EOF。研究固定a77441d0同OID/全文；不是当前main全仓结论。

## 实际消费与限制
NetworkProxyBuilder 在构造时读取 NetworkProxyState、配置 observer/decider；managed 模式保留 loopback listeners，Windows 分支通过共享 ingress route，其他平台是 listener task。PreparedManagedNetwork 同时产生 env 与 sandbox loopback ports；execution-scoped clone 带 environment/execution/attribution 身份，不能再次 run。remote_policy_decider 在922–970验证 token、恢复可信 IDs、检查活动 scope，再交既有 policy，scope watch 关闭时拒绝；不是仅靠调用方自报ID。
environment_proxy_addrs 在同一 std Mutex 下查找/建立 per-environment listener，避免同 map key 两次建立。运行任务与配置状态不同：runtime_settings 是另一把同步锁，replace_config_state 先替换 state 后更新 settings；并发管理调用的一致性还依赖上层串行合同，不把该两步直接称正常 caller 竞态。
TLS/CA/SSH环境部分只审现有功能配置。remote_launch_config 拒绝 executor 无法承接的 broker-only 准入，prepare 仅生成已有协议字段；没有研究密码算法或给出弱化路径。

## 退出缺口与反证
1513–1524 的 wait 先 take 两个裸 JoinHandle 再 await。若消费 wait future 在HTTP等待时被取消，局部 handles 析构；owner Drop 看到字段均None，不能再 abort 那两件任务。1532–1578 的 shutdown/abort_environment_proxies 顺序 abort+join：取消发生在第一件 join 时，后续尚未 abort 的局部 handles 也可能被直接drop。此为公开真实方法的源码可达取消反例，尚未运行回归。
实际内仓 caller 不是简单的 RPC future：LocalProcess 的 stream_output/watch_exit 是独立 tokio::spawn，maybe_emit_closed 收齐 exit+两流后才 await shutdown。原 RPC 取消不自动取消这几个任务，所以本包不声称日常 RPC 取消已造成 listener 泄漏；仓库搜索也未定位到生产 wait 调用。StartedNetworkProxy 则保存原handle并靠Drop清理。
NetworkProxyHandle::Drop 在1609再次 tokio::spawn 清理；没有 runtime/运行时关闭时的行为仍需单列。最窄后继应让每件取出的 listener handle 在所有future-drop路径仍有同步 abort 所有权，并保留正常 join、Windows route 退休与原错误顺序；不能只包第一件任务，不能把 abort 请求称完成回收。还未修改源码。

## 既有测试与范围
完整读1616–2757现有测试：remote scope关闭、可信ID覆盖、owner policy、managed env/端口、Windows共享ingress、代理变量及CA/SSH覆盖。它们覆盖正常shutdown及部分权限语义，没有确定性中途drop wait/shutdown回归。本包0执行。子连接/上游服务的独立任务寿命未由顶层listener退出证明，不能宣称全连接树同步静止。

# runtime.rs — 策略状态与阻断事件
固定85f全文：codex-rs/network-proxy/src/runtime.rs，f8041f94adc2d8e2989a17486fbacc1d13acf674，76402 B，2177行。研究a77441d0逐字同。普通入口来自proxy/config/exec-server，非神经模型或NDU成本核。

## 完整语义
ConfigState 保存有效配置、编译后的域名规则、constraints、blocked VecDeque及blocked_total；NetworkProxyState 的clone共享锁状态/reloader/observer/执行token表。默认及远端 static reloader 的 maybe_reload 为None，不能假定所有请求都发生reload。record_blocked618–651先在同一写锁增计数/入队，最多200条，再释放锁后调用observer；日志/observer不是重新判断权限。
host_blocked 优先显式deny，再核本地/私有目标与allowlist；DNS失败/2秒超时按现有规则拒绝。实际连接的目标复核在已审upstream文件，不能仅靠本文件的首次DNS检查宣称整个连接固定。
Unix socket 功能943–945仅macOS启用；非macOS即使配置allow_all也返回false。macOS规则使用绝对路径的精确/可规范化路径比较。前bridge10所记constraint大小写差异因而必须限于受支持平台及实际caller；core managed-list替换仍是正常路径反证，不报告已证绕过。

## 有界审计状态的确定覆盖缺口
update_domain_list813–868 先在read锁取 config/constraints/blocked/blocked_total，构建新状态，再在write锁仅比较config/constraints并整体覆盖。期间若record_blocked新增或drain_blocked取走事件，配置未变仍可提交旧事件副本，造成丢新增/重新出现已drain条目。reload_if_needed872–897也在读写锁之间搬运旧事件副本。force_reload496–523在write锁保留blocked，却没有保留blocked_total，可能把累计值重置为reloader值。相对地replace_config_state525–534在最终write锁复制两字段，是现成可用的保留模式。
这是具体源码交错/数据保留缺陷，非已复现事故。实际add_allowed_domain/add_denied_domain由core批准规则链可达；常规记录由网络policy可达。blocked_snapshot/drain的本轮仓库发现主要是测试/诊断，未证明该缓冲直接计费，也没有完整NDU质量或资源扣账接线。回调observer在状态锁外已接收单次entry，因此不能把缓冲回退说成已丢全部外部observer事件。
最小后继：在最终state写锁内从当时guard搬运blocked和blocked_total，保留原config/constraints重试与compile错误；force_reload补同一计数保留。应使用真实state及锁交错的有辨别力回归，不能改200阈值或创造新会计语义。本包未改源码。

## 测试与未闭合
完整读约1000–2177现有host/constraints/reload/broker/Unix/blocked-window测试，未将定义当通过。existing replace_config_state 的正确保留是反证，不把所有配置修改泛称同一bug。没有分析证书密码学、未重放DNS/模型/provider。

# lib.rs — crate 的实际公开面
固定85f全文：codex-rs/network-proxy/src/lib.rs，4e6e5ab5698a14903381b6647c4eb88fbc643301，3586 B，102行；研究a77441d0同字。
全部私有模块声明和公开重导出已读。NetworkProxy/Builder/Handle、NetworkProxyState、ConfigReloader、BlockedRequest observer、NetworkPolicyDecider及RemoteNetworkProxyLaunchConfig是实际公开API；因此proxy wait/shutdown和runtime状态方法是可被库调用者使用的真实实现，不是未编译示例。但重导出本身不证明某一生产取消时序或NDU费用接入。
Windows ingress/attribution模块仅平台条件编译，Unix/CA功能保留原边界。本文件无独立模型调用、无新的费用计算。当前全文信用只计这一个原路径，不把其重导出的已读文件重复计数。

# process_sandbox.rs — 远端代理与真实进程准备
固定85f全文：codex-rs/exec-server/src/process_sandbox.rs，cb0c884f6a00d8847479d5bbfebf95df14c1539a，14755 B，367行；研究a77441d0同字。

prepare_exec_request78–295先prepare_managed_network，再处理sandbox/本机路径及权限材料化，最后返回PreparedExecRequest，内部真实持有Option<NetworkProxyHandle>。无sandbox的Windows分支显式不启shared route，保留原native行为；其他平台按params.network_proxy处理。权限转换、helper可读根、Windows文件系统覆盖和arg0均走现有sandbox API，未放宽任何策略。
prepare_managed_network297–355克隆RemoteNetworkProxyLaunchConfig、构造state、接decider/audit observer、builder.build→proxy.run，再prepare env与实际loopback限制，最后将handle交给PreparedExecRequest。若run后SID/env准备失败，局部handle走既有Drop；不是没有owner的裸spawn。PreparedExecRequest再由LocalProcess移入RunningProcess，或错误/取消时Drop。
本文件并不把policy_decision_timeout变费用；timeout在LocalProcess解释。所有失败保留现有invalid_params/internal_error映射；不把文字错误当typed系统IO保证。文件末仅引用process_sandbox_tests.rs；本轮没有读取那个外置测试全文，也没有运行。不存在任何科学/加密执行。

# local_process.rs — 进程、流、代理与队列承诺
固定85f全文：codex-rs/exec-server/src/local_process.rs，927276f36e75669c7b44384075d8c0d1e98a634e，72783 B，1991行；研究a77441d0同字。

## 实际链
start_process273–492验证callback timeout及process ID，准备远端proxy/sandbox/env；以Arc<ProcessStart>占Starting，再await真实spawn，成功后再次核同Arc才替换Running。旧spawn返回不能覆盖新的Starting；失败也仅删除同Arc。Running持真实session、输出事件账、proxy handle及policy cancellation token。stdout/stderr/watch_exit在455–482各自spawn，退出收集不依附原exec RPC future。
maybe_emit_closed1052–1107在同一进程map锁下要求exit已有且open_streams==0、只设置closed一次、取消policy请求并取走proxy handle；锁外await shutdown，再通知和30秒保留清理。退出后继承pipe仍开时继续保留代理，既有1688–1814真实路径fixture也明确该语义。因此不能把exit等同流EOF/代理已停。
shutdown228–248 drain全部entries、终止session，RunningProcess字段Drop清理proxy；它不等待完整所有子任务。原spawn等待阶段的future取消是否留下Starting，需要结合具体owner进一步审查；本包不把它定成已发生进程泄漏。

## 准确的容量/写入语义
输出保留同时受1MiB及50000chunks上限；read max_bytes是chunk粒度，允许第一块超过所请求上限，不能称任意byte硬裁剪。事件序列记录退出/关闭，并非仅输出字节offset；对丢弃旧chunk的连续性由上层协议处理。
exec_write581–642先校验writeId，reserve有界writer队列permit，再持ID锁复查；同步send之后、任何await之前记4096条bounded ID缓存。Accepted承诺入队及该保留窗口内去重，不等于OS stdin写完/child消费；本轮不改变sender协议。进程ID表未在此设全局阈值，不凭单Map认定normal caller全局泄漏。
blocked network通知用try_notify，不阻塞且可丢；process output通知是await。退出指标以成功/错误/termination状态结束，未在本文件变成真实NDU费用。

## 完整测试审阅与反证
1118–1991全部现有测试/helper已读，包括实际proxy决策通知、ID边界、env叠加、termination/cancellation、晚输出、50000chunk decoder界、继承pipe与保留期。均0运行。测试的dummy ProcessDriver与真实代理TCP支路分别注明，不能把所有fixture统称真外部进程。无新的正常Rust通过声明；外置进程/pty实现不是本文件全文信用。
