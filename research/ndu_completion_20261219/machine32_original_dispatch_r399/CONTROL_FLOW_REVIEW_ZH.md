# Machine32 原调用的异常屏障与科学派发范围

## 结论

在已保存的标准源码、正常入口和单次原子 claim 的执行语义下，可以严格推出：原 adapter job `672ee637-b169-44e6-996f-f9704914b686` 的这次获胜 `Engine.run` 调用，没有到达发送 science wrapper 的语句。

证明使用的是实际的正面异常事件：`archive_readback_verify ENTER → RAISE(OSError)`，随后与原 `archive_upload ENTER` 精确相连的 `archive_upload RAISE(OSError)`，以及该异常在原源码中的同步传播。未出现 science 日志只能作为旁证，不能单独产生这个结论。

证据支持的是“本次标准 claim 调用未到达该 wrapper”。它没有把旧 router 的 `RECONCILIATION_REQUIRED` 或 adapter 的 `unknown` 改成终态；没有证明整个账户历史从未运行同一工作负载，也没有证明 kernel、后台任务或物理资源已经停止。新 request key 本身不构成再次执行同一未知工作负载的理由。之前独立任务 v2 方案继续保持未派发。

本轮新增执行仅为本地保存数据的精确联结：初版因错误的观察时间归属断言失败，保留了完整失败；窄修后 652 项联结通过。没有导入或执行任何保留候选源码，没有 H、provider、模型、库存或生命周期请求。

## 原件与本轮结果

| 原件 | 完整身份 |
| --- | --- |
| 原 H 包 | 281864 B；SHA256 `08bd291c7669172c6edf3e9701511e15c742c40d7c612e9978e27f600368c4a9`；Git blob `151598261375e8367ac6ffdb58c74fe8bc24f385` |
| 原 H 包来源 | commit `e143803316c5fc7ada53354db22ea6c06d759381` 的 `machine_output_validation_r399/COLAB_ORIGINAL_RECONCILIATION.packet.json` |
| 原诊断完整包 | 1819761 B；SHA256 `70d6edf1a51f9219c7c96dfb34f9a655b56d6053f56c03e8ef16af04fb59bdb7`；Git blob `c8a00b203654e92f1258f69e95313fec99e4994e` |
| 原完整阶段日志 | 138379 B；SHA256 `527810b29ae03a222910af586b642dccbae1e8cdf63324d8dffc37d7721edc58`；100 条记录，49 个记录调用全部闭合 |
| 原 execute stdout | 17394 B；SHA256 `a559858b29bf5556942c79ddd0d11e5610af423398eea70caae6db5ec2078874` |
| 本轮最终 saved-data 结果 | `SAVED_JOIN.v2.json`，77557 B；SHA256 `04a69137ba66f249ae1bf80bd5772ec55bbf4cb3b8c3ad354b88abc26536109d`；652 项 PASS |
| 本轮首个 saved-data 失败 | `SAVED_JOIN.original.json`，55049 B；SHA256 `0ab76aeff2d2720c4364106260a7456e7e37dd7f075b4b2e3eb44731ff989e4a`；此前 624 项通过，下一项时间归属断言失败 |

最终 verifier 为 `VERIFY_SAVED_JOIN.v2.py`，19021 B / `afe778cd440db17bb162fac3f47e50ddcadfd823aa9e107188b22b6c78deed3e`。它只读取三件固定保存数据文件，使用 Python 完整整数解析纳秒、重复键拒绝、逐成员原字和 hash 接合；没有执行原来的 812 项 verifier。保留的旧 812 项结果作为有 pin 的输入参与接合。652 项是保存字节核对项数，不是新的科学资格菜单，也不是自动控制流形式证明。

## 1. 将异常连接到原执行

原 H 请求为正常 `hepta-compute execute --request-id ndu-r399-machine-mix-282018-colab-qiqian-v1`，原 H job 为 `1a2d3f9b4fd-5600-3331`，request digest 为 `b96817ae187c6d03c974ea62a4680e40260b7f6a4d4203a727993d0a5821fc67`。完整回执确认首次派发、未复用、退出 0、未超时、未取消、无自动重试，stdout 17394 B / stderr 0 B，完整且持久化，两流均到 EOF。

原正常返回的 `receipts.submit_local` 是 queued / submit_attempts 0；`receipts.run` 是 unknown / submit_attempts 1 / OSError / cloud_execution_stopped false。阶段日志绑定了相同 job、endpoint、kernel、session、payload、科学 source、profile、private contract、private protocol、runner 和 capture policy。原 `private_inputs.router_binding` 也与原 request 和 intent 全等。

正常调用的原子 claim 不是“日志只有一条”这一事实的替代说法。原 adapter 的 `Ledger.claim` 使用 `BEGIN IMMEDIATE` 和带条件的 UPDATE：只允许 `state='queued' AND submit_attempts=0` 的行转成 dispatched / 1，且只在 rowcount 1 时成功。只有获胜调用能进入 private staging。正常后继 run 如果看到非 queued 状态，就走 status；失败 claim 也直接返回，不进入 staging。此论证以前述正常 ledger 没有被外部重置或改写为前提。

原 100 条日志中，第 3 条是正面的 local_dispatch_claimed / submit_attempts 1；第 14 条是 archive_upload ENTER；第 83–85 条构成精确的嵌套异常链；第 87–88 条是该 run 的 disconnect ENTER/RETURN。它们全部位于原 H 生命周期中，纳秒以 Python 整数核对。

本轮纠正了一个重要的时间归属：

- 第 89–92 条仍属于原 execute 的 run 返回后正常 `observe_locked`。原 router 的 execute 明确在 run effect 后调用该观察，不能把这四条误当成另一 H。
- 第 93–96 条位于原 inspect2 H `1a2d4057b0a-5600-33e1` 的起止范围。
- 第 97–100 条位于原 collect H `1a2d407bc57-5600-340b` 的起止范围。

因此这里不是用相同 job 下任意一条较晚失败日志解释较早 run。原时间范围、唯一正常 claim、相同 payload/source policy、正常返回以及 run 后观察的源码顺序共同完成了标准执行模型下的归属接合。

## 2. 正面异常的严格控制流

完整原 adapter 为 66082 B / `491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756`。完整原 receipt sink 为 14626 B / `0d7a935f3ff89a6fdf796e14d2b2225ccca4a421115f283daf455528ed9504c4`。capture policy 是这两件源码的 pin，并不是从当前文件名猜测版本。

原 `Recorder.call` 顺序是：记录 ENTER；同步调用 operation；若 operation 抛异常，记录带原 enter hash 的 RAISE，随后立即 bare raise。日志保存失败被隔离，不改变原 operation 的正常返回或异常结果。

第 84 条正面证明 readback operation 抛出 builtins.OSError，enter hash 对应第 83 条；第 85 条证明外层 archive_upload operation 也以 builtins.OSError 退出，enter hash 对应第 14 条。它们的完整 record hashes 分别为：

- readback ENTER：`cb9080d319b373d208f44b5ce184ee04e58fd61f10abbc199f89e4e21e11c3da`
- readback RAISE：`b6efe93d2d7ff794537f2b778e08c46cfae82a878d51c49ae422c545d69ef5a4`
- upload ENTER：`d7314ad6469656d78c9aa052e7a374b32123f94cc3e5c8fbee317c05f9c32888`
- upload RAISE：`9c4830ab8b974786ca9f4c1b914a16952611d15bf48beb11715c6b4e96136a05`

原 `_stage_private` 在绑定 recorder 的上下文里同步调用 archive_upload，外层没有吸收其异常的 catch、重试或循环。该上下文的 finally 只恢复 ContextVar，不返回 suppress 标志。因此 upload RAISE 必须使 `_stage_private` 异常退出；即使清理本身又出错，也仍不会使它正常返回到后续科学派发。

原 `Engine.run` 中的顺序为：

1. 调用 `self._stage_private(...)`。
2. 只有正常返回，才调用唯一的 `provider.execute(job, wrapper, record)`，其阶段名为 science_wrapper_execute。
3. 同一个 try 的异常分支仅调用 `ledger.problem`；随后是 `_refresh` 与 finally disconnect。

因此在第 1 步发生本次正面异常后，控制流跳过第 2 步。该语句在完整原 adapter 中只有一处。`_refresh` 读取状态和产物、必要时发送取消标记；`close` 断开 SDK 连接。两者均没有另一条 science wrapper 派发路径。

这是源码的异常传播证明。它不以“日志中没有 science_wrapper_execute”为主要前提；receipt sink 会在保存失败后停止记录，因此单靠缺失日志本来不足以证明未执行。

## 3. 更早的 prepare、上传和回读没有提前派发该 science

原日志确实有 prepare_execute RETURN，所以不能把结论写成“没有调用任何远端 execute_code”或“submit_attempts 为零”。

prepare_execute 发送的是完整固定 CPU600 protocol 源，随后调用 `prepare_remote(repr(payload))`。protocol 为 16064 B / `1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9`。prepare_remote 验证合同、创建固定 stage 和 claim.json，并输出 scientific_child_started false。科学 code 只是 payload 字符串中的数据；preparer 不执行它，不创建科学 child，也不执行 remote_runner。科学 wrapper 虽然已在 run 中拼成字符串，但尚未交给任何执行入口。

upload_private_archive 的 32 次成功 PUT 通过标准 Contents 文件接口上传 ZIP。其后的 readback 是 Contents download 到本地临时文件再读字节与 hash；该路径没有传入 wrapper、没有 compile/exec 科学源、没有科学子进程入口。PUT 失败观察 helper 只在 PUT 抛错时调用；本次 32 次 PUT 均正常 RETURN，实际失败在后续 readback，不能套用专门的 PUT-failure close 条件。

prepare_remote 的标志不是本证明唯一依据；其完整源码行为也已核。只保留 OSError 类型，未保留 errno、消息或 traceback，故本报告仍不能确定 readback 的具体操作系统错误原因。

## 4. 源码身份与调用完整性的证据界限

这里采用一般的受信正常执行模型：原标准入口执行其已绑定源码，原 journal 和 ledger 原件没有被外部伪造、重置或替换，且没有另一个绕过这些入口的手工派发。这些前件必须写出，不能以 hash 链代替它们。

实际支持包括：`for_job` 先比较提交 capture policy 与实际 adapter/sink 文件 hash，重建 payload hash，再建立绑定 Recorder；原 Engine.run 又检查 runner 与 private protocol 原字。正面日志因此不是一个任意无版本日志。正常 main 使用默认 OfficialSDKProvider；正常 router 通过同步 subprocess.run 调账户入口；账户 launcher 用 runpy 进入固定 adapter。

仍缺少的更强证据必须如实保留：

1. 原 journal 没有 PID、TID 或 Engine.run invocation nonce。这里的同次归属由正常唯一 claim、完整 H 生命周期和源码顺序连接；它不是独立的线程级调用跟踪。
2. 原 router 保存的是 `safe_receipt(output)` 的 run 返回投影；完整账户子进程原 stdout/stderr/returncode 没有作为独立对象保留。不能把外层完整 H stdout 冒称账户 subprocess 的逐字原 stdout。
3. capture policy 核的是运行时读取的源码文件 pin，不是机器码或内存映像远程证明；没有证据允许排除任意恶意并发改写、monkeypatch 或手工 SQL 重置。
4. 没有覆盖整个账户历史、所有手工 kernel 操作或所有其他 H 请求的完备审计。不能从本次异常证明全局零科学执行。
5. 没有 provider 的任务停止或 release 成功回执。当前 typed empty assignment 只是一回有效列表的缺失结果，不能补造原调用的 stopped 终态。

在通常源码审计采用的受信执行前件下，第 1–3 项不推翻本次异常屏障定理；但若要求独立于这些前件的全历史或线程级不可否认结论，现有原件不足，必须保持该更强问题 UNKNOWN。新增一次 inventory 无法补回缺失的旧调用证据。

## 5. 对后续动作的直接约束

该报告关闭的是“正面 readback/upload 异常在已绑定标准调用中是否阻止后续 wrapper 派发”这一控制流疑问。它没有调用或改写正常管理器的状态转换。

旧 request/provider job 继续保留 UNKNOWN。无重放 execute/run/submit，无 ROG 后备，无 cancel/release/reset，无安装或放宽 guard。先前新的 v2 源方案也没有因为改名就取得执行资格。

如果要把本论证转成系统可消费的有限收尾凭据，需另做明确审查：凭据只能表达“这一正常 claim 尝试在 science-wrapper 调用前失败”，绑定原 H、原 job、正面异常链与全部 source pins；不得把它写成 runtime 已停止或历史任务已成功。任何对同一工作负载的后续执行仍需根节点基于此有限结论、未覆盖风险与正式生命周期作单独决策；本报告不产生该授权。

## 6. 本轮失败保留与同行边界

初版 saved-data verifier 错把第 89–92 条解释为原 H 之后的观察。在 624 个成功联结后，`later_observation_separated_from_original_H` 断言实际失败。原 H 和 journal 无错误。已保存初版源码、原失败结果、完整 exec 回包与窄 diff；v2 只改时间归属、相应说明及新输出路径，并核两项后续原 H 范围，最终 652 项通过。没有因此重跑任何远端动作。

首次本地材料化还曾多附一字节 LF，立即按原 Git blob/SHA 修正；之后 executor 重连使该 v1 本地目录消失。本次 v2 从已保全的完整 V8/Git 原字重新材料化，完整 SHA 和 blob 相等。旧缓存错误的字节数/hash及丢失观察单列于勘误，不冒称旧目录仍存在。

proof peer 仅作了纸面控制流复核：同意同步异常屏障定理，同时要求同一次 invocation 归属和 preparer/upload 不派发 science 的前件。peer 在这轮没有重读全源或原日志，不能将其纸面意见写成额外全源码接受。最终判断与原件联结由本报告负责。
