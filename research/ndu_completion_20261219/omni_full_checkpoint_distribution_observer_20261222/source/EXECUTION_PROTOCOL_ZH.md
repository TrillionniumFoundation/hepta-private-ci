# PyTorch-only + fixed NVIDIA v1 执行与证据

本文件保留父版本历史段落；当前新增范围与覆盖的字段由末节明确限定。

使用正常官方 Colab research-3600s-128m-v1；维持一张 T4、私有研究输入、128MiB新单文件、8MiB stdout/stderr 与原输出清单。不得选 public-ml 伪装私有源码，也不把 private-owned-encoder 的专用资源合同套到此模型。
新distribution-observer-v1 job/key/完整 source freeze 与目录须明确记录；R1/R2已终态且release原件保留，R3旧key仍未确认released，独立metadata UNKNOWN不重交。R4/R5/R6均已真实失败并正常release，不能把R4未保存的nvjitlink版本补填，也不能把R6元数据选择异常写成缺包。新只读inventory资源已经正常release，不复用其job/key。R7/R8/R9原失败与正常release分别保持，不补填原R7路径；V3仅元数据候选未被用于替代真实模型。无自动账户轮换、重试或超时扩额。
正式科学输入为21源+freeze+30输入+1实际发布收据，共53普通文件。8个原公开小资产正常固定URL获取，45个其余成员通过小型代码 capsule；不包含 checkpoint 张量。
Bootstrap 维持同 PID exec launcher，起点不重置。所有源/输入逐字核验后才launch；完整22个science Git blob和实际ls-remote真实0须一致，不能拿connector fetch冒称ls-remote。
阶段时限全部相对provider起点：120/180/360/480/1200/2880/3400/3470/3490/3540/3580/3600秒，详见主协议。Owner真实wait、WNOWAIT核码、最终ECHILD与完整streams保持原实现，不隐藏launcher argv。
B整wheel流量门按HTTP body计<=5GiB，包含按实际版本解析的provider setuptools完整官方wheel；另有固定Torch554620639B、原十个固定小wheel和checkpoint16075690238B。setuptools不再作为新private安装。这些不是TCP/TLS实际字节；全部时间和实际接收量单列，最大带宽/时限不作成功保证。
B保留官方 RECORD<=32MiB，已加载闭包记录合计<=32MiB；单记录<=8MiB。overlay仅四个小普通文件，精确官方入口备份仅只读登记、绝不链接/复制到overlay；不把只读链接目标塞进归档。所有原字节/失败计数/模块与官方来源保留，归档本身仍<=128MiB。
真实worker成功需要完整官方入口/复用、官方加载闭包、四有限ABI、1260键及四整shard SHA、READY后四请求、全部前后身份、无锁存错误。计划退出码不是实际退出码；官方H terminal及双EOF与release分别收集。
首次失败就保留完整可得原件、traceback、部分HTTP body计数和资源观察；不改版本/阈值/科学目标后在原轮静默补跑。
执行源码和所有小证据以ROG持久路径为准，workspace可能重置；具体冻结源码发布并核对后唯一执行，不依赖 agent store。

## 本轮启动与组装约束

官方资源profile仍是原research-3600s-128m-v1；science-worker-nosite-v1是沿用的科学启动合同字段，本 alias-aware 修订由新 freeze/publication/目录区分，不注册或修改provider权限。官方bootstrap和launcher/pip沿原site-enabled边界，唯一科学worker的argv增加-S，保留-I/-B/-X新空pycache与全部原实参、时钟、Owner。
新provider普通工作根固定为ndu_full_checkpoint_text_distribution_observer_v1；三artifact名称不变。机械复用的30inputs逐件绑定R7原字节，stage_bytes仅按51项明确路径复制成普通文件；重新生成21source+30inputs的freeze须等于已发布预期。H传输候选目录不直接当运行source，控制sidecar不得进入封闭stage。
完整22项science内容/blob读回和真实固定ref回执后，byte-only builder才组合45capsule/8固定URL；原SOURCE_FREEZE、publication和receipt都进入53角色。源码计划不含future成功receipt或虚构provider UUID。
从启动/no-site来源门通过后继续原真实required imports、ABI/meta/四shard/四请求；不把imports-only称模型成功。阶段失败不得移除-S、改初始path、执行site或改环境救回本轮。启动记录/显式setuptools检查的费用全部进入同一3600s。

## 有限结果与本轮派发

派发前保留父 18 项 alias guard 资格与其有限范围，并核新三件 observer 的 6 项实际 RESULT、terminal/双 EOF、source freeze；新 loaded_closure.py=99daa274f821bfa23846c3bd71af15203ecf2d7702ee671cd5bd457800693e5d，official_wheels.py=5d3a4294e4915a436360c7b96ca348a293d6364717e2a73e1f530719c7b517a5，torch_overlay.py=de35313ebb911d415120fa5faa9af138b7e4a18e7c0c7c1a8a12a2a4a06bb67c。旧 guard 方法及其固定官方身份保持 AST 相同；不能把旧 whole-file 559b… 当成本轮 whole-file 身份。
byte-only build_payload.py 与科学 launch.py 保持父字节。它们消费完整 source freeze / 实际 publication receipt，不消费有限 observer 结果；派发者须先保存该外部结果绑定，不声称原 launcher 已增加新测试门。worker 的一个保存字段变化见主协议，所有科学准入未变。
仍以原正常官方 Colab research-3600s-128m-v1、原已授权账号和 T4 申请新独立 profile 作业。当前不作资源调用；现场必须通过正常资源准入，不能绕过未决 allocation、修改权限/限额、轮换账号或重复独立 UNKNOWN metadata 的 key。只有原 metadata 的正规观察可确定其状态，当前不推断已结束或释放。
本候选不是 Kaggle 通用包：严格 CPython 3.13.18/executable、目录、T4 和 RLIMIT_FSIZE 必须全部成立。Kaggle 只有在正常官方资源接口与该完整原合同实际匹配时才能使用；否则保持阻塞，另设经审候选，不能靠换 provider 放宽本合同。
正式 source 发布、22 项回读/实际 ref 收据、30 输入新字节复制核对和正常资源准入闭合后再构造最终 payload 与请求。未知的 future publication/receipt/provider UUID 保持空值；不伪造可运行成功身份。完整阶段 argv 和占位来源见外部 plans/REQUEST_TEMPLATE.json。

## PyTorch-only + fixed NVIDIA v1 的新执行身份

本次科学工作根为 ndu_full_checkpoint_text_pytorch_nvidia_v1；bootstrap仅改该独立 root 字面，builder 和原 launch/Owner 原字节。旧任务/root/artifact/UNKNOWN均不复用或覆盖；provider资源本身只由root经正常账号/owner接口决定。
本轮21源+freeze+30输入+实际发布收据仍为53普通文件，45 capsule+8原固定URL不变。新worker字段 science-worker-nosite-pytorch-only-v2 覆盖父节的旧字段描述，no-site基础检查不变。
执行前必须实际核40例标准库fixture的source/RESULT/H终态/双EOF及其限定范围，再以真实22 source Git内容/blob/正常ref和新receipt组装；资格状态在未运行时保持未运行，不在源码写预期passed。
stage/source与unit fixture输出分离；只有root正式publication/receipt两槽可填入已准备byte-builder请求。payload先发布回读，再由root提交新独立科学job；不得重发已失败17a00658或未知H1508a。
完整来源核验/B wire/compiler与观察全部计入同一原3600s；绝对时限120/180/360/480/1200/2880/3400/3470/3490/3540/3580/3600及CPU/GPU/文件/日志上限不变。任一来源、实际 backend、ABI/权重/输出或清理失败仍失败。
fixture和源码审阅不能证明新运行成功；原 actual_requests/actual_backbone_forwards=null、weights/pre-ready实测零与新的实际计数分别保留。

## Shared anonymous V2：当前源码计数与执行范围

本节覆盖历史source/member数和工作根：22 source+freeze+30 inputs+真实receipt共54角色，46 capsule+8原固定URL。
shared_anonymous.py正式进入full_common.SOURCES与trusted source；loaded_closure仅接入已审窄规则，helper V2按同fd有界循环读到EOF。原worker/launch/Owner/30inputs及全部期限和resource cap不变。
当前provider工作根ndu_full_checkpoint_text_shared_anon_v2；a719原failed、321原件、正常release和本地V1资格失败均保留，不重放或覆盖。
36cases/62checks资格须由实际H/source/RESULT共同证实；本地通过不等同provider映射或模型通过。完整profile的独立receipt和真实生命周期仍由根核实。
