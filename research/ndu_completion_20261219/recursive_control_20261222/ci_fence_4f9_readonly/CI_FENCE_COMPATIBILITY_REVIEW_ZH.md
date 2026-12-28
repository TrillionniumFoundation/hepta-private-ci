# PR #8828：Fence required CI 兼容性独立审阅

## 结论

目前没有足够证据把任何升级或 runner 切换称为本次故障的已验证修复。保留原失败；本次不修改 workflow，不重跑 CI。

后续版本确有相关能力：官方 v0.16.0 加入 Azure Ubuntu24.04 的 hosted proxy / DNS resolver pair 自动核验；v0.18.1 有同镜像 first-step audit 成功。但原 service_addon 分类不能确定被拒绝服务就是该 pair，成功样本又明确 hosted_egress_active=false。因此“原拒绝身份→已修代码→受影响情形验证”尚未接合。

本审只做 GitHub 只读获取与保留字节分析。新 CI dispatch/rerun、H、测试、ref/PR 修改、对外 issue/comments 均为0。immutable 报告保存不改变 required checks。

## 1. 当前 head 与 checks

- PR8828 head：4f9fd71ab0332fe3efbc3e65098719ec19a8b9c6。
- base：a09f6a410113eea200c5d4651d1c61d8dc7e0fea。
- REST：open、draft=true、mergeable=true、mergeable_state=blocked；blocked 不能翻译成已证实代码冲突。
- 当前 head 的两次 check-runs 读取均 total_count=11、返回11、全部 queued、conclusion=null。
- blocking-ci run52250553607 的 Blob-size job161580787808、Codespell161580787792、scope161580787355 均排队；Architecture两个、CodeQL五个、metadata亦排队。
- 该快照不预测后续结果；旧 f607 失败不是当前4f9的一次新失败。未额外等待或反复轮询。

来源：[PR](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8828)、[当前 run](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52250553607)。

## 2. 原失败首因与后果

已完整取得原 job161517159159 的4469 UTF-8字节、52行；SHA256 771603a5999b7a012ba0424ef72b5adfa759165123b052cb5102771fc9027ec0。

| 项 | 原日志事实 |
|---|---|
| run / job | 52230514412 / 161517159159 |
| runner | GitHub-hosted；2.338.2；Azure westus3 |
| provisioner | 20261111.635；b8a594ea514ff44cadb5342986c68b1eac6e22ed |
| OS / image | Ubuntu24.04.5；ubuntu-24.04；20261129.29.1 |
| Fence | 6782d29c6b53c857e5a19ac0cc890169c4513bdf；v0.15.0；audit |
| startup phase | initial_inventory；readiness未成立 |
| primary code | local_control_inventory_unavailable |
| unavailable / attempts / bounds | socket_ownership / 1 / none |
| ownership_detail | observed_ownership_incomplete, identity_not_reviewed, tcp_socket_check_failed, executable_unverified |
| tcp_mismatch | loopback/service_addon/unreviewed_executable |

Fence在checkout之前拒绝。随后本地check-clean-worktree尚未落地，以及post hook缺active mount evidence，均是readiness失败后的后果。修cleanup、提前checkout或忽略post错误不能关闭首因。

日志没有认证后的具体service、executable、PID或unit。类别提示不能证明被拒绝者就是hosted pair，也不能据此断言恶意软件、凭据故障或网络allowlist问题。

来源：[原 failed job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52230514412/job/161517159159)。

## 3. 当前 required workflow 接线

已完整取回当前head三文件。范围是失败的mandatory Blob-size路径及同级mandatory checks；没有声称遍历所有条件性reusable workflows。

| 文件 | Git blob | 事实 |
|---|---|---|
| blocking-ci.yml | 93dda3815ed2388dcad366e255eee61f043a7a76 | mandatory blob-size-policy/codespell；CI required依赖二者 |
| blob-size-policy.yml | 7859e75ecb0b1de71d0131363a32f6ad6bb1512b | ubuntu-24.04；Fence首项；原v0.15.0 audit；再checkout |
| codespell.yml | 926c4f9780f75087a3cb8ad28cd3098ffe6c98ce | 没有Fence调用；不能套用Blob-size首因 |

scope和CI-required的ARM runner不执行这个Fence步骤。没有发现“误在ARM执行Fence”的配置错误，也不建议将该步骤移至ARM。当前Blob-size的runner标签与首步位置已符合上游文档；未发现可通过修一个误传input来确定解决的接线问题。

## 4. 官方后继变更：确有相关代码，不等于本例已修

v0.18.1 release明确列reviewed source 3e731bdbeb6f6fddb385bc523a3ed754bd19f3a3与complete Action fa69ef17b95e88d026d46a6a4f5428c375095cfc。不能把source commit或main当Action pin。

官方compare返回33个ahead commits。PR262将Azure Ubuntu24/26 hosted pair纳入自动检查；随后还有DNS响应、独立Unix socket隔离、保留Docker时的loopback检查。release/source不同历史使compare为diverged，这个状态本身不证明异常。

直接对照旧/new hosted_pair.rs：旧capture以uses_ubuntu26_layout为门，新版以supports_hosted_egress为门。两文件全文已取得，语义审查集中于capture/identity相关块与官方diff，没有声称逐行重审Fence全部安全实现。

新pair路径仍核两个服务成对、对应进程/control group、启动对象及持续身份。官方test-hosted-listeners是隔离网络中的合成proxy/resolver/control过滤器测试，不是本次被拒绝executable的记录。

来源：[PR262](https://github.com/openai/fence/pull/262)、[release](https://github.com/openai/fence/releases/tag/v0.18.1)、[旧capture](https://github.com/openai/fence/blob/6782d29c6b53c857e5a19ac0cc890169c4513bdf/src/local_control/hosted_pair.rs)、[新capture](https://github.com/openai/fence/blob/fa69ef17b95e88d026d46a6a4f5428c375095cfc/src/local_control/hosted_pair.rs)。

## 5. 官方 actual 的适用范围

| job | 实际pin/version | 原日志结果 | 有效结论 |
|---|---|---|---|
| 161552587923 / run52241748785 | fa69ef17… / v0.18.1 | Azure eastus2、Ubuntu24.04.5、image20261129.29.1；first-step audit成功，post evidence verified | 相同image/provisioner上的一个样本通过 |
| 同job hosted字段 | hosted_egress_active=false | 未启用pair路径 | 没有复现并验证原拒绝服务 |
| 161552587928 / 同run | fa69ef17… / v0.18.1 | Ubuntu26.04.1；image20261214.36.1；root visudo 5000ms超时 | 最新canary并非整体全绿；首因lockdown_command_timeout，与原socket-owner拒绝不同 |
| 157011969825 / run50869396207 | 18976cca… / v0.18.0 | 相同Ubuntu24 image；audit成功；hosted=false | 虽挂在v0.18.1 source checks下，原log实为v0.18.0，不计作v0.18.1 first-step |
| 157011970118 / 同run | 组装fa69ef17… / v0.18.1 | 相同Ubuntu24 image；audit成功；hosted=false | 发布制品观察/组装路径，不替代first-step同身份验证 |

完整原log均取得并缓存，pins列在SOURCE_OBSERVATIONS.json。Ubuntu24成功样本与原失败VM/region不同；image相同不是完整socket-owner身份相同。

发布source的checks total_count=153，本次仅取第一页100项；可见verify-release、finalize-release、candidate action-acceptance汇总success。未取其余53项，不宣称“153项全读/全过”。必须依据job内实际pin归类，不能只依据check挂载的source SHA。

来源：[最新24 first-step](https://github.com/openai/fence/actions/runs/52241748785/job/161552587923)、[最新26失败](https://github.com/openai/fence/actions/runs/52241748785/job/161552587928)、[发布first-step实际0.18.0](https://github.com/openai/fence/actions/runs/50869396207/job/157011969825)、[0.18.1组装audit](https://github.com/openai/fence/actions/runs/50869396207/job/157011970118)。

## 6. issue223 与 runner 支持

已读issue223正文和15条comments；issue仍open。维护者此前保留“原socket ownership原因未解释”的范围，最新comment也未给本次service_addon身份的确定修复。

固定fa69文档支持GitHub-hosted x64 Ubuntu24.04、26.04及ubuntu-latest；当前job已在其中。标签不保证所有宿主状态均可核实。没有找到换OS、self-hosted/container/ARM或改云即可关闭本例的验证证据。

官方排障把三段TCP字段作为拒绝分类，并要求保留首次失败；新runner成功不能确认旧owner身份。缺身份不能通过allowlist、加权限或重试予以承认。

来源：[issue223](https://github.com/openai/fence/issues/223)、[固定排障文档](https://github.com/openai/fence/blob/fa69ef17b95e88d026d46a6a4f5428c375095cfc/docs/troubleshooting.md)、[固定README](https://github.com/openai/fence/blob/fa69ef17b95e88d026d46a6a4f5428c375095cfc/README.md)。

## 7. 修复决策

本轮没有形成可执行修复patch：缺失原拒绝身份与上游修复的确定对应。没有另一个经本轮证据验证、保留全部Fence机制的runner配置可替代当前配置。

若未来官方证据确认PR262对应原拒绝者，Blob-size路径最小代码范围可以只有一个complete Action pin/comment改为fa69ef17b95e88d026d46a6a4f5428c375095cfc/v0.18.1。runner、首步位置、audit、零额外allowlist、失败/post-evidence语义与required fan-in全部保留。但这只是准确的潜在变更范围，不是当前已具充分依据的升级建议；没有应用或冻结候选patch。

已有排队run可继续按原身份读取；本次没有重新派发。不在Fence之前插诊断命令，不把新诊断路径当已修复。若现有证据不能恢复原被拒绝身份，当前结论就是兼容性blocker未关闭。

## 8. 不作外推

- audit健康报告不是block隔离成功：actual的protection_available=false与ready_observation_only原义保留。
- 不把本故障归因到项目Rust代码，不以本地Rust/science成功替代required CI。
- attempts=1不是安全重试许可；原身份拒绝不能自动解释为短暂网络问题。
- issue open不等于后续版本一概不可用；本结论基于本例具体身份接合缺失。
- 未声称遍历全仓workflow、全文语义审全部Fence源或检查全部153项。

## 9. 交付内容

本自然包保留报告、结构化官方来源与full-content pins、原failed job完整日志、两次当前checks原JSON、当前三份workflow原文。第三方完整源码/日志本会话缓存，报告给不可变URL与整字节SHA供定向复核；不使用搜索摘要覆盖固定版代码。
