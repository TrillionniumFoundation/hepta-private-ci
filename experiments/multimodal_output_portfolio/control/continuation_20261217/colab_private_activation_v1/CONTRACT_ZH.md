# Colab SDK 源码观察、completion 激活与原 roundtrip probe

本包是 ROOT 可审的下一步操作准备。作者没有派发 H、调用 SDK、读取凭据、分配云资源、执行 probe、写入 live 入口或更新 ref。冻结产品 74a4871feadf3584ee14bcf3b920feefa710d03b 不改；49 个产品 payload、已有账号/session/busy/ownership/idempotency/授权检查不改。

## 1. 已有正常 completion 与未完成的激活条件

原安装 job `1a2918f56ee-774e-af35` 的 failed/124 历史保留。独立 completion job `1a291eeff84-774e-b56d` 的新正常 terminal 为 succeeded/exit0、无 timeout/retry、完整持久日志；回执报告保留九件、补齐37件、三 staged 后像、live 写入零。正常 stdout 末行 `completion_task_namespace_verified=true` 已与同一 job 的终态联合核对。回执的 `complete` 早于最终 namespace 检查，因此不能单独作为激活依据。

这里核对的是保存的完整回执、输入、正常 terminal 和原 stdout 字节，不是再次读取远端46个文件。completion 的旧源/四个 preimage/完整 namespace 校验属于其已固定执行闭包。最新 live 身份仍必须由 ROOT 在每次实际切换前按正常 file_info 观察；本包不把 b56d 时的 stat/version 当作现在的 version。

已正常 Git 取回原 completion renderer `ee24039acbe5d55f35e18156d3d4d76635ab7cd5`，5521 B / SHA256 `47b84fb24c47da1c50566db36974c9ccd433299436dd4bb9952e7d789b6d6aa4`，和原 binding `83f5331236f0859ba4849fa6ba014175aa5b9ac2`。二者原字复用。此前 ROOT 导出的5136 B版本是更早的 install renderer `e529128e…`；该导出差异作为恢复记录保留，不用它渲染 completion。

原 renderer 仍只做本地数据渲染：完整检查 completion schema、SOURCE/INPUT、task、9+37、旧 job 未重分类及三 staged payload，要求三项新 normal file_info 的全 SHA/size/mode 与旧 preimage 一致，再逐字复制 opaque version 生成 `data_base64`/`expected_version` 请求。它不声称核过 normal terminal，不提交请求；ROOT 的正常终态和最终 stdout 审阅是外部明确条件。任何 preimage 变化都停止，不覆盖或降低 schema 门。

## 2. 新增的 SDK 源码读取任务

`sdk_source_readiness.py` 是本包唯一新执行源。它通过已有 `/usr/bin/python3.14 -I -S -B -u` 运行，只使用 stdlib，先核自身与 INPUT SHA，再核系统解释器和已配置 Colab SDK venv 解释器解析后的完整 SHA 均为 `52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`。允许解释器沿原可信 SDK 链解析；SDK 普通源码/配置必须正常 regular 文件、无 symlink、稳定 stat、当前用户或 root 所有且不允许组/其他写入。

它从已冻结 release-map 的 SDK venv 根读取 `pyvenv.cfg`，按该同字解释器的 major/minor 确定 `lib/pythonX.Y/site-packages/colab_cli/contents.py`。这个通常 venv 布局须在实际读取时成立；缺失、不同目录布局、身份变化或权限异常均原样失败，不猜另一个安装、不装包、不修改 SDK。

源码读取器保存完整 `contents.py` 原字和配置原字，用 AST 提取唯一 `ContentsClient` 的 `__init__`、`upload`、`download`、`_request` 原定义及显式参数。只检查普通未装饰实例方法能否接受当前调用所需位置参数：构造时一个显式参数、upload/download 两个显式参数、_request 两个显式参数。找不到方法、装饰器或必需 keyword-only 等情形保留完整源码观察并返回非零，供 ROOT 核实；这不是 SDK 的动态函数绑定证明。

它不执行/import SDK 源码，不初始化 `OfficialSDKProvider`、Contents 或 Client，不读取 accounts/keyring/token/session/journal，不请求网络，不起子进程，不触碰 release 或 live 入口。`all_required_call_shapes_accepted` 只表示保存源码的静态调用形状，`runtime_interoperability_verified=false`、`account_readiness_observed=false` 始终保留。实际上传行为仍须正常 probe。

固定新 source 路径与 create-only 输出目录均为 `ndu-colab-sdk-source-readiness-v1`。正常 H 请求60秒、256 MiB、CPU100%、nice15；内部单进程45秒自 alarm、CPU20/21、AS256 MiB、单文件 FSIZE1 MiB、NOFILE64、CORE0。正常 H 请求与内限分开记录，不以请求或 RLIMIT 冒称已观测 cgroup。没有模型进程或云子进程。失败可无最终 report/manifest；不自动重派。

成功五文件为 INPUT.original.json、SDK_contents.original.py、SDK_pyvenv.original.cfg、READINESS.json、MANIFEST.json，逐件 create-only/fsync/原字读回，最终 namespace 恰五件。cap 合计1,368,064 B；每文件 cap 详见 BUDGET。控制 stdout 只报完整/形状布尔，不打印 SDK 源码或凭据。完整 SDK 源码是本次待观测依赖，不伪填其已知 hash；ROOT 可据实际结果冻结该依赖。

## 3. 三入口的受控切换

三入口按原顺序单独切：hepta-colab-account → release-map.json → hepta-compute。前三个旧 SHA、对应 staged SHA 和路径完全沿原 binding。新 dispatcher 与旧 map 的静态兼容性沿已审旧接口；历史 job release/runner 归属仍保留。没有 daemon 改动、依赖安装、凭据迁移或新授权语义。

ROOT 可在激活前运行上述只读 SDK 源码观察；该任务没有账号连接。ROOT 核完正常结果后，对三入口获取最新 normal file_info，再用原 renderer 生成三个独立写请求。写入不是多文件事务：任何拒绝、失败或未知后立即停在该操作，保存原 id 和实际状态，不自动重写/回滚。每个成功写还应正常读回期望后像；全部三个身份齐全后才进入正常 probe。

`ACTIVATION_FILE_INFO_REQUESTS.json` 只是正常读取参数列表。本包没有填造新 version、没有渲染实际 switch 请求，也没有要求额外用户授权。未满足的是当前正常状态证据，ROOT 已有的执行授权不因此被撤回。

## 4. 复用原4 KiB私有 probe

保留原 `private_roundtrip_probe.py`（Git `c9e5880facab2e0e23bf2174ffe79178bb0496a6`）和 request ID `ndu-colab-private-roundtrip-v1`，不用新源码、新 fixture 或新策略。manifest 原字 Git `46c5ecd7b5f4855115021cba1aa857e81cd66012`，fixture4096 B / SHA256 `319f1409f4c7645a2f72cde2b6c0945ef42f8fa65f201d853ef95404338d8733`。原三条 create-only 请求、plan/execute/inspect/collect 全部引用已有冻结对象。

原 plan 显式 `provider=colab/account=sunfo/accelerator=cpu/timeout=60`，不是 qiqian，也不复用未绑定 runtime。sunfo 是否仍 ready 只能由 ROOT 正常 plan 的实时账号检查决定。无自动换账号、不把当前 active session 视为任务可拥有、不新增 authenticate/allocate 直通入口。plan 若返回已有同 request，仍按原不可变 intent/ledger 处理，不据此重新执行。

首次正常 execute 才经原 task-owned provision key 分配/绑定并完成一次整包 private upload、readback、同 kernel runner/子进程执行。输入仍是真正 private declaration，未转 public，也未通过旧64 KiB控制消息分片。后续 inspect/collect 只观察原请求，未知不触发新的执行。

probe 的代码只核4096字节原件、before attestation、自己的 PID/资源 receipt/实际 RLIMIT/affinity/nice，输出 roundtrip 和 PROBE.json。原子程序不接触 SDK 或网络；same kernel/session 的真实性由正常 provider 固定绑定与原 collection 共同承担。after-child attestation 必须来自 child 已停止后的正常 carrier，不由 probe 自填。正常 collect 必须保留完整 outputs、原 manifest、两 reserved receipts、同一请求/account/kernel/session、最终状态及资源释放结果；release-pending/unknown 仍独立报告。

远端原 profile 为 CPU45/46、AS≤1 GiB、单文件4 MiB、NOFILE64、CORE0、one-CPU affinity、nice≥15、wall60秒观察窗。它没有 cgroup 或总进程/总内存/总CPU保证，parent/kernel/upload 不在 child 限额内。此 probe 只证明本次文件通道与进程契约；不证明 Torch、数值一致性、训练能力、硬1 GiB组限制或科学收益。

## 5. 审阅和出版范围

本轮作者只执行本地独立字节/JSON/静态 AST 检查，不运行新 readiness 源、原 renderer、probe、SDK 或生产模块。完整 Git 来源、实际 completion/terminal/日志原字、十二个源码还原及恢复差异均列索引。旧 failed124、历史 mock、当前 completion 和未来实际 activation/probe 是四个不同事实域，报告不互相替代。
