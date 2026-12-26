# 当前 Colab / Kaggle 阻断：已安装公共源码窄审

## 结论

Root 已报告两次原 `hepta-compute evaluate` 都完整 H0，但候选均 authenticated=false、ready=false：Colab 返回 AUTH_KEYRING_LOCKED；Kaggle 返回 HTTP_ERROR。本次未重跑 evaluate、认证、网络、分配或任何模型。H0 只表示评价命令返回，不能等同账户已准备好。

1. Colab 的当前错误有明确本地交互前件：原 SecretService collection 仍锁定时，当前 helper 在读取凭据与打开 OAuth 浏览器流之前主动拒绝。需要用户在原 ROG 登录/桌面会话中正常解锁该 collection。直接重复 authorize 仍先经过同一锁检查。
2. Kaggle 当前 HTTP_ERROR 的具体 RPC/status 在普通底层入口可见，但 evaluate 的异常投影会丢掉这组 HTTP 字段。因此不能据顶层 authenticated=false 推断凭据无效，也不能将它等同网络连接失败。下一步是 Root 单次使用既有 account launcher 的 batch quota，保存安全 error.details；无需修改 runtime。
3. 本次完整取得 16 个固定普通文件、384,534 B；首读/末次 file_info 的完整内容 SHA、长度和版本全部相同。没有访问 accounts.json、凭据文件、keyring item、cookie 或 token。没有运行任何宿主命令。15 个公共源码/安装 manifest 原字保存在 SOURCES_PUBLIC.json；release-map 只交当前路由投影与原全文件 pin。

文件 ID S01..S16、完整宿主路径、版本、SHA 和最后 metadata 均见 SOURCE_READS.json。下列行号指完整原源，不是节选生成的行号。

## 当前实际入口与路由

S11 的普通 evaluate 分支 exec 固定 SDK venv 中的 Python -I -B，再调用 v23-readiness-diagnostics-29c21622-v2/bootstrap_fixed.py compute。S01 验证该固定 release 的 runtime-files.json 和其 23 个绑定成员；本审没有声称重新完整审阅这 23 个成员，只核本报告实际读取的子集及其 manifest 对应 SHA。

S13 明确把 qiqian:batch 路由到 ordinary-account-readiness-diagnostics-29c21622-v2/account_launcher.py（S14），再进入 batch-readiness-diagnostics-29c21622-v2。S10 是 bootstrap manifest 中保留的 trusted/account_launcher.py；它不是当前 qiqian 普通 wrapper 的实际目标，不用于推断当前 batch 行为。

S12 核 dispatcher 和 /usr/bin/python3.14 的固定 SHA 后，调用 -I -S -B。S02 从 release-map 选择：
- 当前 scientific/authorize：private-owned-encoder-v1。
- manage：readiness-diagnostics-control-29c21622-v2。
- 只对既有固定 job/status/read/fetch 使用另一个 observation closure。

S05 原 map 是 schema3，34386 B / 6993bbe1787e429c6c19584ac75a164e67f7b9c06969cb3dcee614eee995ccd2。只公开当前 source directory、Python 路径和文件 SHA；不公开历史 observation 的账户/作业列表。S07 是当前 manage 的直接完整实读。S08/S09 来自当前 scientific closure，SHA 与 control map 声明的同名文件完全相同；本审未额外读取 control 目录中这两个重复副本，也未执行 dispatcher 的全闭包验证。

## Colab：为什么需要原登录会话正常解锁

S09 L130–162 的 preflight_keyring：
- 只接受 Linux SecretService backend（允许原 chainer 第一 backend 的既定展开）。
- 经原 DBus 连接读取 collection.is_locked()；不读取或解锁 secrets。
- 原 _run_with_timeout 检查期限 5 s；locked=true 明确抛 AUTH_KEYRING_LOCKED。
- unavailable、backend 不符和超时分别是不同代码，不能由 locked 猜测它们。

S09 L286–303 在 auth.get_credentials 和持久 refresh-token 验证之前/之后都调用该 preflight。S07 L224–225 的 manage Backend 使用 non_interactive=true / open_browser=false 调用同一个 authorize，因此 evaluate 不会代用户打开登录或绕过锁。

S08 的原 launcher 将 XDG_RUNTIME_DIR 和 DBUS_SESSION_BUS_ADDRESS 指向当前 UID 的既有 /run/user/<uid>/bus。authorize 分支保留配置的 Chrome profile、expected email 与 login_hint，使用原 --loopback --open-browser；S09 L187–209 的 callback 绑定 127.0.0.1、动态端口、300 s 原 browser timeout。没有必要也没有授权改变 DBus、profile、权限或凭据文件来通过检查。

最小下一步骤：
- 用户在原 ROG 登录会话正常解锁 SecretService collection。
- 若已有有效缓存，Root 可一次调用原 `/home/qian-qi/.local/bin/hepta-colab-account qiqian manage inventory` 或原 evaluate 观察。
- 只有原状态要求交互授权时，在该用户会话执行原 `/home/qian-qi/.local/bin/hepta-colab-account qiqian authorize`。它会使用固定浏览器/账号绑定；不应把授权码、cookie 或 token 发到聊天。
- “解锁完成”“授权有效”“资源可用”仍分别需要后续实际原回执，本审没有填成功。

## Kaggle：HTTP_ERROR 的具体信息在何处丢失

S15 L107–109 的 batch quota 顺序为 transport.account() 后 quota RPC。S14 L11–43 覆盖了 transport 原 credential loader：仅使用 host-selected OAuth 文件，核 expected username，锁定刷新；必要时执行原 refresh RPC并原子保存刷新结果。它不会退回 ambient token、legacy token 或别的账户。

S16 L372–393 的 account() 在 OAuth load/可能刷新之后调用 introspect；成功后才返回 account。S16 L167–181 分别定义官方 refresh、introspect、quota RPC。

S16 L96–123、287–291 对 HTTPError 返回安全 allowlist：
rpc_action、http_status、可选 api_error_code/api_error_status、required_permission 或 denied_permission，以及 remote_effect_unknown。原 body 最多读取 64 KiB，只保留固定类型/完整模式匹配字段，不输出响应正文、URL、header 或 token；不自动 redirect/retry。

S06 L1009–1020 对 batch quota/readiness 只转发 error.details.failure_diagnostic。该字段来自 S16 L219–242、292–296 的 TRANSPORT_ERROR 分支；HTTP_ERROR 的上述独立字段不满足这一投影，故 evaluate 通常只保留 blockers=[HTTP_ERROR]。这是确定的源码可观测性限制，不是已证明的凭据或服务器根因。

尤其 S06 L1198–1200 仅在整个 batch quota 成功返回后才写 authenticated=true；即便 introspect 曾成功而 quota 后来失败，顶层 authenticated 仍保持初始 false。当前两字段不足以判断需要重新登录。

Root 可采用唯一既有入口：
`/home/qian-qi/.local/bin/hepta-kaggle-account qiqian batch quota`
完整 argv、建议有界外层和允许结果字段在 NEXT_EXISTING_OPERATIONS.json。这里保持普通默认 HTTP timeout45 s；建议外层 H180 s 独立终止，不把 urllib timeout 当整个 RPC/读体的硬时限。该命令可能按既有逻辑刷新并写回 OAuth；它不分配或提交 notebook。本 agent 未执行它。

先根据其真实 rpc_action、http_status、api_error_status/permission 和 remote_effect_unknown 再判断下一普通操作。没有数据支持现在改 scope、换账号、替换 OAuth、重放不确定 refresh 或新增 authorization 命令。本审没有猜造一个未从当前 parser 核实的 Kaggle 登录 argv。

## 预算、证据与范围

本审 H 仅使用普通文件 file_info / read_multiple_files / pinned-version binary_read。两大文件按固定版本分块全读（134515 与68749 B），各块 SHA 与全文件 SHA 全核；其余为完整 UTF8 读取。最后 16 个 file_info 全对首读 size/hash/version。没有跨文件原子快照、运行时 imports 或动态认证验证的宣称。

正文完整原字取得不表示全运行时重审：S06 重点核 public_readiness_failure、Launcher、probe/evaluate；S07 重点核 Backend、inventory/readiness、failure projection/main；S16 核原 load/account/HTTP path。其余 task/submit/retirement 逻辑不是本审范围。Source manifest 中未读取的 SDK/模块不自动记已审。

Root-reported两原 evaluate 的具体新 H ID/完整原件未在本审重新获取；状态只标为 Root 已报告。本审仅产生当前源码观察，不更新原账户状态。所有后续 CLI actual 均 null，allocation=0、submit=0、model=0、credential-value-read=0、normal-ref-write=0。
