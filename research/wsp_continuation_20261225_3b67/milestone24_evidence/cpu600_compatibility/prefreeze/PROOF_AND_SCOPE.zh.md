# CPU600 原始首块上传失败的源码约束证明（v2，未执行资格）

本包只准备兼容候选、离线菜单与证明。原云任务仍为 `UNKNOWN`；没有安装候选，没有重新发送 execute，没有调用 cancellation 或 retirement，没有更改原 journal、manager record、科学 ledger 或统计门。

## 1. 这次需要证明什么

目标命题仅为：在下列精确原始源码、同一原始 payload 与已保全的完整阶段链条件下，**该次原始 `Engine.run` 调用没有到达 `science_wrapper_execute`**。它不是“从日志中未见 science 就推断未执行”，也不是远端 partial upload 不存在、runtime 已停止、全账户空闲或可重放旧请求的证明。

绑定的主要原件如下。完整路径、大小、源工具回执和额外依赖在冻结清单中；均为已部署来源的只读副本，不冒称等同当前 Git main。

| 原件 | SHA256 | 证明用途 |
|---|---|---|
| `hepta_colab.py` | `88cd82b7cf72fe78644b87246a14e0b123224358f9d6f53a560eb3fef0d9a00c` | 真实 Engine / upload / status 调用顺序 |
| `remote_runner.py` | `80b94654b31fb659a1468f4ffa634ce31f99f13308275684da6c0ed74fa37171` | CPU600 科学启动唯一分支与输入前门 |
| `colab_private_cpu600.py` | `1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9` | 准备程序实际副作用 |
| `stage_phase_receipts.py` | `0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4` | 原 payload 绑定、完整链与重复观察规则 |
| `resource_profiles.py` | `c1ce19614cdf869abb19f77b4bede6c49fb6dffc5a859eb44a6a960065fe97fa` | private CPU600/profile 精确配对 |
| 原阶段日志 51,699 B | `e45cbfbf615900d2f039465c0d79d53fe2a8805e8eb8348a8b7861fc644d0f2a` | 37 个原始行，原字不改 |

原 adapter 的 `private_protocol_module` 按三个完整 schema 选择模块。这里选择的是 CPU600 schema，而不是 owned-encoder 的 1,560 秒准备/训练入口；不把较长入口的资格或含义挪用过来。新 ABI 同时 pin adapter、runner、两个 private module、resource、phase sink、upload diagnostic。原正式 resolver 仍核原注册 release 的完整文件清单、同账户认证协议、解释器、SDK、router 与 source inventory；本增量不替换这些门。

## 2. 从源码得出的控制流

以下段落已逐段读原字源码，所述顺序是当前已执行的版本。

1. `Engine.run`（adapter 525–580）先检查原 runner 和选中 private protocol 的原始字节 SHA，再建立 provider。在同一调用内，`Ledger.claim` 将已排队请求变成唯一一次 dispatch；成功后记录 `local_dispatch_claimed`。它没有开启第二个重试 loop。
2. 同一个 `try` 块先调用 `self._stage_private(...)`，只有该调用**正常返回**后才调用 `phases.call('science_wrapper_execute', ...)`。`_stage_private` 抛出异常会直接进入外层 `except BaseException`，记 error class，然后 `_refresh`；`finally` 只执行 provider disconnect。
3. `_stage_private`（582–619）依次核 claim absent、取消标志、准备执行、准备断开、claim 原字一致、本地 archive 原字与完整 SHA、取消标志，然后进入 `archive_upload`。上传正常返回后还必须核取消标志并写入 `private_archive_whole_bytes_verified`；没有异常继续执行的分支。
4. `upload_private_archive`（1155–1207）核整个输入 archive 与 claim，然后核 destination absent。循环使用 `1 << 18` 字节的每块 Contents PUT，且每块只有一次请求。`put_once` 的异常分支最多调用一个有界诊断 observer；它即使出错也被捕获，随后**无条件重新抛出原异常**。已完整读取的 `stage_upload_diagnostics.py` 只建立有界类型异常图并 create-only 写本地诊断文件，没有 provider/执行 API。`phases.call` 同样在记录 RAISE 后重新抛出。不存在 timeout 后提交科学 wrapper 的 `finally` 或 callback。
5. 该 archive 声明 2,321,766 B，正常需要九块；原链在第一个 `archive_put` 出现 RAISE，之前没有任何 `archive_put RETURN`，之后没有 readback。这里不根据请求 timeout 判断 PUT 是否被服务端接受；其 partial effect 保持未知。
6. `_refresh`（621–731）读取 status/manifest/attestation，可能保存经过原有门验证的观察与工件。它不调用 science wrapper。若存在取消意图且读到 starting/running，它可尝试交付原 cancel marker；因此本退休兼容门继续要求原 `cancel_requested_at` 为空。实际 proof 不把 cancellation 路径归入可接受尾语言。
7. `Engine.status`（733–749）只有 provider open、refresh、disconnect；provider open 异常时直接返回 unavailable。`Engine.run` 对不再 queued 的同 key 请求也只转 status，不再 dispatch。新模块没有导出 continuation、provider 或 execution API。
8. 原 router 的 `Launcher.call`（base 949 起）使用同步 `subprocess.run`；`Router.effect('run')` 只有一次持久意图；后续 unknown 不进入重试。adapter 的 CLI `run` 直接调用 `engine.run`，没有 fork 一个额外待提交的科学 worker。原 H execute 已有独立可信退出 0 / durable / output_complete 回执；该控制退出本身不是科学成功，本包只把它与源码链一起用于判定原本地调用已结束。

### prepare_execute 的副作用不能说成“零执行”

这里确实执行过 provider kernel 的**准备代码**。准备字符串是精确 CPU600 protocol 原文加上 `prepare_remote(payload)`，不含 runner，也不调用 `_hepta_main`。该 module 顶层为标准库 import、常量和函数定义；`prepare_remote`（CPU600 203–213）只执行：合同校验、路径无 symlink 校验、父目录创建、create-only stage 目录、create-only `claim.json` 写入/fsync、打印 `scientific_child_started: false`。

它不会解析输入世界、解压 payload、创建 `code.py`、调用 subprocess 或 scientific child。`payload['code']` 在此只是安全 repr 编码的字符串值；claim 仅包含身份、private declaration 与 code SHA。真正输入解包、前置 attestation 和 child bootstrap 位于 `stage_before_child` / `child_bootstrap`，只在后来提交的 runner `_hepta_main`（185–450）中使用；该 runner 末尾还必须收到 `_HEPTA_PAYLOAD` 才启动。CPU600 `_hepta_main` 先核资源、capture、chunk contract，再专有 claim、代码 SHA、输入完整验证，最后才 Popen child。

因此本包的精确范围是“原科学 wrapper 未到达”，不是“没有任何云代码执行或没有远端写入”。

## 3. 37 行为何是奇数

| 原行号 | 阶段 | 语义 |
|---|---|---|
| 1–2 | provider_open E/R | 建立原 provider |
| 3 | local_dispatch_claimed OBSERVED | 原 submit_attempts=1 |
| 4–13 | claim absent、prepare、disconnect、claim verify、local archive verify，各 E/R | 完成有限准备和原字验证 |
| 14 | archive_upload ENTER | 外层上传开始 |
| 15–18 | upload claim / archive absent，各 E/R | 上传前门完成 |
| 19–20 | archive_put ENTER/RAISE | `requests.exceptions.ReadTimeout` |
| 21 | archive_upload RAISE | 与行 20 相同原异常类型，外层被展开 |
| 22 | refresh_error_observed | 原 refresh 读失败 |
| 23–24 | provider_disconnect E/R | 原 run 最终断开 |
| 25–28 | 两组 provider_open E/RAISE | 各为精确 `__main__.IntegrityError`，没有开放调用 |
| 29–32 | provider_open E/R、disconnect E/R | 闭合 status 观察，没有新增 OBSERVED 行 |
| 33–37 | provider_open E/R、refresh_error_observed、disconnect E/R | 新的 `builtins.FileNotFoundError` 观察增加一行 |

`Journal.emit` 对相同 `(phase, OBSERVED, details)` 返回第一次记录，不重复追加。故一个完整 status 调用可以只有四行，也可以在遇到一个尚未记录的新 error class 时有五行。奇数来自**闭合调用中的额外观察**，不是半次 ENTER。24 + 2 + 2 + 4 + 5 = 37。本实现解析整个尾部状态语言与 enter 引用，不用“允许奇数”替代证明。

v2 只接受：闭合的两行 provider-open IntegrityError；闭合的四行普通观察；或五行普通观察加一个新且白名单内的 refresh error。白名单限 ReadTimeout、原 `__main__.IntegrityError`、`builtins.FileNotFoundError`。初始 archive 两层 RAISE 必须都是 ReadTimeout。新 helper 额外要求 LIFO 嵌套完全闭合、相同新观察不能重复、完整 canonical hash-chain、原 payload 重构相同。未知尾、重排、缺阶段、开放 ENTER、science/child/terminal 事件、cancel、混合 source、非600资源或改变 contract 都拒绝。

## 4. 与现有 60 秒合同分离

原 control 的 failure 模块有四个60秒 source family，原 router 有三个，差异原字保留。`pins_for`、`validate_failure`、`_validate_failure`、legacy tail 和既有 family 常量不改。新 `absence_pins_for` 与 `validate_absence_failure` 只对精确 CPU600 schema 分支；600 不加入 continuation 的 SOURCE_ABIS。

新增 failure schema 为 `hepta-colab-source-bound-pre-science-failure-v2`，包含 ABI name/digest、prefix 24、完整闭合 observation segments 与 tail language。外层退休 receipt 为 `hepta-colab-pre-science-runtime-absence-v2`；旧60 receipt 继续生成/校验原 v1。原 even-count 检查保留在 legacy 分支；600 分支核完整 segment 长度与类型，不靠奇偶数。

原 manager 还要求 `profile.resource_contract is None`，这会拒绝实际 CPU600。候选只增加**完整相等**的 CPU600 contract；在读取原 job 后再次验证 job schema/source/profile 配对。原 `resources.verify_profile`、profile fingerprint、全部账户/endpoint/kernel/session、原 runner resolver、原源码逐文件门均保留。router 同时核 CPU600 intent、private declaration、明确600时限、resource合同与已绑定 profile digest，不接受任意数字放宽。

## 5. 真正退休仍有独立条件

离线证明通过不能直接将原云 UNKNOWN 改成完成，也不允许新执行权限。将来正式 retire 仍必须经原请求/账户锁、原 manager key、原注册 release 解析、科学 ledger BEGIN IMMEDIATE / ROLLBACK fence、原 worker PID/start-ticks 两次检查、无 continuation intent、两次新的 scoped provider endpoint inventory、phase 原字前后一致等既有门。

每次 inventory 仍需三个只读 provider 请求，并绑定同账户、notebook、variant/accelerator、endpoint；两次间隔至少两秒，当前原 endpoint 计数必须为零，限制列表规模与 freshness。它证明观察时原 endpoint absent，不证明过去和未来 absence。正式调用会新增 manager retirement observation 和 router reservation 终态，**不会写科学 ledger 行、不会生成科学 terminal receipt、不会删除 partial stage、不会 cancel/release runtime、不会重新执行旧请求**。数据库 fence 可有锁/SQLite 元数据效果，因此不能把整个控制命令称为零文件副作用。

本包将原 H execute 可信终态与 source-bound proof 保存为单独证据，以便 root 审阅一次明确改名的 local fallback 是否有充分依据；候选没有授予这种 fallback，也不替 root 批准它。旧 cloud reservation、partial upload 与退休仍独立保留。
