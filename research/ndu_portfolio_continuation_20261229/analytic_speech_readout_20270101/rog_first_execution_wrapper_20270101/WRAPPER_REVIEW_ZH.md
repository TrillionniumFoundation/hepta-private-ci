# 冻结语音解析读出的 ROG 首次执行包装草稿

本目录仅准备一次可审查执行入口；未派发远端 staging，未运行语音科学程序，也未重放旧 Colab 请求。科学源码保持原 36 文件及其原始字节，冻结 SHA256 为 `9915839bf3ce1bb8ac491863471ef4de5962fa853928d27b72334f088e941474`。本草稿的包装清单是另一份身份，不能替代科学清单或被当作实验结果。

## 1. 精确来源与目录边界

本地重建的 `PRIVATE_INPUT_MANIFEST.json` 为 4,554 B，SHA256 `faa6feb95b3d8f8cd43539bb9eb52f77e831b5b6686851322d0326f92e8c92d0`，与此前实际读取的原件逐字节一致。它绑定原位 14 个输入，共 3,248,049 B，及原始 `SOURCE.tar.gz` 73,766 B、SHA256 `a0c56512222b37b59f99b7759b74736a81f456a83196f37df3b1b8cf5cb2d887`。没有根据文件名重新选择模型、修改数据或搜索其他路径。

科学清单为 9,117 B，使用每行 **`path`** 字段，36 源共 227,917 B；解包后只允许这 36 个源及清单本体。原位输入与原始压缩包只读，新增工作目录为已知原 source 目录的一个固定新兄弟目录；精确私有路径保存在 `PLAN.private.json`，不应直接发布到公开报告。

`supervisor.py` 保留已审原件的全部 7,348 B，SHA256 `93f7bdc11eb7f1fc60ef07683aa40f2c3680a1b6616106c3beefafa3d5375278`，没有使用旧云脚本里另加监控的修改版。`V3_RUN_ONCE.py` 仅作为历史结构参考，既不装配也不执行。

## 2. 两次明确请求，科学只运行一次

`build_bundle.py` 只在本地解析 AST、核对三份原件身份并生成请求 JSON；没有主机调用，没有导入包装模块或科学模块。输出目录必须尚不存在。

`STAGE_REQUEST.private.json` 对 H 提交一个标准库 source-only 阶段。它先核验外部包装清单 SHA，再校验全部 8 个包装文件，随后 create-only 建立新目录。目录已有、任何原位输入/压缩包身份不符、链接/越界 archive member、或源码集合不符，都立即失败并保留新目录已写出的失败与部分文件。它不会删除、重用或修复旧目录，不复制 14 个原位输入，不导入 Torch，不调用模型。

`SCIENCE_REQUEST.private.json` 是另一个固定稳定键，仅在前一阶段已完成且经根代理审读后才可提交。实际入口在导入本地 helper 前重核全包装身份；create-only `RUN_STARTED.json` 保证同目录不能第二次科学执行。出现未知 launch 状态只能核对原 job/原请求，不得换键重发。旧 Colab 请求及先前未知 R5 handoff 与该任务无执行依赖，不得重放它们。

两请求均以显式 executable/argv 和标准输入传输，不使用 shell。原输入和 source 的读取费用属于执行包装 I/O；它们没有被计成零成本，也没有混入神经 MAC 统计。

## 3. 独立进程与 450 / 540 / 600 秒边界

目标为此前实测的 Python 3.12.3、Torch 2.9.1+cpu、NumPy 2.3.5。包装器核解释器路径及包 metadata；科学原入口再实际 import 并核真实版本。包装进程不导入 Torch。CPU affinity 固定 1、各线程变量为 1、CUDA 可见性为 `-1`；每进程地址空间为 16 GiB。H 请求 `CPUQuota=100%`、`MemoryMax=2 GiB`、nice=15；入口从当前进程的 cgroup v2 成员关系读取实际 `memory.max/cpu.max` 并要求精确匹配，不能仅以请求参数声称已经生效。

科学原 `Evidence.guard()` 保持其 450 秒事件边界检查。为同时限制单次卡住的 native 调用，独立科学子进程在载入冻结入口之前设置 **450 秒 SIGALRM，默认终止行为**；这是外层执行策略，不改 36 源。若命中该上限，可能只留下部分科学文档，包装器保留原始 stdout/stderr 和失败工件，并报告实际失败，不凑完整结果。

原 subreaper 使用 540 秒整树监督，异常、超时或留下后代均执行有限清理，只有内核 ECHILD 后的 `complete_tree_quiescent=true` 才允许读取科学日志/工件。H 的 600 秒上限涵盖预检、科学、清理与收集；若外层截止打断包装，远端原件留在新目录，不能假设打包完成或触发重跑。

前后分别核验 14 个原位输入、36 源与科学清单、原 source 压缩包、全包装文件。后检查按文件记录错误，不能把不存在或未完成的工作量补为零。实际 cgroup 与资源快照另存私有原件。

## 4. 真实科学状态和接受语义

科学入口参数使用原 `--manifest-sha256` 和 `--source-freeze-sha256`，没有沿用旧训练入口的参数名称。`--output` 在科学入口执行前必须不存在，由原 Evidence create-only 创建。

原程序保留六个候选：original、silence、四个固定 ridge。`review_result.py` 在结束后只用标准库复核 64 例逐例损失、原固定 train/validation 保留门、以 validation NDU 和名字打破并列的选择、SELECTION 原件身份，以及完整 EVENTS 中选择提交先于任何 test forward/head 的顺序。原数据 loader 会预先校验 test 字节；它不代表使用 test 选择候选。

下列三个原状态均可成为有效完成：

| 原科学状态 | 包装解释 |
| --- | --- |
| `COMPLETED` | 有候选且实际模型 train/validation 门通过。质量标志另行报告。 |
| `COMPLETED_NO_ELIGIBLE_CANDIDATE` | 无候选过固定门，未做 test forward、未改权重；保留所有失败候选。这是有效负结果。 |
| `COMPLETED_REJECTED_ACTUAL_GATE` | 候选实际前向未过固定门，原程序精确回滚到起点；保留候选 checkpoint/重建结果及所有失败证据。这是有效负结果。 |

接受仅核 train/validation；test 是选择之后的描述性评价。`speech_development_mse_below_silence` 为 false 不触发重试，也不能归为环境失败。reject 时私有 checkpoint 与重建数组仍描述被拒候选，而 `final_in_memory_parameter_identities` 描述回滚后的原模型，报告必须保留这个区别。

包装读回不新增模型调用或 inverse solve。它从原事件重算前向、缓存 head、Gram/RHS/residual product 和 bias fold 的原统计，核实际计数与 RESULT 一致。解线性系统、SVD、elementwise、I/O 等不在原 MAC 报价内，不声称该数等于硬件总成本。common NDU 调用数 16（无候选）或 24（完整选中路径）是由冻结源推得的标量调用数，明确不当作新增仪表实测计数。

## 5. 科学状态与证据包装分开

`RUN_RECEIPT.json` 先保存科学监督、身份闭合和结果读回状态。收集失败只另写 `COLLECTION_FAILURE.private.json`；不重写真实科学状态，不再次执行模型。所有原件、原日志、失败 traceback 和 `.tmp`/部分文件保留原位；任何容量门失败也不会删除它们。

`PRIVATE_EVIDENCE.zip` 按原字节收录本次执行元数据、原日志、科学 JSON、失败与部分工件，包括私有候选张量；不重复打包 14 原输入及 source payload。私有 archive、每成员及 ZIP CRC 均核验，并由私有 manifest 绑定。私有包不得上传 Git。

`PUBLIC_EVIDENCE.zip` 排除 `private/`、私有 locator/输入清单、所有 PT/原始媒体及非文本。可公开科学 JSON/事件保持原字节；带私有绝对路径的失败或日志另生成明确标注的 `explicit_redacted_projection`，绑定原件 bytes/SHA，原件本身不改。公共清单逐成员区分原字节、投影和未发布原件，并绑定完整私有包身份；不能说投影与原日志逐字节相同。

外置清单和收集回执是在 archive 封闭后创建，不嵌入自身形成哈希循环。最多 128 个原件、单件 32 MiB、原件总额 224 MiB、公包 32 MiB；超界是包装阻断，原件和已形成 archive 保留。公共包仍需根代理读回审核后才能发布；本草稿不授权自动采用权重或生产部署。

## 6. 草稿资格与尚待执行

本轮只运行本地 AST/原件字节身份检查和请求构建器。未 import wrapper/science，未做神经前向、反向、ridge fit 或 NDU inverse，未派 H staging/science。源标识 9915839 不因恢复本地临时目录改变；当前机器的 Python/Torch 也不被误称为 ROG 的实际执行环境。

下一步是根代理审读本草稿及唯一包装 SHA；之后按已有授权在准确的新目录提交一次 source-only stage，读取其原 receipt 后再提交唯一 science 请求。失败、无候选或回滚均保留，没有自动重试分支。
