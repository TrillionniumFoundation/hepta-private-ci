# 当前云认证阻断：原接口与可行恢复边界

## 当前事实

Root 报告原 hepta-compute evaluate 的 H 1a2b061ae42-d253-2bb78 exit 0，但所选 Colab qiqian candidate 的 authenticated=false、ready=false、blocker=AUTH_KEYRING_LOCKED。本次只读源码审查没有重新运行该命令，也未读取这份新实际原件。退出 0 只表示 evaluate 产生结构化观察，不能作为账户已认证或可分配的依据；原 base.probe 会捕获 RouterError 并保留 false candidate，外层 main 仍可正常返回。

本次读取 16 个不可变源码/文档/既有身份文件，422,049 B，首次与末次全文字节及 SHA256 全相同。仅分析认证的功能调用和权限边界，没有读取 token、cookie、credential payload、私有 keyring 内容或签名密钥；0 H、0 host 操作、0 云分配/提交、0 ref 写入。

## 1. Colab 锁定的准确源链

安装实读 account_launcher.py（734749457a7e5154df0cf685a5f4f0db98c591f4）L111–115 固定当前 UID 的 XDG_RUNTIME_DIR=/run/user/<uid> 和 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/<uid>/bus。L18–26 从原账户配置选择 keyring service，并明确禁用 legacy token 回退。因此不能把任意环境覆盖、另一用户总线、换 keyring backend 或旧 token 文件作为本次修复。

公开 hepta-runtime 固定 ref 4e0225bf4d426743ee800189d326e4d68fed0a59 中 authorize_colab.py blob 13e2902f5da09315dcb3821fe0b20efeee31e026，17,919 B / 2d4a8013e1645c4c46c646a5e9c941e10ecd9e00cadd265499de74ff18a878a9。该完整内容 SHA 与此前授权只读 release-map 投影里 private-owned-encoder-v1 的 authorize_colab.py 精确一致；这证明源码对应先前固定安装清单，不是新的实际会话资格。

其 L130–162 的 preflight_keyring：
- 仅允许 Linux SecretService backend；
- 通过 backend 原 preferred/default collection 读取 is_locked()；
- 不读取或解锁 secret；
- locked=true 就抛 AUTH_KEYRING_LOCKED。
L191、L230、L291、L298 均在实际授权/凭据访问前再做此门。重复 OAuth 或浏览器已登录不能跳过锁；不能从这个错误推出凭据不存在、token 失效或三个账号全部不可用。

已读代码没有提供非交互 unlock 子命令。合法恢复的缺口是：由原用户在其正常 OS 登录/密钥环会话中解锁同一受影响 collection，然后再经原接口观察。若确需重新 OAuth，现成入口是 /home/qian-qi/.local/bin/hepta-colab-account 的 [qiqian, authorize]，由原 launcher 设置固定账户、loopback、浏览器 profile 和 status 路径。它仍先检查 keyring，并在官方回调之后核账户/权限和原 OS keyring 持久化；只有其 authorized 输出才是授权完成。该交互动作本次未执行，不能由 source review 或聊天中的预期值替代。

解锁后的有限原观察可由 Root 使用：
1. executable=/home/qian-qi/.local/bin/hepta-colab-account；argv=[qiqian, manage, account]。
2. executable=/home/qian-qi/.local/bin/hepta-compute；argv=[evaluate, --provider, colab, --account, qiqian, --accelerator, cpu, --timeout, 600, --json]。
要求同一原 alias 的 authenticated/ready=true、blockers=[] 和原接口发出的 account_identity_sha256，再绑定 cloud v3 AUTH。原 Store/锁或官方 refresh 可能有既有局部状态写入，因此这里只称 provider-read-only 观察接口，不宣称零文件副作用。身份/授权若仍失败则保留该结果，不更换 key 或反复启动未决任务。

## 2. Kaggle 的两条既有路径必须分清

已安装 v22 hepta_compute_base.py（c50f50e4a540fb0a4a5abba6bb216827e0cfb1a0）的普通 Kaggle 路线仍经原 hepta-kaggle-account launcher。base.probe L1152–1168 调用 batch quota、batch readiness，并保留 authenticated、account_identity_sha256、submission_ready、notebook_scope_ready、submission_route 和 blockers。base.execute L1717–1754 在 effect 前再次核原账户身份；需要 private inputs 时沿原 input-prepare/input-advance Owner，随后才是原 submit。

历史正常授权范围 2485212dc1abe00ebcbfde15ec3f21ce974416f2 中 ROOT_NORMAL_INTERFACE_REVIEW（0fb7418b519a5e460ec55fdf53148c5d1b736bb8）明确允许固定 qiqian 的 capabilities/account/readiness/quota 原接口观察，且 no_new_science_job_authorized_by_this_review=true。它不是当前登录/配额/可提交实证，也不能处理或抹去旧 UNKNOWN job。

因此现成可提出、但本次未执行的普通观察是：
executable=/home/qian-qi/.local/bin/hepta-compute
argv=[evaluate, --provider, kaggle, --account, qiqian, --accelerator, cpu, --timeout, 600, --json]。
如果现有账号未配置、认证失败、readiness 失败或原未知写入仍阻塞，返回这些原错误；不删原账本、不重新提交旧未知请求。Kaggle 文档的官方 OAuth 流属于显式交互授权，其凭据仍由原 adapter 使用，本审不读取它们。文档通用能力不等于当前 installed Kaggle loader 或该账户 live 已通过。

另一个已安装的特殊 route 是 registered_completed_target_adoption。hepta_compute_adoption.py（bb0cc36645653b13ab08c97f8e29eadfb7468f25）L62–77 只在 (kaggle,tomas,cpu)、wall_seconds≤120、authenticated=true、且唯一旧 blocker 为 NOTEBOOK_LIST_SCOPE 时启用。它保留原 listing 障碍，只对一个注册完成 target 提供独立路径；不是删除 NOTEBOOK_LIST_SCOPE 或通用账号轮换。

此 route 的真实既有顺序是 plan → adoption-intent → 原 Mac hepta-kaggle-authorize → 原 ROG import-authorization → authorize-adoption → execute → inspect/collect。每个请求必须有实际已核 signed grant 和完全相同的 request/source/intent/target/cap；没有这些原件就不能宣称“已授权”。本审没有生成、导入或校验任何新 grant。

更直接的不可兼容点：extended_inputs_requested 检测 private_input_manifest、网络或外部输入引用；_adoption_record L187–189 对它们拒绝 ADOPTION_EXPLICIT_NETWORK_OR_INPUT_REFS_UNSUPPORTED。特殊 route 同时限 120 秒。因此它不能承接本轮 600 秒、13 私有原件的科学任务，不能借此绕开当前 Colab keyring。

## 3. 对已冻结 cloud v3 的影响

cloud_packet.py（0b5f26c4bfa1b49ab76227ec921f9cafbf4b370a）L200–204 的原 plan 明确 provider=colab、private-ml-cpu600-as16g-art96m-v1 及 colab-private-inputs-cpu600-v1；original_commands 和 context_from_router 再核同 provider、key、原 CPU600 context。cloud_admission.py 消费相同 Colab attestation/resource schema。现有 v3 不是 Kaggle 通用包，不能只换 provider 字符串或填一个 Kaggle digest 来通过。

首选保持已审 v3 和原数据/科学核不变，在正常同用户 keyring 会话恢复后重新取得真实 Colab account/readiness，再走原 plan→execute。若 Root 决定普通 Kaggle 路线且其实际认证/前置都通过，仍需另一个明确受审的 provider 外层适配及数值 qualification；32 科学模块可复用，但不能把当前 Colab CPU600 回执/云 epoch 当 Kaggle 回执。特殊 tomas 收养路径在当前硬合同下不可直接采用。

## 来源与未决事项

INSTALLED_ROUTER_READS.json 920565c062a3f7e2709a8afa80b968ff0e4567ab 记录此前安装源的完整读与首末版本；本次没有重新读取宿主。公开 manage_colab.py 的新 SHA d6049978… 不同于原安装投影的 a5ab4f50…，因此没有用其新行为代替已安装版本。README 仅作既有功能文档，安装精确行为以上述实读 blobs 为准。

旧 retained_key_lookup_v1/SUMMARY_V2.json 在给定历史 ref 的此次接口响应没有返回可用 content/blob，且代码搜索未定位；本报告未把它记作全文已读或新 UNKNOWN 结论。Root 既有未知 job 身份保持原状态。

本次结论：认证恢复需要原 OS 会话/原授权接口的真实操作；静态源码没有可安全自动替代该步骤的路径。普通 Kaggle 只读观察有既有入口，当前 live 资格与适配尚未证实；特殊 120 秒收养路线确定不适用于当前 private600 包。
