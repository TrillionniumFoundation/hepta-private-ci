# 受原 registered release 约束的跨版本 stage-inspect

状态：SOURCE_ONLY。新增 7 项路径测试尚未执行。先前 phase sink 的唯一 11 项实际资格已通过；本目录的四件 sink 输入与那次资格逐字相同。旧 15 / 7 / 6 / 11 项均不重复。

## 1. 实际发布门

当前正常 dispatcher 按 ledger 保存的 runner SHA 唯一选择 job release，schema2 管理 control 则绑定当前 job release。新的 sink runner 带有真实的新 capture-context 回执语义，具有独立 SHA。原 stage observer 严格要求 `job.runner_sha256 == sha256(adapter.RUNNER.read_bytes())`，所以把新的 current adapter 直接用于旧 job 会正确拒绝。不能删掉这个检查，也不能把旧 job 的 runner 改成新的。

这次新增 `stage_registered_runner.py`，读取原正常 registry 与 original ledger，完整核验原 release，再提供一个只读 adapter view。view 的 RUNNER 是实际注册的原 release 源文件路径；原 observer 继续逐字执行它已有的精确 SHA 比较。历史 runner 只被读取与哈希，不会导入或执行。SDK、账户、profile、private protocol 与命名空间检查保持原有路径。

## 2. 正常来源绑定顺序

1. 使用与 dispatcher 相同的有效用户 pwd home，读取固定 `.config/hepta-colab/accounts.json` 与 `release-map.json`。复用原 `_read_file(private=True)` 的所有者、权限、单链接、路径、大小与读前后稳定性检查，以及原 duplicate-key 检查。不接受 CLI 提供路径、source hash、配置覆盖或 HOME 替换。
2. 用已经由 launcher 传入的 account state root 和 expected email 找到唯一匹配账户；调用原 `_account` 再核全账户 state roots 不歧义。源路径和邮箱有一项不匹配即拒绝。
3. 调用原 `_routing_map`，保留 runner 唯一性、完整 schema2、control/base identity 等全部要求。调用原 `_ledger_runner(..., "job_id", original_uuid)`；不存在或 runner 未注册均拒绝，不回退 current。
4. 验证当前实际导入的 resolver、原 dispatcher、adapter 和 private module 属于声明的 control 目录，并核源 SHA。用未改动的 `_verify_release` 分别核整个 control 与原 job release 的全量 `.py` 闭包及声明的 Python interpreter。
5. 限定只读 ABI 为两份实际已审 adapter：原 `906eb5…16f594` 与通过 11 项资格的新 `309b2e…ef259`。同时 account launcher、authorize、launch authorization、resource profile、private protocol 必须等于已知原完整 source pins；old/current SDK interpreter path 和 SHA 必须相同。这个有限 ABI 表不是 task 或 job allowlist：不绑定科学任务、不增加账户、资源或执行权限。其他未来源码版本必须另审，不能自动猜兼容。
6. 再读取原 runner 文件并核 ledger runner SHA；重新读取两份完整 config bytes 及原 job routing SHA。过程中改变则拒绝，不选另一版本、不自动重试。
7. 返回不可变 view 与来源摘要。view 只暴露原 observer 实际使用的属性：原只读 ledger reader、`Ledger.decoded`、原 runner Path、原 private contract / canonical / identity / SHA、原已限定账户 provider 与错误类。没有 Engine 或可实例化的 Ledger，不提供 submit/run/reconcile/release 能力。

`home` 函数参数只供显式离线 fixture，沿用原 dispatcher 的同类测试方式；生产 bridge 不传该参数，CLI 也没有对应开关。生产采用正常注册的 source 版本，不以私有参数冒充另一个账户或源版本。

## 3. 既有身份检查逐字保留

`stage_observation.py` 的 10001 字节完全不变。它仍在原 read-only ledger transaction 内核 profile fingerprint、job UUID、endpoint/kernel/session、原 namespace、实际 runner 文件 SHA、code SHA、private protocol SHA、原账户 binding，再构造固定 4 对象的读取计划。新 resolver 不能替这一步做成功判定；它只把正确注册的原 runner 来源交给这个已有检查。

`stage_control.py` 只增加 resolver 调用、固定错误转换与输出里的 registered-release 摘要。其 provisioning record、原 bound profile、resource contract、固定 account/session 检查都保留；移除新增 wrapper 后，其 AST 与原版完全一致。`manage_colab.main`、account launcher、authorize、resource profiles、原 dispatcher 和所有 stale-bound 模块均保持原字节。

相同的正常 provider 仍由已限定 profile 构造，只执行原 observer 的四项 read。当前不存在 runtime 时仍是 typed unavailable observation，不会产生历史运行/未运行结论。新来源摘要明确 `registry_or_job_state_written=false` 与 `resume_release_or_science_authorized=false`；没有任何 release、reconcile、科学 dispatch 或历史 marker 回填。

## 4. 准备的七项新增资格

| 项目 | 新路径事实 |
|---|---|
| 旧 registered runner | 先证明旧 observer 配 current runner 仍严格拒绝；再证明同一个旧 observer 配经完整注册核验的原 runner 正常读取，原 job/profile/config 不变 |
| 当前 registered runner | 同一路由适用于 current；只读 view 无 Engine / Ledger constructor / submit，仍不写 sink 历史 |
| 未注册旧 runner | 原 UUID 有效但原 runner 不在 registry，必须拒绝，不能替换成 current |
| 原完整闭包被改 | runner 本身未改，另一原 source 被改，也必须在 provider 前拒绝 |
| 账户绑定不匹配 | source/state/email 的对应关系不一致时拒绝 |
| 已注册但 ABI 未审 | 所有 native hashes 可自洽，但 adapter 不在实际已审只读 ABI，仍拒绝 |
| 核验期间 config 改变 | 原 verifier 完整运行后出现 config byte 改变，拒绝且没有重试/provider 调用 |

测试调用真实的新 resolver、真实未修改 dispatcher validators、真实原 observer 与新 bridge。所有 accounts、registry、provision records、profiles、SQLite jobs、输入与 interpreter 都是明确的本地 synthetic fixture。fixture interpreter 只有可核验字节和执行权限位，绝不执行。历史/当前 job setup 分别使用原/新 adapter 定义创建 synthetic metadata；科学 source 是一个意外执行即抛错的 sentinel；测试从不调用 Engine.run。SDK provider 为只读内存替身，不调用真实 SDK 构造器。

两项正例检查所有非 SQLite auxiliary-cache 文件以及完整 jobs/events 逻辑行在前后不变。原只读 SQLite reader 的共享内存/WAL cache 语义不改写为更强的“没有任何内核元数据写入”宣称。完整 fixture 文件仍须归档。每项另有 durable started/terminal、原两流和来源 pins，准备采用与前次相同的单 child CPU5/6、wall15、AS256MiB有限资格，执行入口尚未冻结。

隔离 harness 必须正确支持原 native reader 的 `os.open(..., dir_fd=...)` 目录逐层校验；应在 wrapper 中从本进程 `/proc/self/fd/<fd>` 解析有效路径，只允许 fixture/runtime/preparation 及必要的只读祖先目录，不能把任意相对路径简单视为 cwd 内。SQLite `file:` URI 也必须解码成实际绝对路径后检查。这是新增资格自身的隔离实现要求，不修改被测 normal reader 或它的 guard。

## 5. 正常新版本发布仍单独受控

本目录提供 17 件管理 control 源码：原 14 件框架，沿用通过 11 项资格的 sink adapter/runner，新增 stage sink、原字节 dispatcher 和 registered resolver。正常未来 job release 还需包含新的 stage sink dependency；旧 releases 的 manifest 和字节保持不变。新 control 必须正常绑定新 current job release 的同一组基础源码、SDK 与独立 runner。

没有安装请求或 registry CAS。七项功能资格及完整闭包复核以后，才准备原 normal create-only release / expected-version registry publication。不存在把原 unknown 任务转为 terminal 的步骤，也不为已经完成的 B49 或其他任务添加观测 marker。

## 6. 本次静态证据

`STATIC_SOURCE_REVIEW.json` 已确认：四件已通过 sink 资格的输入字节不变；原 observer 与 native dispatcher 字节不变；10 件原控制/身份/资源模块字节不变；stage_control 去掉仅新增来源 wrapper 后 AST 与原相同。七项测试仅 AST 解析，尚未运行。所有这些陈述指本次源码与已有实际资格的关系，不是对尚未发生的云执行或新版安装的宣称。
