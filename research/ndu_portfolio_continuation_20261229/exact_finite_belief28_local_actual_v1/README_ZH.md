# 精确有限联合信念：28 案本地实际资格

本包记录一次已经完成的有限合成联合模型资格运行。原科学报告和 ROOT 独立验收均通过：固定 28 次 `update` 调用，8 个功能案例、20 个预期拒绝案例；8 个功能案例的手算值与独立整数参考一致。结论范围是 `EXACT_FINITE_SYNTHETIC_JOINT_MODEL_ONLY`。

这是一次标准库精确有理数资格。神经模型调用、native 调用、数值求根和权重更新均为 0。真实 encoder、critic、自然核误差、自然校准覆盖率和完整物理费用尚未闭合；原报告中的 `null` / `false` 保留。

## 实际结果

| 项目 | 原记录 |
|---|---:|
| 科学提交与实际执行 | 1 次；没有自动重试 |
| 同任务原元数据 freezer | 1 次；该阶段科学调用 0 |
| 案例 | 28 = 8 功能 + 20 预期拒绝 |
| `update` 调用 | 28 |
| 独立整数参考案例 | 8 |
| 原资格检查 | 5,463 |
| 科学监督耗时 | 5.011634404 s |
| 科学树含清理耗时 | 5.011771646 s |
| 元数据与科学树共享耗时 | 6.702737799 s |
| 外层最终摘要写出时耗时 | 9.584839816 s |
| 宿主工具权威终态 | 原 session 33543，exit 0 |
| 原输出 | 128 文件，1,756,440 B |
| 宿主两流 | stdout 436 B；stderr 0 B |
| 输出与宿主两流合计 | 1,756,876 B |
| 最大单文件 | 1,062,897 B |

所有时间均来自本次原始回执，不是相对于其他实现的速度结论。8 个功能案例包括固定有理模型、零概率观察分支、稀有观察、外部变异隔离和固定边界规模；完整输入与结果分别保存在各案例目录。20 个拒绝案例保留实际异常码和调用记录，没有将意外报错归入预期拒绝。

核心记录的工作量包括 8,266 次 canonical gcd、8,270 次系数检查、9,629 次分数加法、1,057 次分数乘法、145 次分数除法和 28 次支持检查。它们是冻结计数模型的原记录；`integer_limb_work` 和 `physical_cost` 仍为 `null`。

## 三层原件与验收

`actual/` 保留本次 128 份原件，其中 `actual/results/science/` 是 111 份科学输出。三个原清单的非自身成员数分别为 127、124、110；各清单包含自身后的字节数也已重新核对。`host/` 保存真实宿主 stdout、stderr、原工具退出记录和启动前精确 argv。

Runtime 的只读读回核对了 204 个唯一文件身份和 1,533 项清单、路径、资源与记录联结。ROOT 另行读取全部原件，核对输入 seal、候选 seal、8 组手算与整数参考、拒绝码、固定总工作量和全部进程树的 ECHILD。两个 reader 都未导入候选、重新调用 update 或重算科学案例。

- 原科学报告：`actual/results/science/QUALIFICATION.json`。
- 原科学终门：`actual/results/science/TERMINAL_GATE.json`。
- 原执行回执：`actual/results/RUN_RECEIPT.json`。
- 原外层回执：`actual/LOCAL_OUTER_RECEIPT.json`。
- Runtime 只读读回：`reviews/runtime/ACTUAL_ORIGINAL_READBACK_V1.json`。
- ROOT 独立实际验收：`reviews/root/ROOT_ACTUAL_READBACK_V1.json`。

各 receipt 的 `passed_before_*` 是写入时快照。最终接受同时依赖原工具 exit 0、持续时限检查、owned-tree ECHILD 和本次完整原字节读回，不能只取较早的通过字段。

## 源码和运行环境

本次实际使用 Python 3.12.16、单 CPU affinity `[0]`、每进程 AS 256 MiB、单文件 FSIZE 2 MiB；原内部 60 s、整树共享 90 s、外层 120 s 和 128 文件 / 32 MiB 输出帽保持。宿主两流的 128 KiB 预留被计入 32 MiB 总预算，实际只用了 436 B。**AS 是逐进程限制，聚合 cgroup 内存限制没有得到证明。**

同一任务先运行原 metadata freezer。实际检查 43 份源码、25 个 AST 和 1 个 update 调用点，并生成 4 份真实 metadata；仅在它们与预期身份一致后启动一次科学入口。这 4 份实际原件保存在 `actual/results/metadata/`。四个生成原件、43 个科学来源和 10 个运输 Python 的前后身份均未变化。

43 份原科学源码已经逐字发布在固定 commit `f6e3c9529bd8f1e450b5b7be42dfb9327211b1cc` 的 `research/ndu_portfolio_continuation_20261229/source_drafts_v1/exact_finite_belief_qualification_v2/`。本包的 `SCIENCE_SOURCE_REFERENCE_V1.json` 列完整相对路径、SHA-256 和 Git blob；不再复制第二份科学源码。该 portable 包只恢复了原核心的 3 份执行源和已知文档；两份旧 metadata 的缺失仍按原 pin 引用，未声称完整旧包恢复。

`transport/local_v1/` 保留实际本地运输源码、RUN、模板、环境观察和 ROOT 实际授权；`transport/actions_v2/` 保留此前未激活的 Actions 运输及 V1 历史。重复的继承源按各自冻结布局原样保存，`PUBLICATION_MANIFEST_V1.json` 给出对应原始路径和身份。目录中的 workflow 只是 `.yml.txt` 文本，未安装或激活 GitHub Actions。

原本地 RUN 和模板中的 `SOURCE_ONLY`、`NOT_AUTHORIZED`、`actual_metadata_execution=false` 等字节表示各自冻结时点；之后的单独 ROOT 授权、真实四 metadata 和本次原始结果建立后续状态，不回写旧文档。

## 历史与范围

原科学 V1 的时限与首异常保留问题、Actions V1 的 schema/首异常范围问题、V2 精确修订和独审均保留。它们是执行前源码审查历史；本包没有把未执行的旧版本写成已运行。HeptaRuntime 的本次只读请求在 audit 阶段被拒绝派发，该证据不能推出云容量耗尽。本次使用新本地路线，旧 UNKNOWN 作业未被重放或释放。

本包不建立自然世界的联合信念模型，不给学习先验或 encoder 的误差上界，也没有得到自然数据上的收益、训练改进或端到端费用优势。精确有限合成模型的通过与这些未识别量分别记录。

出版只复制已验收原件并增加身份索引和本文。分组提交遵守小逻辑组，生成的输入、JSON 证据和机械差分单独列入清单；没有为出版增加科学运行或修改原结果。
