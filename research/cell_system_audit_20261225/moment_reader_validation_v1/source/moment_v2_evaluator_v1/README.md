# Moment 方法的独立 V2 配对评价 V1

状态：静态准备，尚未执行 Reader、打开 V2 标签或产生科学选择。模板不可执行。post-result 数值核验已实际完成：job 1a2ac616c63-d253-24d52，result 5287B SHA a61b26a1…，candidate 1151B SHA 35e507b0…。根须用这些真实原件及完整 terminal pins 创建新的 V2 narrow GO。

## 两层实际数值来源

方法标识仍是 `T1_schur_moment_ridge_v1`。实际 moment V3 的结果 `d883427c…` 必须保持 `FAILED_NO_CANDIDATE`，candidate=null。入口不接受将它改成成功。

本 evaluator 只允许真实完成的 `q24_diagonal_normal_bound_post_result_v1` 产生新候选。其 verifier source manifest 固定为 `4321e1a5f9b345b811536b77d18007900d9fb2d26cd4f30f2705054843456996`，保留原唯一 raw/input、原精确目标、原 RNE+box 与 `2^-30` 数值门，没有第二次求解。结果须为 `POST_RESULT_NUMERIC_CANDIDATE_ONLY`，且有完整 actual request/exit/witness/stdout/stderr；缺失、拒绝或 timeout 均不准入。

moment_v2_evidence.py 先验证 V3 原失败、actual input/raw 和 source 11 成员，再验证 post-result 的独立 source 11 成员、GO、精确 gap、完整候选语义和 durable terminal。新候选的全部非塑性字段必须与原 parent 一致。

## 全部 151 行与固定门

V2 原 role_counts 为 151。parent 与 candidate 分别执行三次真实 owned_chunk，各为 64、64、23 行。

| Actual stage | Actual checkpoint slot | Ordinals | 每侧 Reader 数 |
|---|---|---|---:|
| validation_parent | parent | 0, 1, 2 | 151 |
| validation_candidate | candidate | 0, 1, 2 | 151 |

总量严格为 302 Reader，native=0，solver=0，training Reader=0，selected-next-use=0，E=0。没有依结果增加调用、重试或重新拟合。

两组全部原始 A2 结果经 raw_projection.original_invocation 重新核验后，PREDICTIONS_COMPLETE.json 完成文件与父目录 fsync。LABEL_OPEN_INTENT.json 也先持久化，才允许一次完整 V2.labels.jsonl 读取。V1 inputs/labels、training-role 文件和 E payload 对 evaluator 进程不可读。

直接调用原 exact_metrics.measure("V2", …) 和 numeric_selection：subject/class-balanced Brier gain **严格大于** 1/512，balanced accuracy 下降 **不超过** 1/50。没有阈值或样本顺序调整。

拒绝时 selected_source_head 严格等于原 parent pin fad92aaf…；对应真实验证 owner 的完整 payload 必须与该原件同字节。接受也只记录 CANDIDATE_SELECTED_FOR_SCIENCE_ONLY。本包不执行 owner next-use，不修改既有 product owner，不赋予生产采用权限，也不关闭 StudyChain。

## 原 A2 接口与新作用域

已从原冻结 A2 manifest 636b7b3f… 的 18 个 Rust 成员逐件核对 bytes/SHA，来源为 pocket4 的 hepta-cell-fcf2-learn-a2-capacity-b2-static-20261223-v1/source；没有使用后来变动的 owner checkout。

contract.rs 允许不超过 128 字符的合法 StableId、owned_chunk 1–64 行。driver/canonical/features/cell/publication/owned 将实际 scope/run 绑定到原 owner、CURRENT、feature 和 Reader 路径；没有旧 V1 ID 前缀要求。无需改 Rust 或换 binary。

六个新 invocation 使用 a2.msr1.v2.s0.vp.p.000 等名字，scope/run 另绑定新的 study_id。保留原 A2 schema、slot、ordinal、profile、owner lease 和真实 clock。learning_generation=2 是既有 A2/V2 输入字段，不声称新增正式训练第二代，不调用 train_candidate 或 StudyChain.close_generation。

moment_v2_runtime.py 复用原 UnitSession、Phase、process_once、finish、actual receipts、checkpoint、owner CURRENT、raw journals 和 qualified binary 检查。没有以离线 affine 预测替代实际 Reader。

## 完整源码与控制

ORIGINAL90_SOURCE_MANIFEST.json 原样保留实际 manifest 9f1f53c1…。90 个 runtime/reference 成员保持原 bytes/SHA，只添加 source 下的 moment_v2_entry.py、moment_v2_gate.py、moment_v2_access.py、moment_v2_runtime.py 和 moment_v2_evidence.py。

FULL_SOURCE_MANIFEST.json 完整列出 95 个运行成员。根将它原样放入新 source 根的 SOURCE_MANIFEST.json，并复制核验原 90 成员及新增五成员。入口会核验完整 95 文件集合；此 overlay 目录不能直接执行。

EXECUTION_INPUTS_TEMPLATE.json 含已知实际旧 pins，已填实际 post-result/candidate/terminal，新 source/study/output/transport 留空。GO_TEMPLATE.json 是 TEMPLATE_NOT_GO，实际新 GO 必须绑定新 input/source、旧失败 result、新 post-result、candidate、profile 与完整 SCOPE。旧 GO 仅用于历史来源核对。

新 output 和短 transport 根必须不存在，且在所有原 source/control/result/data/job metadata 目录以外。原 profile 的绝对 lease 不续期、不改名，并须覆盖完整 1200 秒评价预算。

    /usr/bin/python3.14 -I -B <新完整source>/source/moment_v2_entry.py
      --inputs <新preparation>/EXECUTION_INPUTS.json --inputs-sha256 <实际SHA>
      --go <新preparation>/ROOT_GO.json --go-sha256 <实际SHA>

## 实际成本与终态

使用新 HeptaRuntime job/cgroup，原 runtime owner contract 和 runner 身份不变。入口在 source/input admission 前捕获 prospective 时钟；随后所有 admission、Reader、原件核验、评分和保存共用不可刷新 1200 秒 deadline、2 GiB memory、512 MiB unit output。

实际外层 request 须 timeout=1300s、CPU quota=100%、memory=2GiB，入口会读取原 request 核验。额外 100 秒只用于外层终止与终态收集，1200 秒后不能再发 Reader。内部末次采样排除最终 write/exit 尾部，根须核对实际 exit/witness、完整日志与外层资源成本。outer log 没有硬 cap，独立报告 seen/stored 字节，不能用 unit artifact 限额替代总成本。

原数据准备、256 native、两个历史 solver、数值诊断和旧 V1 的成本保持原来源。本次独立 302 Reader 预算不把历史成本归零，也不冒充原完整研究的剩余额度。

Python access hook 只允许六个按序的原 binary dispatch 与原环境，并预留至多 302 Reader；拒绝其他进程、native loading、数值包和旧文件修改。/dev/null 的固定 Linux 字符设备 O_RDWR 例外仅服务真实 Popen stdin。Rust child 内部既有 owner 操作保持原合格语义；hook 不声称是子进程 OS sandbox。

每个 A2 chunk 保留完整输入、过程和 owner/journal。PAIRED_INPUTS、PREDICTIONS_COMPLETE、LABEL_OPEN_INTENT、ORIGINAL_PAIR_METRICS、SCIENTIFIC_SELECTION_RESULT 和 V2_EVALUATION_RESULT 串联旧失败、新 post-result、实际预测、唯一标签读、精确门与新成本。

失败保留 V2_EVALUATION_FAILURE、已预留调用和未闭合 phase；不存在的原件保持 unknown，不补造零成本或成功。成功也须等实际 outer durable exit 核验后再报告。

准备期仅 source inspection、AST 与 hash；没有 import 执行源码、运行测试/Reader/solver/native、打开 V1/V2/E payload 或写 Git ref。根协调独立审阅和实际执行。
