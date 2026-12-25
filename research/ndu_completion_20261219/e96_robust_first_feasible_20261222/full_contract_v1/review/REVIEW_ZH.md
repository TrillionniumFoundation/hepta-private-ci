# robust-first-feasible 最终合同与装配：独立只读审阅

## 结论与范围

在下列冻结范围内未发现新的确定源码阻断。此结论是静态审阅；没有运行装配、metadata、32 项资格、预检或科学请求，没有调用候选 Python、AST、模型、NPZ、Fraction/LP、exp/log、H 或 Git。

本轮完整接收并首末回读 56 件文本，每遍 405555 B；全文、长度、SHA-256 和 h 文件版本逐件相同。包括 full_contract_v1 全 13 件、assembly_review_v1 全 9 件、qualification_review_v1 全 10 件，以及 24 件原父源码、入口、清单和运行库身份文档。完整路径及首末版本见 READ_IDENTITIES.json。这里的运行库身份文档读取不等于再次读取 158 个运行库二进制/源码文件。

本轮审查新合同、同 freeze 资格消费、133 项映射、装配读写及终态出口，并沿 prepare_identity → gate → prelaunch → collect_once → run_once → robust_saved_outputs 核接线。没有重新审完全部新科学实现，也没有重新打开 98 件继承源的全部正文；它们的映射身份由完整旧 SOURCE_FREEZE 与已固定来源清单比较。本轮也没有打开任何历史数组、trace 或控制侧件。

## 固定输入

| 包/入口 | 字节数 | SHA-256 |
|---|---:|---|
| full_contract_v1/SOURCE_MANIFEST.json | 1571 | 24df69d3cb8e930a4cf90ee59a1c7a64161def5cc725f6fb53c96342e462bb69 |
| assembly_review_v1/SOURCE_MANIFEST.json | 1142 | 06cb9bf16356eced66180daeded24b898519e79886a7f660f78accdc86ad19cb |
| assembly_review_v1/assemble_successor.py | 10798 | a0246962ed8c8e528b6d7673241534ddf91689286a9faa29c58fe890a1b2ee69 |
| assembly_review_v1/MATERIALIZATION_MAP.json | 33914 | 996d048c008329ea944149f0d85e06d7998669ce58811e7186b1a6989bb4bffc |
| qualification_review_v1/SOURCE_MANIFEST.json | 1280 | d0cc9cb9140f958a36270d7bcc8cce6f2e1491ef6938729fd380a216398ee463 |
| 原 pure-interior SOURCE_FREEZE.json | 21771 | f9c0df35fbd4832cbcb81ea2961211ab8e40b5ae31052845154b97749bd4ffb5 |
| 原 e96_qual_owner_io.py | 5778 | 656e704aa666710d5d0bca32b2fe8a92719f738d423d798911d85a451193a5e3 |

以上新包根均为 /home/qian-qi/.cache/ndu-e96-robust-first-feasible-source-282018167c22-v1；原冻结根为 /home/qian-qi/.cache/ndu-e96-pure-interior-endpoint-runtime-282018167c22-v1/frozen_v1。

## 精确差分与来源范围

CONTRACT_DIFF.patch 的 7 文件、9 hunks、26 增/41 删，均对实际读回父文件零模糊正向重建，再反向恢复原全文；所有输出字节与各自固定 SHA 相同。新增 robust_prerequisites.py 是独立新模块，不冒充旧文件的无变化复用。

contract.py 将局部字段条件替换为完整 EXPECTED_PLAN 精确相等门。这里仅以文本 JSON 字面量核对 EXPECTED_PLAN 与 WORK_PLAN.proposed.json 完全相同，没有执行该模块。limits/select 保留原科学资源和 phase/独立输出路径条件。prepare_identity.py 的逻辑差异只有最终数量 110 → 135 及对应错误标签，原 runtime/上游/首末库存门保持。

旧 baseline115 正向复用表现为 60 项，比旧纯内点 61 项只移除 source/endpoint_pass.py。逐项比较新映射的长度/SHA 与原 baseline115 清单全部相同；被修改的 endpoint_pass 明确归入新范围。mixed20 的九项原数学来源、word12 资格来源与实际 stdlib word 66 文件/57 API 来源仍由原 e96_prerequisites 分开消费。旧十项状态资格不被改名使用。

该复用表是明确的正向集合，不能据“未列在 not_covered”自动扩大旧资格范围；例如新增复制的 saved_error_budget/math 两核有独立来源 pin，本审不把它们称为 baseline115 新覆盖。

35 件非旧冻结路径成员均能与完整固定组件清单接合，其中三件 origin 源与 HISTORY_INPUTS 仍来自 v1，closed_history 使用已修正的 v2。先前诊断 manifest wrapper F1 的 v1 静态阻断及 v2 审阅保留；本轮未再以旧 F1 源替代 v2。

## 新 32 项必须在同一完整 freeze 下实际通过

robust_boundaries 的读取范围为 SOURCE_FREEZE.files 的全部 134 项，并独立核 SOURCE_FREEZE 本身的参数 SHA。其源码、三份 fixture、所有生产源和 RUNTIME_EXTRA 都因此进入同一资格身份。源和固定 stdlib 文件首末一致、FE_TONEAREST、隔离/no-site/no-bytecode、加载模块路径以及输出完整字节/最终 deadline 门沿用原入口。

新入口相对旧 e96_state_boundaries 的 3 hunks、8 增/5 删也作了双向逐字重建。完整 32 名称与 CASE_PLAN、PREREQUISITE_POLICY 顺序相等且无重复。读取并核对 producer 的字段后，robust_prerequisites 消费的 schema、source_manifest_sha256、source_files、runtime_identity、runtime_files、32 outcomes 与全部作用域标志相符，没有新旧 schema 混用。

资格失败会保留已完成 outcomes 和当前异常；未完成后续案例不会被补为通过。成功 RESULT 保存后仍须全文回读、唯一文件库存与 stdout 后 deadline。首段源/运行库准入失败或最后保存/期限失败均可能只给非零 H，不能凭早先 RESULT.passed 代替完整实际执行成功。

后继 gate 要求 publication receipt 中 robust_qualification 恰包含 result/H，结果路径为本次 frozen.locations 的新资格输出。H 必须是八键公开投影：真实非空 job、64 位小写十六进制 digest、严格整数 exit 0、complete/durable/terminal_confirmed/两 EOF 全真。模板中的 null/false 不能通过，旧 state_qualification 也不能替代。

RESULT 必须同当前 SOURCE_FREEZE SHA、同 134 项 files、同固定 runtime 文档及其全部 files。32 案例必须完整同序且均 passed；source/fixture 标志要求 synthetic=true、physical_acceptance_proved=false、external_runtime_RNG_semantics_proved=false、旧十例未重跑，模型/反向/LP/NPZ/真实端点/exp-log/历史 origin 打开次数均为整数零。

这些 case 使用明确的合成 Tensor/FixedState/CE/selected-NPY 服务及内存 gzip。它们验证新增控制、拒绝和账务分支，不证明实际 Torch RNG 非干扰、真实来源可用性或物理改进。新 freeze 的实际资格仍须 Root 唯一派发；本审没有“32 实际通过”的结论。

## 133 → 135 的完整装配闭包

MATERIALIZATION_MAP 正好 133 件、1048491 B，来源为 98 件原冻结正文的相同相对路径加 35 件明确新来源。98 项逐一与旧 freeze.files 的字节身份相等；35 项逐一与其固定组件 MF 相等，无未解释映射。5 个目录均在原 inventory 上限内。

canonical SOURCE_BINDINGS.json 继续指向原真实模型/输入绑定。full_contract_v1/SOURCE_BINDINGS.json 仅是交付说明，不被复制覆盖该科学绑定。原 runtime/profile、703/14 相关 gate 和 upstream 的历史/当前边界没有在本补丁中放宽。

入口先核固定 helper 全字节，再 compile/exec 已核 raw；这仅载入原 metadata Book/inventory，源码正确声明不能将 source_AST_calls=0 解释成 Python 解释器完全不解析源。没有导入科学模块或形成模型候选。

所有目标采用新路径，要求 output/frozen/SOURCE_PLAN 都不存在。每个相对名必须规范、无 ..、非绝对路径；旧来源同时要求对应旧 canonical relative。写入使用 O_EXCL/O_NOFOLLOW、完整循环、fsync 和 close，来源、新副本、map、入口、旧 freeze/helper 最终均回读，完成库存要求精确 133 项。

metadata 才生成 RUNTIME_EXTRA 与 SOURCE_FREEZE。新后置数量为 135，freeze.files 为其余 134；两件生成物不从旧树复制。原 8 MiB 冻结树和 65536 B SOURCE_FREEZE 帽保留。

## 字节与时间预算核对

| 项 | 静态成功路径上界 | 固定帽 |
|---|---:|---:|
| Book 完整读取 | 407 次 | 768 次 |
| Book 返回字节 | 4332793 B | 33554432 B |
| 源 + SOURCE_PLAN + 两结果总写入 | 6291371 B | 8388608 B |
| 两个最终 artifact 合计 | 4194304 B | 4194304 B |
| metadata 后树字节 | 2162603 B | 8388608 B |

407 = 2 map + 2 entry + 2 old freeze + 1 helper + 3×133 来源/目标 + 1 SOURCE_PLAN。字节上界按这些相同完整长度加 1 MiB SOURCE_PLAN 计算，逐项与 BUDGET_BOUND 相同。

Book 之外，初始 helper 最多返回 5779 B，两个最终 artifact 回读最多请求/返回 4194306 B，文档已单列；不得冒充这些都进入 Book.report。标准库导入/OS 工作也没有被虚构成零费用。Book 与写循环有消费前预算，实际返回读/写字节保留。Book/write 的主异常与 close 清理异常分开；本轮没有注入初始 bootstrap 或最终回读的底层 I/O 故障，不外推为完整 fault qualification。

装配 45 秒工作、55 秒最终、H 60 秒/256 MiB/CPU100；32 例 100 秒 cooperative、H 120 秒/256 MiB/CPU100。科学仍为 child2400/owner2640/final2990/H3000 秒、2 GiB、CPU200、输出4 GiB、起始空闲6 GiB、保留256 MiB，未提升任何原物理帽。

RESULT 在最终两 artifact 之前保存账本快照，stdout 才给全部写入；最终保存/回读/库存/期限失败仍须非零 H。协议明确较早 passed=true 的 RESULT 不具有覆盖最终 H1 的权力。

## 选择、历史费用与父子收尾

完整计划保留 24 槽 k-major/seed 顺序、原五门和 full96 精确 p/4；新门增加同一污染权重 epsilon=1/512 下 root/quality/pixel/MAC 四门，合计九门。原十个闭合槽只在原位置消费历史决定和诊断，最多只新算余下十四槽，不重新择优旧候选、不触碰 USPS、不采用生产模型。

旧 cheap 拒绝的 CE 和 robust root 仍为 None/not_evaluated；未知包围不能升级为九门通过。原均值接受不代表鲁棒接受。历史 forward 不记作当前新 forward；当前每个 hit 的读取、解压、复制、cheap、必要 CE 和新增有理检查仍收费。

gate 新 SCIENCE/parent 模块路径表覆盖 robust/closed 新模块；run_once 的 ENTRY 通过固定 contract 指向 robust_backtrack_prototype。collect_once 调 robust_saved_outputs，后者要求新工作 schema 并只把旧四个有理 primitive 交给新父复核，不调用旧五门父入口冒充九门。

父端仍保留真实 child exit、owned cleanup、ECHILD、无遗留 descendant、source/runtime/receipt 前后相同、完整输出集合和最终字节/期限门。新物理成功只有在全部实际环节闭合后才能报告；本轮不复算或重新认证历史 900-read/26-array 科学实现，沿用先前限定 origin 独审与固定来源。

## 可执行边界

请求依次为新 byte assembly → metadata → 同 freeze 新32资格 → 正常135件源码 publication/外部真实 receipt → prelaunch → science；完整请求明确 Root 单独派发、逐阶段失败停止、禁止自动重放或换 key。资格前可以先发表同一完整冻结源码，之后仅在冻结树外补真实资格 receipt，不形成循环回写。

当前源码 publication 的既有 commit 只标明已有组件或资格源码，不被当作未来完整 135 件发表/qualification 结果。REQUESTS 的 future_values 全为 null，PUBLICATION.proposed 的通过值为 false。正式执行仍需填入真实 SOURCE_PLAN/freeze/normal-ref/receipt/result/H，并完整保存实际终态；本审报告不替任何一个尚未发生的阶段发证。
