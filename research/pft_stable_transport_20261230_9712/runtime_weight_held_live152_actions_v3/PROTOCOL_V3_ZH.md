# Held152 Actions R3：仅部署路径修订（SOURCE_ONLY）

## 1. 当前结果与修订范围

已知原 run 53226904043 / job 164830565355 在 commit 6c574fbfc553b21b01690b4d43226b1b79084a65 上正常得到失败终态。checkout 与固定 Python setup 已完成；入口在读取相对的 --admission 参数时触发 CANONICAL_FILE，phases=[]、io={}、model_owner_phase_requested=false。没有供应子进程、模型 owner、控制、模型前向或 native helper 执行。两个完整原 artifact、六个 ZIP 成员、原日志和48项保存字节审查已独立封存；见 ACTUAL_V2_CUSTODY_POINTERS_V1.json。失败原件不修改。

R3 只增加一个新 workflow 和一个新准入文件名。原四份 Actions Python 源、common、SOURCE_FREEZE_ACTIONS_V2.json（2248 B / 19150de9a0012ccf22227dcf53d71d4b68443a4800e6f98bb24edeefa5281416）、全部模型/held/供应代码、固定 fixture、7资产、339闭包、软件版本、阈值与资源限额保持原字节。新包不复制或修改这些执行源。

## 2. 精确部署

- 新 workflow 目标：.github/workflows/pft-live-held152-exact-once-v3.yml。
- 唯一触发路径：research/pft_stable_transport_20261230_9712/runtime_weight_held_live152_actions_v2/MODEL_ACTIONS_ADMISSION_V3.json。
- 原 V2 workflow/admission 原样保留；不得 rerun 53226904043。
- 新 workflow PACKAGE 仍指向 runtime_weight_held_live152_actions_v2；内部 namespace、原输出目录名和 artifact 名保持 v2，新的 GITHUB_RUN_ID 隔离 create-only 路径。
- 准入 schema 仍为 pft.held152-actions-admission.v2；三项授权在本模板全部为 false。Root 单独复核并设置 fresh expected_before、三项 true，再对最终准入 UTF8 原字节计算 SHA，替换唯一 __ROOT_R3_ADMISSION_SHA256__。
- Root 将准入模板写到上述新 V3 文件名，将 workflow 模板写到上述新 workflow 路径；只由 Root 一次非 force/CAS push。不得覆盖旧准入或以新 key 重放 UNKNOWN。

workflow 中入口脚本、--admission、sealer 脚本分别写为 GITHUB_WORKSPACE 下的固定 PACKAGE 绝对路径。sealer 的 --out/--launcher 原本已由 RUNNER_TEMP 构造绝对路径，保持不变。精确6项 literal（共7处替换）和4个 diff hunks 完整保留，元数据重建已逐字等于最终模板。

## 3. 路径审查与守门范围

CLI_PATH_AUDIT_V3.json 列明17组参数或环境路径，读取了全部直接 workflow CLI 文件参数和实际下游 child 参数构造及其消费端：入口、sealer、A/B worker、venv/pip、安装元数据、模型 owner、worker positional admission、held helper，以及固定资产/事件文件。SHA/字节数/stage/session/pid 参数明确不是文件路径。

确认的错误是旧外层 admission 参数不是绝对路径。其余已审下游参数由原严格校验的 workspace/temp/source/output 根构造；未发现同类相对路径接线。此结论不是未来机器上的文件存在、权限、hash、环境或模型结果保证。GITHUB_EVENT_PATH 以及新 runner 的所有目录/文件仍须在实际执行时通过原 guard。

原 common.directory、read_exact 的 absolute/resolve/NOFOLLOW/regular/uid/mode/size/SHA 检查一律不放宽。固定解释器部署只能在原授权下校验精确 setup 路径/version/bytes/SHA/owner 后移除该文件 group/other write 位；不 chmod 工作区或父目录。已管理 runner 的父链信任范围不变，不声称完整操作系统证明。

## 4. 原科学与成本合同保持

正面完成要求仍是152次真实模型调用、2032个位置、88次按实际 hidden 逐步到达的 field query、64次同进程 parent 反事实、一个持久 helper，以及完整152结果/原始logits+hidden/evidence/done、seal.done、最终wait4/EOF/完整原件和76参数恢复。递归使用真实上一步输出；早 EOS 或错误不补齐调用，known completed negative 保留144–152模型、80–88 field的实际前缀。

供应仍44对象306218450 B（39 wheels、1 CPython source、4官方模型资产）；另3资产仅原字节搬运，绝不重构/RNE。供应6阶段与模型 owner 单阶段各有原 wait4，旧供应 main/旧科学入口不调用。原进程/目录资源门不变：总入口1800秒及其5秒清理策略；模型 owner700+5秒；worker CPU500/550秒、AS8GiB；owner CPU30/40秒、AS512MiB（启动继承门保持）；单CPU；160MiB artifact；128MiB Session store；helper600秒、CPU25秒、AS256MiB。目录采样不是硬磁盘 quota，所有 fsync/归档/后置检查计入原相应范围。

workflow job45分钟；checkout/setup/主步骤/sealer/upload原超时分别保持。一次正常新 push、attempt1、同 concurrency group、cancel-in-progress=false；无 schedule、手工 dispatch、包升级、自动重试、旧 UNKNOWN 重放或生产 adoption。

成本旁证修正只写在本协议及失败 custody 指针：旧失败 receipt 的 RUSAGE_SELF 是截至取样时累计CPU（包含 Python imports），0.056956+0.025889=0.082845秒；其 main wall 前缀0.014418764秒排除 main 前导入。两者都不包含另外的 setup-python action，且均早于最终写入。不得沿用旧 blanket excludes_imports 字段推称 CPU 不含导入，不修改原 receipt。新运行也必须按实际采样边界解释，helper 已包含在相应 waited child 成本时不得重复相加。

## 5. 失败保全和实际准入

shell 在 Python 前 create-only 创建 mode0700 launcher，原 stdout/stderr/exit 独立保留。原 sealer 仅对已知终态准许完整 scientific archive 上传；早期失败与未知状态仍按其原范围保全可得 launcher/delivery，不伪造科学完成、raw 完整或零成本。signed download URL/凭据不写入公开包。

本修订只做字符串/JSON/哈希/路径合同静态审查；没有执行这些 Python 源、供应、控制、H、ELF、模型或 CI。原48项 saved-byte审查与本包静态元数据核对分别计数，不转成科学资格。Root 收到完整包后才决定一次新准入；本模板不能独立授权运行。

## 6. 文件与发布

UNCHANGED_SOURCE_BINDINGS_V3.json 给出当前6c574原对象与独立供应21ecb6固定闭包的完整来源。PREPARATION_REVIEW_V3.json 保存本次有限字符串/身份核对。PACKAGE_FREEZE_V3.json 与 DELIVERY_MANIFEST_V3.json 固定全部新文件；此包只创建未引用 Git 对象，未移动任何 ref。
