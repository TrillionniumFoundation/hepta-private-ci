# R350 owner 独立审阅：SOURCE_ONLY 与保存元数据核对

## 结论与状态

本次没有发现需要阻止 Root 按冻结请求派发的确定 owner 接线缺陷。这个结论来自源码全文阅读、原件身份接合和一次独立保存元数据核对；它不是 R350 科学运行通过、区间足够窄、压缩容量足够或 joint 获胜的结论。

唯一实际执行是本包 AUDIT_METADATA.py：1,120 项检查全部通过，内部耗时 0.3927353589970153 秒，工具返回 exit 0。它仅使用标准库读取源、AST 语法及旧输入归档，核对 SHA、Git blob 身份、完整菜单和 metadata。候选导入、科学入口、NN、P160 算术、曲线、搜索根、控制求解、Torch、FD、H、故障回归重放、普通 ref 写入均为零。没有读取未来 R350 实际结果，也没有替 Root 派发。

Root 已告知七项独立元数据故障实际通过；本 peer 阅读其源码而未重跑，也未把该告知计入本次 1,120 项。冻结 owner 包中“seven authored, zero executed”保留原封存时状态，没有回写成后来的实际状态。

## 精确来源

| 对象 | 完整原件身份 |
|---|---|
| Owner bundle | Git 20a76f24b8f3f6c3c31488d62ed16727ff215017；598,394 B；SHA256 8b3c18f1dbf35bdea2d0519a2b20b9b10a6755e86ea77b7291540d228e1b11c5 |
| 科学父件 | Git f3781414f900c683e45c37f4552b8e8d5af18237；254,741 B；SHA256 d5f7734e36bea7effa585f9339691a53cb4ac7d642ad37bc7d3a8b62d941a969 |
| 既有 saved input | R350_SAVED_INPUTS.original.tar.gz；3,499,785 B；SHA256 e9bb0fa29f30a173b837eaf84f7900a5a4af939f76a9ecb83cbb54e5375b81bb |
| SOURCE_FREEZE.json | 5,426 B；SHA256 3f7c98c2b22f2fd49f5b2c13313ea35fed3c286f43daf43149d273bdc4bd9422 |
| r350-source.json | 179,027 B；SHA256 74c1581ad75b35768889ee8db19de6cdb0c831d5d9426d7196f179c83dd265c4 |
| Launcher | 11,550 B；SHA256 8e1785d488b1c59c4dc921bd34a82c2e70977b85fa7d6b7c771ebd420c43003e |

科学父件通过 immutable Git fetch 取得完整 UTF-8。本人把它写入独立审阅目录时，apply_patch 接口额外增加了一个末尾 LF；审计只在“去掉这一个 LF 后完整 bytes/SHA 正好等于声明父件”的条件下修正自己的副本，最终同时重算 Git blob identity。此事不是源改动或科学重跑，脚本和检查记录保留该运输细节。

Owner 原件保存在本包 OWNER_BUNDLE.original.json；53 个成员都核其嵌入 bytes/SHA，再与作者本地各文件逐字核对。科学父件 37 个成员也逐件核 pin，其中 10 个运行科学文件与 owner 原字相同。固定输入完整归档位于 Root 指定路径；本包保留它的 whole pin、164 个成员的完整清单、全部 metadata 核对和四份菜单/索引原文，不重复嵌入 3.5 MB 原归档。

## 阅读覆盖与未声称范围

全文阅读全部 18 个运行 Python 模块和 LAUNCH.py，另读 PURE_METADATA_FAULTS.py、完整 OWNER_PROTOCOL_ZH.md、RESOURCE_ZH.md、PROTOCOL.json、SOURCE_FREEZE.json、输入索引和 launcher/archive/evidence 差异。COVERAGE.json 逐文件保存 pin、全文覆盖方式与所审接口。AST 只作 20 个 Python 文件的语法核对，未以 AST 或 hash 代替全文阅读。

构建脚本、作者 STATIC_* 及其他历史 before/patch 原件纳入 53 件身份核对，不把它们全部标成新的逐句语义阅读。owner-parent 5e8400… 并未在本轮重新全文下载；本轮以实际冻结新源为主，archive/evidence/launcher 的旧原件和差异只用于交叉检查。这里不扩大早先全仓、R349 实际、旧 equal-radius 或原 Torch 资格的覆盖范围。

## 固定 16 × 4 菜单

实际归档为 164 个常规文件，等于 163 个旧数据成员加一份 24,900 B 索引。163 件总字节 20,943,307；含索引 20,968,207；完整 gzip 解开的 tar 流为 21,094,400 B。全部逐件完整读取并核 bytes/SHA，没有只核标题或目录。

MENU 和 PROPOSAL_INDEX 绑定两 seed 34101、34102；每 seed 的 joint r0–r3 后接 omitted_denominator r0–r3；每 proposal 固定 public_0–public_3，前二 train、后二 eval。独立检查了所有 16 proposal 和 64 case 的顺序、ID、seed、arm、radius、context、split、result/solve 路径与参数/记录索引 pins。菜单刚好解释全部 164 个文件，没有残余未声明文件。

driver.validate_menu 在任何科学 Work 创建前完成上述准入。随后每条成功路径分别保留 attempt/return，而不是用计划数填 actual。只有实际计数同时达到 16/16 构造、64/64 NN、64/64 saved forward、320 已返回根包围、32 context 比较、16 split 比较，才设置 scientific_menu_complete。中途输入或保存失败不会跳 case、跳 seed 或补足计数。

原 observation words 是 NN 的全部输入；case ID/split 只用于数据接合。NN 不读取 hidden target 来构造编码器参数。target、law、fee、clock 进入固定评估对象，未被 actor 自由调整。

## 科学接法和比较对象

radial_input 重新从旧 initial/new parameter 的 80 个原始 binary64 words 构造 exact delta，并逐坐标核 recorded actual_delta_exact。它不使用“已舍入减法 words”代替数学端点之差。640 B 参数文件与同一 80 words 的 little-endian 编码相符；每个 proposal 的 direction 和 nominal radius 都来自同一冻结旧原件。

共同正实数比例包围构成 theta0 + r*d/||d|| 的参数盒。盒里不是每个点都具有相同半径；报告明确承诺盒包含这一个实数射线点。参数盒送入完整 3→6 tanh→双 4 sigmoid 网络，含全部 80 参数和原 binary64 常量 c 的精确 dyadic 值。中间没有转换成 midpoint、Torch 重舍入结果或只更新 z 的捷径。

同一 encoding 仅可 claim 一次控制包围，Work 与 RadialRay 对象身份相同。每个 proposal 的四个 context 共用同一已绑定参数盒；max_contexts=4；ray 失败后不允许继续。完整节点 receipt 和 consumption 状态都进入成功门。

radial_saved 绑定旧 case/solve 的完整 bytes/SHA、同 proposal、public observation、profile 和旧参数 words；然后保留旧可行 20 维 q 与五个旧 root center，把新 z/alpha 区间交给 evaluate_saved_intervals。这里计算新实数参数下的函数包围，不重复旧控制优化或寻找新根。旧 center 只是 residual/MVT 包围的中心，没有被当成新精确根。

完整约束为 x≥0、y_j≥0、sum(x)+sum(y_j)≤1。source 对保存 q 作精确 dyadic 可行性门，z 不从可用预算扣除。早期 price·x 只在 outer RHS 扣一次；各 late price·y_j 只在自己的 late RHS 扣一次。完整八事件方差、deadline 与 late 的共同 early-state 链式项、alpha 归一化分母导数均保留。

固定 profile 的严格 risk marginal 和 quality concavity 门成立后，完整支持函数使用：

    h_Q(g) = max(max_i g_xi, sum_j max(0,max_i g_yji))

因此新的 Gamma 包围针对完整 20 维可行集，不是 reduced-proxy gap。新最优值在 [feasible_value.lower, feasible_value.upper + Gamma.upper] 内；Gamma 的下端截到 0 有精确可行 q 的非负性依据。旧保存梯度与新梯度之间的界被明确命名为 reference difference，不能称同一点数值误差资格。

joint−omitted 使用 [joint.lower−omitted.upper, joint.upper−omitted.lower]；同 seed、同初始 80-vector、同 nominal radius 由 comparison_binding 再核。split 是同 split 两个 context 的等权均值，以分母 2^161 保存，不先转浮点。32/16 个比较全部保留，包括严格负、相等、未决。未额外选择 radius，未要求 joint 更好。

本轮没有八个新实数初始点 NN，故不能用旧 initial gains 证明新参数对象相对初始点改进。支持 gap 是固定模型参数下的控制优化间隙，不是神经参数训练的全局最优证明，更不是外部真实输出质量优势。

## 共同时钟与操作上限

WorkBlocks 保持原 Work 类、原 bound hit 和原 4,096-bit 门。每 seed 一个 Work，外层 guard 在调用原 hit 前核单 seed 2,000,000、全局 4,000,000 和同一个绝对截止 STARTED+480。第二 seed 不刷新 deadline。第一 seed 的 32 case、比较和块记录保存完成且 finish 成功后，才可 open 第二个实例。

外守卫拒绝单列 rejected_before_parent，不算已执行 parent hit；原 hit 已进入后再失败则属于实际 parent 调用。first_error 保留原异常对象，失败 owner 会拒绝后续 hit/open/finish。没有失败后增开 Work 续算的路径。

科学截止包含准备和输入准入；结果/归档截止 580 秒、alarm 590 秒、父 wall 600 秒。CPU 550/560 秒和地址空间 1 GiB 是执行拒绝界。所有普通 Python bigint、JSON、hash 和 I/O 不是数学 Work 的逐指令计量，文档已把它们放在独立时间、字节和内存上限中。

根据冻结读路径，旧输入逻辑读取保守上界：

    2×3,499,785 + 22MiB + 20,968,207 + 20,943,307 + 20,968,207
      = 92,947,963 B < 96MiB

这覆盖物理归档前后两读、gzip 全流、成员准入、逐个消费、内存成员后验。新结果单件 2 MiB、总写 32 MiB、512 文件、trace 1 MiB、archive 4 MiB−1、archive roundtrip 40 MiB 都没有放宽。本次未运行科学产生新体积，不能保证压缩实际必入 4 MiB；超帽应保首错终止，不能裁掉负结果或分片续传。

## 源、输入和输出的前后接合

SOURCE_FREEZE 内 20 件 = 18 运行模块 + PROTOCOL + expected input index；部署 payload 为这 20 件加 freeze 自身，共 21 件。launcher 再保留 source JSON、自身和 BOOTSTRAP，因此 owner 的 managed 集为 24 件。持久 BOOTSTRAP 内的 managed list 不含自己，内存传给 owner 的 list 加入自身，文档明确区分。

部署 create-only，写前核源 pin，0400/fsync/完整回读后才 import owner。owner 在科学前后核 managed 原件及 metadata，另核私有 source JSON 和原 saved-input tar。SavedInputs 同 fd 核前后 metadata，完整 hash，gzip 到 EOF/CRC，严格 tar 成员清单，内存 bytes 后验，最后物理 tar 再读。输入不解包到旧工作目录，不加载旧源作为代码。

本次审计的 56 个实际读取源/父件/输入对象也重新核了 metadata 和整文件 hash，均未变。只从本地旧归档读取元数据、公共菜单和内容哈希，不运行其保存程序。

## 首错、失败前缀与“完成”的界限

owner/driver/input/evidence/archive 均把科学异常与后继保存/close 错误分开登记。输入及归档读写采用 primary+traceback，close/fsync 独立记录，首错不被 cleanup 覆盖。driver 先 blocks.fail 和 evidence.record_error，再尝试 FAILED_PREFIX；FAILED_PREFIX 写失败不会取消原首错。所有已保存正常 case 和写入失败前缀仍在 evidence 文件清单内。

validate_menu / MENU 写在 driver 的内部 try 之前，但 owner 的外层 try 覆盖整个 scientific_run，因此这些失败不会绕过总失败门。Evidence 构造若先失败，则 launcher 外层保失败，不能产生 owner complete。

档案内 RESULT 的快照故意早于 RESULT 自身写入和归档；单独 RESULT.complete 不能证明归档收口。最终 stdout 的 complete 还要求 RESULT 成功发布、archive 返回、完整解压逐件 roundtrip 返回、evidence.first 仍为 null。archive 或 summary 写失败不会把整个 run 伪装成成功。Root 应联合原 exit、双流、summary 与 archive 原件判断实际完成。

原科学核心在异常前尚未返回的局部 root_records 无法由 wrapper 补存，源码已明确这一前缀范围；上层保存当前 construction/NN/control receipt、已经返回的数据和 Work。不承诺硬杀、进程失联或文件系统完全失败时仍能落下最后 JSON。runtime full_transitive_file_closure 明确为 false，不能把此 owner 审阅扩为全部数学库映射资格。

## 可交付结论

冻结菜单、完整接合、同一账户/绝对期限、支持 gap 比较和完成门静态一致；无需为本次源码审阅改候选或扩大资源。实际菜单和结果仍须由 Root 的唯一请求给出，后续应保留任何触帽、拒绝、负比较和未判定，不能把这份 peer 作为已运行成功凭据。

