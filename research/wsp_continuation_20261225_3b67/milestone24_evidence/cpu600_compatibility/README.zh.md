# CPU600 原调用上传失败：源码约束证明与兼容校验

本批完成了**一次离线兼容资格：7 个 unittest 方法、91 项显式检查全部通过**。对固定原37行阶段链，control 和 router 两份校验器得到完全相同的源码约束证明：原调用在首块上传抛出异常后，未到达科学 wrapper。其后的一次独立只读查询确认，原任务仍为 `unknown`，提交次数为1，取消意图为空，尚无科学 receipt 或输出 manifest。

这是观测与恢复协议的工程证据。候选未安装，未调用正式 retirement、取消或重新执行；云端 partial upload 与 reservation 状态仍独立保留。本批没有模型、PMF、拟合、阈值扫描或其他科学调用。

## 真实执行记录

| 项目 | 结果 |
|---|---|
| 离线资格 | 7 unittest 方法 / 91 检查，0 failures / 0 errors |
| 旧60秒路径的对照 | 21 个原/新谓词差分检查；不替代尚未取回的历史完整测试集 |
| 输入监测 | 38 项 runtime inputs 在执行前后逐字身份一致 |
| CPU / 内部 wall | 0.814013134 s / 0.816645593 s |
| 峰值 RSS | 30,972 KiB |
| 限额 | 单CPU；CPU软10/硬15秒；AS128MiB；alarm25秒；外部30秒 |
| provider / science / ledger写入 / production源码写入 | 均为0 |
| 真实 provider inventory 观察 | 0；manager receipt 检查使用明确标注的合成输入 |
| 原始离线 RESULT | 24,119 B；SHA256 `0b8aef9dadee2a379be490c27f2a8d37e9917f155761c511fbe438e8be215e1e` |

后续只读状态补证是另一项有授权的工程观察，使用固定 job 一行、SQLite `mode=ro` 与 `query_only=1`。它没有读取账号、token、代码正文或其他任务内容；源文件与数据库的已观察元数据前后相同，授权器拒绝次数为0。其 CPU 0.023127876 s、wall 0.072393693 s，可信外层终态 succeeded/exit0。原始 RESULT 为2,122 B，SHA256 `780f3febc792ceedf427526b149d97f1874d0333d43e877dcf8f2572620fc80d`。完整时间和保留字段见 `READ_ONLY_STATE.public.json`。

原离线 fixture 仅重构校验所需 job 字段，不冒称复制了原数据库整行。只读补证在资格后独立执行，没有倒改原 fixture 或资格结果。读取到的 worker PID/start ticks 只是存储字段，没有检查当前 worker 存活，也不能替代正式 retirement 的 worker 门。

## 为什么37行可以闭合

原始24行前缀完成有限远端准备，然后第一次 archive PUT 抛出 `requests.exceptions.ReadTimeout`。上传函数重新抛出该异常，`_stage_private` 没有正常返回，外层转到 refresh/finally disconnect。源码将科学 wrapper 放在 `_stage_private` 正常返回之后；不存在 timeout 后继续提交科学的 finally 或 callback。

随后四段只读观察各为2、2、4、5行。因此总数是 `24+2+2+4+5=37`。最后一段新增一条去重后的错误观察，奇数不表示开放调用。新校验器核完整 canonical chain、原 payload/source、嵌套 ENTER/RETURN/RAISE、固定尾语言和异常类型，而不是仅取消旧的偶数检查。prepare 阶段确实运行了创建远端私有目录和 claim 的代码；本证明不把它描述为零云执行。

## 修改范围及拒绝门

新增 retirement-only CPU600 ABI 与 v2 evidence schema，绑定七份实际部署源码和完整资源合同。旧60秒 family、continuation 接受表及关键谓词保持不变；CPU600 不加入旧 continuation 权限。

拒绝菜单包含错源码、错资源/声明、第二次提交、取消、已有 receipt/manifest、截断或篡改日志、缺阶段、重排、开放 ENTER、science 事件、未知尾、嵌套异常不符、伪造 manager 证据、endpoint 仍存在、worker 未确认和新增执行权限。八个部署候选文件分属 control/router 两个闭包，另有一份相同 shared helper 供审阅。

正式退役还必须取得新的 scoped provider absence 观察、核原 worker 与注册 source closure、通过原锁/DB fence、保持原阶段日志前后一致。离线资格不授予这些操作。当前 installed source 与此前检索的 Git main 不完全相同，`CANDIDATE.diff` 只对应已保存的精确安装副本；未来接入必须先对当前仓库和安装闭包重新核身份，不能直接覆盖。

## 文件与可复现边界

`candidate/`、`CANDIDATE.diff`、测试源、`RUN_OFFLINE.py`、原 `PROTOCOL.json` 和静态核对记录均保持原字。`prefreeze/` 下证明和部署菜单保留执行前版本，其中“未执行”描述的是冻结时状态；完成事实以本 README 与结果为准。原 `FREEZE.json` 的未授权字段也没有事后改写，单次批准另见 `ROOT_APPROVAL.json`。

`RESULT.public.json` 是原结果的明确去身份投影；仅两个 proof binding 的四字段私有身份对象被替换为字段名及规范摘要。`ROOT_TERMINAL.public.json` 仅替换显示命令中的隔离绝对根路径。`READ_ONLY_STATE.public.json` 按白名单公开新的状态事实。它们不是重新执行的原件，也不是可以提交给 manager 的完整退休证据。精确转换、原/公开字节数及 SHA 在 `PUBLIC_PROJECTION_RECEIPT.json` 中逐项列出。

完整7/91菜单需要私有的原阶段日志、控制回执和精确部署源副本，公开目录并非独立可运行的生产安装包。完整私有归档保留原始 source、请求、失败观察、root 批准、输入、结果、工具终态以及新只读补证；不包含凭据，也未修改旧云任务记录。
