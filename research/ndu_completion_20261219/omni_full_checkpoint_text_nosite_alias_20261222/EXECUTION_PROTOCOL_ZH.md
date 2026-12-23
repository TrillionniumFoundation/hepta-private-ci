# no-site alias-aware v1 唯一有界执行与证据

使用正常官方 Colab research-3600s-128m-v1；维持一张 T4、私有研究输入、128MiB新单文件、8MiB stdout/stderr 与原输出清单。不得选 public-ml 伪装私有源码，也不把 private-owned-encoder 的专用资源合同套到此模型。
新nosite-alias-v1 job/key/完整 source freeze 与目录须明确记录；R1/R2已终态且release原件保留，R3旧key仍未确认released，独立metadata UNKNOWN不重交。R4/R5/R6均已真实失败并正常release，不能把R4未保存的nvjitlink版本补填，也不能把R6元数据选择异常写成缺包。新只读inventory资源已经正常release，不复用其job/key。R7/R8/R9原失败与正常release分别保持，不补填原R7路径；V3仅元数据候选未被用于替代真实模型。无自动账户轮换、重试或超时扩额。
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
新provider普通工作根固定为ndu_full_checkpoint_text_nosite_alias_v1；三artifact名称不变。机械复用的30inputs逐件绑定R7原字节，stage_bytes仅按51项明确路径复制成普通文件；重新生成21source+30inputs的freeze须等于已发布预期。H传输候选目录不直接当运行source，控制sidecar不得进入封闭stage。
完整22项science内容/blob读回和真实固定ref回执后，byte-only builder才组合45capsule/8固定URL；原SOURCE_FREEZE、publication和receipt都进入53角色。源码计划不含future成功receipt或虚构provider UUID。
从启动/no-site来源门通过后继续原真实required imports、ABI/meta/四shard/四请求；不把imports-only称模型成功。阶段失败不得移除-S、改初始path、执行site或改环境救回本轮。启动记录/显式setuptools检查的费用全部进入同一3600s。

## 有限结果与本轮派发

派发前独立核 18 项 guard 的原 SUMMARY、原实际 terminal/EOF 和 source freeze，候选必须仍为 559b801895818c3fbca25ec7da925753e31dad23580d04a9bec14852392eb793；实际结果与其有限范围见主协议及 review/PRELAUNCH_GATE_DRAFT.json。其通过不替代本轮现场来源/ABI/checkpoint 门。
byte-only build_payload.py 与科学 launch.py 保持父字节；它们消费完整 source freeze / publication receipt，不消费有限 guard 结果。上述有限结果由派发者在正式组装前核验，须保留该核验依据；不能声称原 launcher 已机械核过新外部 receipt。当前仅准备源码和冻结草案，尚未生成正式 payload、provider request 或新科学终态。
