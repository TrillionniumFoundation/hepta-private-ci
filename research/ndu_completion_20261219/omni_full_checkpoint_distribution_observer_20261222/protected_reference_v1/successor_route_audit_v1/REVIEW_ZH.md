# 已知 ba1f 失败的 protected-reference 后继接线与云状态边界

## 结论

已完成源级最小接线：23 个科学源只替换 3 件，另外 20 件、30 个输入、原 worker/launcher/owner、3600 秒与 128 MiB 单件合同均保留。本包给出可重建的候选 freeze、完整映射和有待真实身份填入的正常命令模板；没有装配、安装、提交或运行模型。

新增 108 项 / 498 检查已由 Root 实际执行通过；它证明本地有限资格，不证明 GPU 当前可用或新云路径通过目录门。当前没有取得新云账号/配额/assignment/profile 或祖先属性观察，因此不能写成认证失败，也不能写成云恢复成功。

另查明一个可复现的入口不兼容：当前 installed hepta-compute 普通 Colab 路径只允许 600 秒，并未暴露 research-3600s-128m-v1 selector。不能把原 3600 秒任务直接交给该 plan 后声称已就绪。已安装 hepta-colab-account 的正常管理入口仍支持这个原 research 合同；后继应由 Root 在实际同账号、资源与 owner 绑定确认后沿该既有入口执行。[C01–C08]

## 1. ba1f 实际路径与已知失败

原 job 为 ba1f583c-63e4-4ce7-b696-0690e808472f。原 outer RESULT 的 science.command 明确记录 worker 的 --output：

/content/hepta_jobs/ba1f583c-63e4-4ce7-b696-0690e808472f/work/ndu_full_checkpoint_text_provider_cuda_copy_v1/work/evidence/science

对应新 reference 的既定规则是上述 args.output 下的 official_wheels/nvidia-cuda-runtime.reference-v1/libcudart.so.13。这里的旧 job 路径仅用于证据定位；新任务必须使用正常 runner 返回的新 UUID 根，不向 ba1f 的旧目录写入。[B01, B03, B04]

原 rejection 的 failure_rule 是 provider_cuda_root_owned_nonwritable_directory，阶段 official_reference_gate/open_components。它只保存了已通过的 /、/usr、/usr/local 三层；三者 uid=gid=0、mode=16877（目录 0755）。失败的下一层 /usr/local/lib 的实际 stat 未保存。provider 文件全字节、ELF 与映射匹配未完成。[B02]

| 事实 | 现有证据能确定什么 | 仍不能确定什么 |
| --- | --- | --- |
| 旧 worker 输出位置 | 原 command 和未改 worker/launcher 相互一致 | 不证明该路径现在仍存在 |
| 旧成功祖先 | /、/usr、/usr/local 的实际属性已保存 | 不能补出 /usr/local/lib 的失败 UID/mode |
| 新 reference 祖先 | normal runner/bootstrap 源码声明创建部分目录为 0700，bootstrap umask=077 | 创建参数不等于实际 UID/mode；/content 等既有祖先没有实际 stat |
| 原 bootstrap 环境 | Python、rlimit、源码/输入 SHA 与命令被记录 | 没有保存进程 EUID、完整 /content 祖先或新 reference inode |
| 原 30 秒诊断 observe.py | 有固定纯 stdlib 源，能说明计划读取什么 | 5e UNKNOWN 没有返回执行原件，源码不能代替 stat 观察 |

本轮没有查询远端目录。当前已有本地原件读回能闭合路径、旧三层 stat 和源码身份；不能从文件 SHA、0700 创建参数、空 inventory 或 release 的 FIXED_RUNTIME_NOT_FOUND 推出新目录安全或旧作业停止。[B01–B05]

## 2. 最小科学源闭包

SUCCESSOR_SOURCE_PLAN.json 列全 23 件的实际字节身份。SOURCE_FREEZE.candidate.json 保持原 hepta.omni.fulltext.freeze.v1 schema；它是待装配目标，不是已有完整新树的收据。

| 科学源 | 原 ba1f 字节 | 新字节 | 新 SHA256 |
| --- | ---: | ---: | --- |
| provider_cuda_copy.py | 10,038 | 23,889 | 236c974d62050b7ffe1be5529a0e4ae7ff3af539c19184cbb2a6e5fc08e49f2c |
| official_wheels.py | 25,405 | 27,177 | 84727366305f680d354cebb59e8b6f11ba33e4a6c28d77507abc6ef02c4e29de |
| loaded_closure.py | 43,063 | 43,742 | 6810943572013270fd0b7705c604c8626dc0d3338fbbc7ae962546d0ae431ef5 |

provider_cuda_copy 的 patch 父本是已发表的目录失败观察修订（6c0004cf…），不是直接把 6-hunk patch 套到旧 ba1f 10,038 B 源；映射明确保留该中间来源。三件新源已再次完整读回，与既定候选逐字相同。[P01–P03]

科学源合计由 255,856 B 增为 272,158 B，增加 16,302 B。输入仍 30 件 / 11,267,663 B。源码 23 + freeze 1 + 输入 30 + publication receipt 1 = 55 roles；原 builder 仍为 47 capsule members + 8 public assets。已知 capsule 源/输入共 935,302 B，另加实际 freeze 与 publication receipt 后仍由原 2 MiB gate 检查；压缩后的代码必须实际通过 262,144 B gate，不能把估计当实际结果。[B06, P04]

原 build_payload.py 与 bootstrap_template.py 可逐字复用。[B08–B10]相同内部目录名位于每个新 provider job 自己的 work 根，不需要为名字再改科学源。Root 仍须创建新 stage，完整核 23+30 字节，发布新 24 文件源闭包或等价完整来源映射，并取得原 publication_gate 要求的真实 normal-ref/ls-remote 回执。旧 receipt 的 source_publication/freeze 不能复用为新值。

本后继不合入 Dream 初态提取补丁、不变更 checkpoint、sampler、4 个固定 text 请求或 80 次最大 backbone forward；这仍是原完整 checkpoint/text 验证。不能据此宣称四模态训练或 NDU 全局策略已实现。

## 3. protected-reference 的准入没有放松

唯一成员来自同一个已经完整 SHA 核过的 2,243,632 B 官方 wheel tail；成员固定为 704,288 B / 96c42e41…，不发额外 wheel 请求。新函数先完整核唯一 ZIP 成员，再逐个 open/fstat 全部输出祖先，仍要求 UID0、无 0022、无 symlink；创建独立 0700 目录和 0444 普通单链接文件后，完整写入、fsync、读回并绑定新 inode。[P01–P03]

旧 installed reference 继续按原 known/identity/stat/close 合同核验；它与新 reference 是两个分别绑定的 inode，不能拿新副本替换旧 installed 身份。provider 固定路径仍须通过原完整字节、ELF、映射 backing 与重检。任何不合格祖先直接拒绝；不改 chmod，不迁往 /tmp，不以资格 fakeOS 的 UID0 冒充当前云属性。

原 HTTP 256 请求、5 GiB wire、8 MiB tail、128 distribution、32 MiB RECORD+reference 保留和 +1200/+3470 绝对期限不变。新增 704,288 B reference 保留与实际 write/read/close 逐项入原 journal；部分写入、首错、清理错都保留。额外内容缓冲界不是总 RSS 的证明，仍受原外层资源合同约束。[P04]

## 4. 当前正常入口与实际阻断分开

安装链已读：hepta-colab-account → 固定 dispatcher → manage-control 或 original/current job release。release-map schema3 的特定 observation allowlist 只含 5ca87196…，不是 5e92790d…；它只改变该特定旧 job 的 fetch/read/status 观察闭包，不阻止正常新 submit，也不授权读取 5e。[C01–C05]

同一入口的 Manager.create 原生支持 research-3600s-128m-v1；Manager.bind 保留原账号、provision record、固定 profile、专属 kernel 与原账本门。create 可能选择已有 assignment，此时 owned_runtime=false，不能因此借用别人的 runtime；模板要求真正的新后继 owned_runtime=true、runtime_submit_attempts=1、实际 GPU/T4/STANDARD，之后再正常 bind。若这些事实不成立，保留原返回并停止，不换 key 再试。[C05–C07]

当前 hepta-compute → v22 的普通 Colab validate_provider_intent 明确 wall_cap=600；只有独立 CPU owned-encoder 合同为1560。parser 只列 public-ML、private CPU600、private owned-encoder，没有原 research selector。3600 秒普通任务会在 plan 中触发 COLAB_PROFILE_WALL_LIMIT_EXCEEDED；选择其他合同会改变原任务，不能这样消除错误。[C08–C11]

REQUESTS.template.json 给出固定正常账号入口及 create/bind/submit/run argv 结构、相同资源数值、三个 artifact 名。尚缺的新 publication、payload SHA、同一后继 provision key/submit key 和返回 job ID 均显式为 required_binding，dispatch_ready=false。模板不是可直接派发的 H 请求，也没有猜原 5e 的 key/profile。

现时缺的是实际账号/研究 profile/资源 owner/目录证据，不是已经观察到新的认证拒绝。若 Root 决定正常 discovery，认证 SDK 可能刷新并持久保存既有登录；这不满足本轮“纯读、无 OAuth/云请求”的权限边界。本轮没有代为请求或要求用户提供 token。

## 5. UNKNOWN 的可读路径边界

原 5e92790d-ceae-4cf4-b47e-47f96a344d76 继续保留 Root 已确认的 UNKNOWN；本轮未读取其私有 ledger envelope。已有 empty inventory、一次 release exit2 和本地 HTTPError/FileNotFoundError 不能替代匹配的云 worker 停止回执。原 runner_sha256/profile_hash 没有在本轮读到的已公开 cloud_status_review 与 V6/V7/V58/V59 投影中出现；当前 installed release 不能自动当作这个旧 job 的原 release。[U01–U07]

下面调用效果针对当前已读 installed adapter；原 5e 的具体 release 绑定尚缺，不能把当前版本直接代入旧请求。

| 入口/函数 | 已核源级效果 | 对原 5e 的结论 |
| --- | --- | --- |
| dispatcher._ledger_runner | mode=ro、query_only、只取路由摘要，按原 runner 选 release | 路由核验；没有取得新的 worker 事实 |
| run status --local | 跳过 provider，但 main 先构造 Ledger，执行 mkdir/chmod/WAL/建表/可能迁移 | 不是严格零写入查询；只返回已有 ledger |
| run status | provider 可刷新凭据/会话；_refresh 写 ledger/cache，已有 cancel intent 时可 PUT cancel marker | 不符合本轮纯读要求；不能调用它假装无效果 |
| run read / fetch | 无已核终态缓存时进入同一 provider/_refresh；fetch 还写目标 | 原 5e 无终态 receipt，不能借 retained fast path |
| inspect-key helper | 只读原 key 的 ledger，核原 profile/runner 后返回公开投影 | 可读已存事实，但公开结果含敏感身份，须只投影；无新执行回执就不闭合 UNKNOWN |
| manage stage-inspect | 不构造 Ledger/Journal，但要求 private_input；仍会创建正常 provider | 普通诊断不自动在该私有 stage 合同内；且只核对象身份，不认证终态 |
| inspect/reconcile-unstarted-absent | 限于既定 stale-bound scope；reconcile 有 journal 写入 | 不能替原已派发 UNKNOWN 换身份或宣布未执行 |

关键终态合同保持：同一 job/payload/endpoint/kernel/session 的原 status.json；terminal 须 cloud_execution_stopped=true、cloud_process_group_alive=false，成功须 exit0；artifacts.json 与 status 的大小/SHA及完整 stdout/stderr 必须对应。仅发现文件、404、空目录或本地命令 exit0 都不够。[C03, C12]

因此，本轮没有找到**已绑定到原 5e、无需认证或控制写入且能提供权威新终态**的现成调用。只读原本地投影能补 runner/profile 绑定，不能制造缺失的远端执行回执。没有调用 UNKNOWN route，没有扩 allowlist、清空 ledger、重新提交或取消。

## 6. Kaggle 范围

当前 hepta-kaggle-account 的 ordinary batch 入口与固定 installed CLI/transport 接线存在；其 OAuth loader 可能刷新并落盘凭据。官方 exact-version/resume 契约强调：没有原 create-only SaveKernel 回执时仍 UNKNOWN，不能从同源 notebook 或404推断可重放。它不提供对 Colab 5e 的跨 provider reconciliation。[K01–K04]

当前 CUDA 后继固定 Python3.13.18、CUDA13 路径及原 Colab 资源/输出合同；没有保存证据证明 Kaggle 具备完全相同环境。未做 Kaggle 配额、鉴权、GPU 或目录探测，不将其当自动替代执行环境。

## 7. 下一步可直接审阅的对象与停止条件

先完成无科学工作的 23+30 字节装配与真实发布回执，再由 Root 绑定正常同账号 research profile。只有实际 owner 与准入门满足才提交唯一新后继；任一阶段失败保留首错与全部原件，不借新 key 重试。若新目录的真实祖先不满足原门，保存 observed_directory 的失败 stat，停止于准确路径；下一次修订须针对证据，而非降低 UID/mode 规则。

本包 0 H process、0 云 provider HTTP、0 OAuth/安装、0 AST/import/模型/LP、0 Git 写。文件读取和新审计文件创建已单列；旧 official 源、所有失败与 UNKNOWN 原件未改变。源码支持、108 资格、实际目录准入、完整模型输出是四个不同结论，仍分别标记。
