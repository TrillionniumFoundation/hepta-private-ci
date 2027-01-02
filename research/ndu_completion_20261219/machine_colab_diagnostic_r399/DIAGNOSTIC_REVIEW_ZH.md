# Machine32 Colab 原 OSError：只读诊断与精确原件接合

## 结论和实际范围

原始调用的失败范围已经明确：原 adapter 在完整输入归档的 32 次分块 PUT 均返回之后，进入整件读回验证，随后收到 builtins.OSError。原阶段记录没有进入 science_wrapper_execute。完整日志、原请求载荷、捕获源码身份和精确纳秒已由独立纯标准库 verifier 接合：首次实际 812 项检查通过，零候选源码导入、零模型调用、零远端进程启动或科学重放。

这不等于“原科学已成功”，也不是可重发或释放资源的凭据。原 normal 记录仍是 RECONCILIATION_REQUIRED / run unknown，submit_attempts 为 1，cloud_execution_stopped 为 false。完整源码给出的局部控制流结论是：本次所记录的 _stage_private 异常发生在后置 science_wrapper_execute 之前；这份阶段日志不自行建立所有外部进程的当前静止性、未来停止性或任意其他调用的历史事实。

原 OSError 只保留类名，没有 errno、message、traceback。现有原件不能把它唯一归因于磁盘满、文件大小限制、网络或其他 I/O 原因。没有为了取错误而重放任何阶段。

## 固定身份

| 项 | 原值 |
| --- | --- |
| normal request | ndu-r399-machine-mix-282018-colab-qiqian-v1 |
| provider key | hc-ea16805e83c5f01d1f9256abe060da8ae7690de9 |
| adapter job | 672ee637-b169-44e6-996f-f9704914b686 |
| endpoint | m-s-usw4a3-nfo7ankq3r1r |
| kernel | 3e155ced-0fc9-4670-9312-fcc387f19acd |
| session | 5c901496-2ec8-4b45-9bff-dba70cb2e351 |
| original execute H | rog / 1a2d3f9b4fd-5600-3331 |
| source | 247496 B / 4d0ab2aa70c3efeb1a38449616fc7812a8f6370ace46dbabfed94704dbad7a4e |
| intent digest | f3428f23097b0a89875b43ff3fc59aa042a8d85ddbccd44078cafd61db77a0fe |
| submitted payload | d628c2f02f245ab8ac37b80ca54785992f68ef597e9553997492f9ab7e02d446 |
| original input archive declaration | 8158259 B / 579f06dc5697e0befa9bbbe9f0069274051eb46e6b2e9b939ceeb2418fadcece |

原科学 source 仅作为保存文本读取并重建提交载荷；没有 import、AST、exec 或模型执行。六个输入的声明、总量 8156017 B、单件上限和合同相等已核，本报告没有声称重新读取六件 Tensor 内容。

## 保存数据的独立校验

VERIFY_JOURNAL_EXACT.py 为本次新 verifier，18380 B / f18c502c37fe34751609c51783a1bdc7f420556ceb9357482662c41f97c477a6。只读取三件已保存输入：原 READY 包、完整早期 checkpoint、原 scientific source 文本；不导入这些源码。限制为 CPU 10/15 s、AS 256 MiB、FSIZE 8 MiB、NOFILE 64、alarm 30 s。

首次执行 exit0，完整报告 JOURNAL_EXACT_JOIN.attempt1.json 为 115238 B / 5a1c5411f9d03028b80d91f77b7990bc8ee99ed1f28b17e42e1e6ab5cb5703f7；812/812。

核验包括：

- 原日志三页的固定路径/version、连续 offset、每页 SHA、完整 EOF 以及整件 138379 B / 527810b29ae03a222910af586b642dccbae1e8cdf63324d8dffc37d7721edc58。
- 原 execute 两页 stdout 的 bytes_hex/text 全等、连续 offset、17394 B 全字节，以及两页 stderr 均为 0 B/EOF。原 H terminal 状态由根持有，本 verifier 未凭缺失状态文件自行构造终态。
- 两个包的全部成员 pin 与共同成员逐字相等；原 source 文本 pin；provider key 从原 request ID 派生；完整 intent digest、private contract、profile/runner/capture policy 连接。
- 从原 source、原 artifacts、600 s wall、adapter_schema 2、原 private inputs 和 capture policy 重建 submitted payload，精确得到 d628c2f0…。
- 所有 100 行严格无重复 JSON key，规范编码逐字相等；全部 record_sha256/previous_sha256/ENTER 引用相等；49 个记录到的调用各有唯一 RETURN 或 RAISE。
- 原 observed_wall_ns 与 observed_monotonic_ns 都以 Python 整数处理，无 JavaScript 浮点重编码。报告另外用十进制字符串留存全部 100 行时间；首 wall ns 为 1798852716668163173，末为 1798853611051229962。

原日志 version：
66306:33950249:138379:1798853611050415865:1798853611050415865。

## 第一次错误的准确位置

| 行 | 原事件 |
| --- | --- |
| 6–7 | prepare_execute ENTER / RETURN |
| 19–82 | 32 组 archive_put ENTER / RETURN |
| 83 | archive_readback_verify ENTER |
| 84 | archive_readback_verify RAISE，builtins.OSError |
| 85 | archive_upload RAISE，同类错误 |
| 86 | refresh_error_observed，builtins.FileNotFoundError |
| 87–88 | provider_disconnect ENTER / RETURN |
| 89–100 | 三组正常 provider open/disconnect 尾部 |

32 PUT 的有序区间为 290728066427 ns；readback ENTER 到 RAISE 为 14925855559 ns；首次失败到 refresh error 为 754488999 ns。这里没有用舍入后的 JSON 数字反推时间。

PUT RETURN 意味着已保存源码调用没有抛出错误，不等于远端完整 ZIP 已经通过 SHA。整件远端归档的字节/hash 验证正是这次失败的步骤，必须保留这种区别。

## OSError 能确定到什么程度

原 hepta_colab.py 为 66082 B / 491247ea4b3c57d1df63227badc12176eb8567ad290e10d3a829e2b06fe44756：

- upload_private_archive 每个 256 KiB 分块仅调用一次 PUT。32 次返回后，verify_readback 调用同一路径的 read_bytes，再比对长度/SHA。
- read_bytes 创建本机 TemporaryDirectory，SDK ContentsClient.download 先 GET content=1，再解码并写本机 content.bin；最后读取该文件。GET 使用原 10 s/30 s deadline 和 wire cap。
- 非 2xx 通常转为明确的 IntegrityError；404 明确转为 FileNotFoundError。原失败记录为 OSError，但这仍不足以从多个可能的本机或底层 I/O 操作中恢复具体 errno。
- stage_upload_diagnostics 只在 PUT 异常分支记录错误数字，不覆盖本次 GET/readback 异常；不能把不存在的 PUT 失败诊断当缺页继续搜索。
- Ledger.problem 用 COALESCE 保留首个 error_code。因此后续缺 status 的 FileNotFoundError 不会静默覆盖最初 OSError。

根提供的原 execute H 请求没有显式 FSIZE；其继承值或 worker 默认尚未取得独立事实。CPU600 的 4 MiB FSIZE 明确只作用于将来的 Colab scientific-child-process，不能把它等同于 ROG 控制器限制，更不能据此宣称 EFBIG。原本机归档已有完整 8158259 B 声明/阶段校验；不以大小猜测取代原 errno。

## 正常 stage-inspect 与来源说明勘误

唯一正常观察请求已交根，由根原样一次派发：

/home/qian-qi/.local/bin/hepta-colab-account qiqian manage stage-inspect
--key hc-ea16805e83c5f01d1f9256abe060da8ae7690de9
--job-id 672ee637-b169-44e6-996f-f9704914b686

原 request 485 B / d180186812831ac28164125c9338f7f3314215db83678365be4a04a3c171e261；H key ndu-r399-machine32-original-stage-inspect-v1；240 s、MemoryMax 1 GiB、CPUQuota 100%、nice15、固定 cwd /home/qian-qi、stdin 空。本代理没有另外 dispatch。

根报告该原 H rog/1a2d4224ef8-5600-366a 已 terminal0、full/durable、双 EOF，stdout 2470 B / b0679df03c4c3d98ccb4549f77620cd4076e3004c54c195f7f61857582d21ace，四对象均 ABSENT_THIS_READ。这个段落明确是根转述；完整原 H 对象由根保存，并非这份独立日志 verifier 的输入或自产结果。

原 READY 包误把 base release 的 observer 10001/80b74…作为实际 control observer，并把 stage suffix 写成旧 .private-inputs-v1。该原包保持不变。补件 fc16370d545a53866da24e1d87bc4fe24ed5b956 保存完整两版、原 read 回执、精确 diff 和勘误。

实际 control stage_observation.py 为 10676 B / bb5baa8969a53aa2b9b64d3b2c84b0803f247da99f365a4adbd7ca8ed1abed7b。它按原 CPU600 schema 选择 .private-inputs-cpu600-v1；实际 colab_private_cpu600.py 16064 B / 1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9 的 contract(payload) 也明确产生相同 suffix。observer 先调用该 protocol.contract，再断言 str(stage) == plan.stage，才开始 provider 读取。

所以实际四个对象为：

1. /content/hepta_jobs/672ee637-b169-44e6-996f-f9704914b686.private-inputs-cpu600-v1/claim.json
2. 同 stage 下 inputs.zip
3. /content/hepta_jobs/672ee637-b169-44e6-996f-f9704914b686/request.json
4. 同 job 根下 status.json

实际正常请求没有用错路径，也未因勘误被修改或重发。当前四次缺失与历史 PUT 返回是两个不同时间的事实；现有原件不给删除、reset、迁移或其他原因。四个对象缺失不是 typed endpoint-absence，也不是可释放或恢复执行的许可证。

## 已查正常恢复门的适用范围

| 已安装相关机制 | 本任务适用性 |
| --- | --- |
| 原 inspect / collect | 原任务仍 unknown；collect 需要真正终态原件，不产生恢复执行权限 |
| stage-inspect | 适用只读身份观察；已由根唯一实际调用，不改变 ledger/provisioning |
| 旧 stage continuation / failure gate | 固定 source family 和 PUT 失败模式不覆盖当前 adapter491247 / runner2943 的 readback 失败 |
| 通用 stage_absence_control | 明确要求 profile.resource_contract is None，且依赖旧 validate_absence_failure；当前 CPU600 profile 不满足 |
| CPU600 stage-plan/close/inspect-close v1 | 固定 adapter88cd82 / runner80b946，并要求成功 PUT 前缀后 archive_put RAISE 与对应 PUT 诊断；当前两项 source pin 和错误位置均不匹配 |

CPU600 close control 15812/f69f62bc…与 contract 28121/bfc2c8f5…已全文读取；该机制有真实 manager/normal 维护写入及最多一次 unassign 权限，不是可无条件调用的只读探针。没有为“试试看”调用这些不适用入口，也没有放宽原守卫。

这份交付没有提供一个可直接执行的科学恢复命令。它关闭了错误阶段定位、原字节/请求连接、实际观察路径和已查门的适用性问题；尚未关闭原任务的正常资源收尾及输出恢复。若另有已注册、明确覆盖当前源码和 readback 失败的恢复机制，须先取得并核对其真实合同；此交付不授权创建旁路、改权限、重设账号、改原 key 或启动 ROG 后备。

## 保全和运行事实

原诊断 checkpoint 5453cebef7bed511ce10cec1cf4b5b5d4fb00f4f、原待审请求包 748094cbcbf6a2ef56d75ad625dfff4d46f7aec4、observer 勘误 fc16370d545a53866da24e1d87bc4fe24ed5b956 均已完整 Git 回读。完整原页保留在 checkpoint，不会仅保存摘要。

本地材料化曾有一个 exec 在 1 s 返回 session63101，驱动先把“未取得 exit_code”报为写入未确认；随后只 poll 原 session，取回真实 exit0 和 45000 B 原写入完成，再从下一偏移继续。没有重复该写入，完整文件最后 pin 通过。原返回及 poll 一并保留，不把它记为远端或科学失败。

全部新增文件位于独占 /home/agent/ndu-r399-native-recovery-v2/machine32_colab_readonly_diagnostic_v1。未改任何远端源码、配置、权限或 ordinary Git ref；未读取凭据文件。所有当前研究/模型原件保持原样。
