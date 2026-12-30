# 精确稀疏伴随参考：GitHub CI 实际证据独立审阅

## 结论与边界

本次固定 head 的有限标准库 Fraction 自检，已有可核验的真实 GitHub Actions 成功执行证据。结论限定为 EXACT_SMALL_GRAPH_CI_LOG_EVIDENCE_ADMITTED；artifact ZIP 正文尚未由本审阅下载，因此 artifact 的成员/CRC/整 ZIP 字节准入保持待定。

完整 job log、目标 job 成功状态、实际 source pins、完整输出 JSON、成功后的 SHA256 --check，以及 artifact 上传日志与 API 元数据已相互核对。没有重新运行实现、自检、数学程序、H 或本地命令，没有创建或修改 Git tree/commit/ref/PR。本审阅没有把8图/21次记录内求解当作训练次数、native资格、性能基准或完整 NDU 系统运行。

整个 PR/工作流不为绿：同次 jobs 返回中存在失败和未完成的其他 job。scope 的有限参考成功不覆盖这些状态。

## 1. 固定运行身份

- 仓库：TrillionniumFoundation/hepta-private-ci。
- root 给定 PR：8896；本 peer 核对固定 head 和 run，不另宣称完整 PR 状态审计。
- head：ca737b447adb213bd9fda30a44eae1e97eb67341。
- 日志实际 HEAD^{tree}：2e633fda86b4eeb50cb70f38d84ee20f82415a5e。
- workflow：blocking-ci，run 52856842502。
- 目标 job：163628173381，名称 Select blocking CI scope，API 返回 completed/success。
- attempt 1 与实际 artifact 名 ndu-matrix-free-52856842502-1 相符；该名字来自冻结 workflow 的 github.run_attempt。
- checkout 为 detached exact head；persist-credentials=false。数学步骤再次要求 git rev-parse HEAD 等于 NDU_SOURCE_SHA。

本次 fetch_workflow_run_jobs 只提供第一页；目标 job 确实在此页，但没有把这页当成全部 job 的完整 census。fetch_workflow_run_artifacts 同样只提供第一页，目标 artifact 已在此页。

[目标 job](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52856842502/job/163628173381)

## 2. 实际 runner 与执行控制

日志原文为 GitHub Actions hosted runner，Azure northcentralus：

| 字段 | 实际日志 |
|---|---|
| OS | Ubuntu 24.04.5 LTS |
| Runner image | ubuntu-24.04-arm |
| Image version | 20261213.212.1 |
| Runner version | 2.338.2 |
| Worker ID | afc492db-503a-4696-a28e-e54f5cba7109 |
| Python | 3.12.3 |
| Git | 2.56.1 |
| 工作目录 | /home/runner/work/hepta-private-ci/hepta-private-ci |

这不是 ROG/x230/HeptaRuntime 的主机执行回执，也不是 HIA 服务身份。没有单独的 CPU 配额、AS 上限或物理峰值测量证据，不补填旧 H normal 的资源字段。

冻结 workflow 的 scope 时限为5分钟，新增 reference step 为2分钟；实际 Python 命令是 timeout --signal=TERM --kill-after=5s 60s python3 -B "$NDU_REFERENCE_DIR/self_check.py"。输出先完整重定向到 runner 临时 JSON，然后成功后核源码 SHA，再 cat 输出。没有把相邻日志时间戳当作受控性能基准。

## 3. 源码 identity 与前后原字关系

按运行 head 直接 fetch_file 得到以下完整对象，和已冻结源码逐字相等：

| 文件 | bytes | Git blob | SHA256 |
|---|---:|---|---|
| matrix_free_adjoint.py | 11316 | 7efd3b17d60aa1a4d2ea1374c9028442e48703a9 | ea474fdec46118d2707ec75ceb9e796885121344b94eaf24126054ea101875cb |
| self_check.py | 18485 | 4a34c446d78951cde9de87378ecde1c7eef44d34 | a2c89b3dfdba25b071112687c4f4ec3a7c13ea6031c8e392d5f4f8532149ea82 |
| .github/workflows/blocking-ci.yml | 12594 | 5b15d8960c758e374776931fccee2db825a68a10 | 9fb882935a4f36b9d8db435df6a38a3629166e47e3de3e4cdc99eed8e376c708 |

实际日志在运行前分别执行两个 git hash-object 精确相等门，并打印两个 SHA256。自检正常返回后，sha256sum --check 对两件均打印 OK，随后才输出成功 JSON。由此关闭了本次成功执行路径的源码前后关系。

[实现原文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca737b447adb213bd9fda30a44eae1e97eb67341/research/ndu_portfolio_continuation_20261229/matrix_free_adjoint_reference_29c216_v1/matrix_free_adjoint.py)

[自检原文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca737b447adb213bd9fda30a44eae1e97eb67341/research/ndu_portfolio_continuation_20261229/matrix_free_adjoint_reference_29c216_v1/self_check.py)

[实际 workflow](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca737b447adb213bd9fda30a44eae1e97eb67341/.github/workflows/blocking-ci.yml)

没有改写源码 docstring/manifest 的 source-only 历史。新的 actual 在本报告独立保存。

失败路径范围仍按原源码：set -e 在数学异常或 timeout 时会跳过后置 SHA --check 和 cat；always upload 只尝试保存已存在的 prehash/stdout，stderr 留在 CI 日志。本次是成功路径，不能由这次成功外推任意失败也有同样后置原件。

## 4. 全日志与完整输出

fetch_workflow_job_logs 返回完整 decoded log 已逐段读取，UTF-8 89,879 B，SHA256 1e1b497cb617d5813d1787278e6cfd47f57c9d93837177fca3efa891f5bb7f96，保留开头 BOM、全部时间戳、ANSI 和结尾。共464个 split 行槽，其中末槽为空。没有只取成功摘要。

完整数学 JSON 位于单独日志行237。去掉平台时间戳后保存完整 JSON 文本并按源码 stdout 的 LF 结尾恢复，37,997 B，SHA256 5c76ee83b5546212098ad6f484b4a5846e0731d5c92f2e4fccf179723f9da251。这个文件明确标为从完整日志提取，未冒称已下载 artifact 内文件。

实际 JSON 给出：

- status = SELF_CHECK_PASSED_AFTER_EXECUTION；
- assertions_passed = 415；
- positive_case_count = 8；
- positive_solve_count = 21；
- negative_case_count = 44；
- maximum_actual_residual_l1 = 3/4；
- scope = exact small graphs; no model/native/float/performance qualification。

3/4 是全部注册运行中的最大实际残差，包含 n=1 的刻意粗截断；自检核的是该残差对应的正确后验/强尾界，不要求所有有限 n 残差都为0。因此这不是一项未达精度门被忽略。

21 仅指8个正图 runs数组中的求解次数。源码另有 invalid_cases 和 mutation 各一次合法 setup solve，即23次成功 solve；另10次输入拒绝的 solve 调用。这些补充数是固定源码调用位置的归类，不是 JSON 新增了逐调用实际 trace。44个负例分别保存完整 request、预期片段、实际 ValueError 类别和 actual_reason；不是44个失败训练。

日志随后还有 repository scope/dependency/fan-in 检查。它们的测试数字不计入415，也不计为该伴随数学的额外案例。日志中的 “CI gate rejected ... heavy: skipped” 属于注册的否定控制：命令明确要求该非法组合失败；目标 job 最终仍 success。

## 5. 八个实际图与精确原方程

完整 JSON 保留每个原始 RAW edge、nu、kappa、n列表、dense_A、dense_exact_adjoint、完整 b、direction、dense_primal_direction、primal_DJ、adjoint_DJ、每次稀疏结果/独立 dense 截断/残差/误差/步数，以及 signed candidate。

所有 b 行均由固定源码显式生成，方向为 (2/3,-1/5)。对应 rhs=b·direction 按节点顺序为
(23/105,-5/21,13/35,-13/21,11/21) 的前 N 项。
这是小图内声明的完整外部 b，不是某个模型真实 VJP 的实际回执。

下表是实际保存原字中的两个精确线性系统解与双线性值：

| 图 | n 列表 | dense lambda | dense primal | primal_DJ = adjoint_DJ |
|---|---|---|---|---|
| stop_only | 1,4 | (1) | (23/105) | 23/105 |
| zero_flow_multiple_fuel | 1,5,2147483647 | (1/2,5/6,1/6) | (-2/105,-5/21,13/35) | -17/630 |
| sharp_flow_tail | 1,2,5 | (4) | (92/105) | 92/105 |
| sharp_reset_propagation | 1,2,5 | (1,1,1,2) | (-31/35,-116/105,-13/15,-26/21) | -31/35 |
| duplicates_and_multiple_fuel_seed | 1,2,5 | (1/3,1/6,1/4,2/3,1/3) | (-167/1260,-8/9,13/35,-41/63,11/21) | -47/420 |
| gapped_fuel | 1,5 | (1/4,1) | (-2/105,-5/21) | -11/60 |
| same_layer_cycle | 1,2,5 | (9/14,4/7,31/56) | (67/245,-113/1470,13/35) | 1237/5880 |
| kappa_zero_n_one | 1,9 | (1/3,1/3,1/3) | (23/105,-5/21,13/35) | 37/315 |

我按保存的 dense_A 对这些表项作纸面代回，分别满足 (I-A)^T lambda=nu 和 (I-A) primal=rhs；没有调用 solver 重新构造答案。举例：

- 同层循环图转置前三式为 9/14-(1/4)(4/7)=1/2，4/7-(1/2)(9/14)=1/4，31/56-(1/4)(9/14+4/7)=1/4。
- 重复边图规范 A 的前一行是 (0,1/2,1/4,0,0)，两个半权 Reset 合为至节点3的单unit；该图 primal 首式为 -167/1260-(1/2)(-8/9)-(1/4)(13/35)=23/105。
- Reset链图的转置最后式为 2-1-(1/2)2=0，前三级都是 unit 传递；末端 Flow 的 primal 式为 (1/2)(-26/21)=-13/21。
- 纯 Stop / kappa0 的 A 为零，直接得到 lambda=nu、primal=rhs。跨层 nu 未重归一：zero_flow 图第二坐标 5/6=1/3+1/2，gapped 图第二坐标 1=3/4+1/4。

冻结 self_check 还在实际运行中逐图执行了新增的两个 ensure：dense adjoint equation 和 dense primal equation，而非只核两边可能共同出错的双线性等式。完整成功 JSON 只在所有 ensure 正常通过之后输出。这些 oracle 来自 RAW edges 的独立 Gauss-Jordan；稀疏算法未用来生成其预期矩阵。

21个 runs 的 sparse lambda_hat 与 independent_dense_approximation 全部逐字段原字相同。8个 primal_DJ 与 adjoint_DJ 字符串完全相等。每个 run 的 n/注册 n、一次 callback、层内未归一 inflow、真正全图 residual、posterior/strong bound 和工作计数均由原自检检查；本 peer 的保存元数据复核另有110项，仅做原字段/类型/计数/字符串关系，未重算矩阵或调用数学核。

## 6. 强尾界、零 Flow 和拒绝边界的实际范围

单行 sharp_flow_tail 的 lambda=4，n=1/2/5 给 lambda_hat=1、7/4、781/256，residual=3/4、9/16、243/1024；状态误差3、9/4、243/256恰等于 C=4 乘残差。它展示该小图的尖锐等号，不证明任意物理算子的模型 Jacobian 满足本图合同。

sharp_reset_propagation 有 K=3、kappa=1/2、C=5，精确 adjoint 总质量5；n=1/2/5 的末端 residual 为1/2、1/4、1/32。zero-candidate posterior 等号也在源码独立检查。

zero_flow_multiple_fuel 的 n=2147483647 实际结果 increment_rounds=0、flow_multiply_adds=0、target_copy_slots=0，ZERO_FLOW_EXACT；没有执行21亿轮。gapped_fuel 的层标号1000000只访问两个非空层。这验证了注册小例上的稀疏/跳过边界，不是任意大图位复杂度或性能资格。

44个拒绝覆盖 bool/float、fuel/n/child/parameter维度范围、非法行种类、Flow越层/超和、Reset空/非unit/不降层、Stop显式零边、nu非法、VJP非法返回、B_b负值及signed candidate维度/类型。原 JSON 保留了 float 的 exact_hex，未把 float 输入改造成合法 Fraction。

不可变性记录确认修改原可变 rows/edge 后规范图保持原1/2 Flow；frozen assignment 被拒。异常 callback 的实际调用次数为1，原 RuntimeError 原因保留；未自动重试。这里只验证该小型外部 callback 合同，不验证真实模型完整 b。

## 7. Artifact 关联与未闭合字节层

目标 artifact API 实际字段：

- id：18284143852；
- name：ndu-matrix-free-52856842502-1；
- size_in_bytes：4802；
- digest：sha256:7f607b8a23bdd5e0a0b03db770b1c8055eb26a75f050969da9065f7e3d4f8298；
- expired=false；
- workflow_run.id=52856842502；
- head_branch=research/ndu-adjoint-reference-29c216；
- head_sha=ca737b447adb213bd9fda30a44eae1e97eb67341。

job log 明确 “2 files uploaded”、相同4802字节、相同 digest、同id及 finalized成功。workflow只指定两个路径：ndu-matrix-free-source.sha256 和 ndu-matrix-free-self-check.json，保留14天。API created_at 原文 2026-12-30T22:59:04Z；这是提供方证据时间，不将其改成客户端当前日期。

[Artifact 元数据页面](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52856842502/artifacts/18284143852)

本 peer 没有下载 ZIP、检 CRC 或列实际 central directory。因此报告只关闭日志/API metadata join，不能称“4802B ZIP已本地全字读回”或“两个 ZIP 成员已CRC通过”。本报告中的完整JSON来自公开 job log，能够独立保全本次数学输出，但仍与 artifact ZIP 字节资格区分。

## 8. 整个 PR 仍未通过

同一次 first-page jobs 观察显示 Codespell、repo-checks/build-test、Windows checkout相关 job、cargo-deny 等 failure，以及其他 queued/in_progress。没有阅读这些 job 的完整日志去判定全部根因，也没有独立核“旧371/新增0”的 codespell归因。root 的其他工作将分别保留。

scope 中的参考数学成功、scope后续单元测试成功、artifact上传成功，均不等于 aggregate gate、整个 PR 或原 native 测试通过。也没有借已有CI平台把旧H离线任务改写为成功。

## 9. 冻结原件与审阅方法

完整8份 Git 返回封套保存于 ALL_GIT_ORIGINALS.json，695,533 B，Git ff78d75aef864c5e684862f1d96f160d706ab14f。其中包括完整 job logs、第一页 job/artifact、head commit normalized返回、head workflow runs，以及实际 head 的两 Python 和 workflow 原文。commit返回中较大的历史文档diff按原样保留，只用于身份，不声明对其重新完成全文语义审计。

JOB_LOG.original.txt 保留全部decoded正文；SELF_CHECK.extracted.original.json 保留完整单行数学结果；SAVED_METADATA_REVIEW.json保留110条原字段核对及来源、runner、artifact和范围。

所有新对象只经获准 immutable create_blob 保存并完整 fetch 相等；没有本地ZIP或本地目录生成声明。建议发布到 runtime_hia/matrix_free_adjoint_ci_actual_peer_v1。原 source-only manifest、理论和历史peer均不修改；新实际仅由本报告及本次真实提供方原件表达，root_final_admission仍由root独立决定。
