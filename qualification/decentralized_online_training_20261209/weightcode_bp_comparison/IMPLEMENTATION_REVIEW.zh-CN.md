# 同主机 SCAN BP 对照：v2 可执行源码审查说明

## 当前状态

本目录已经提供 `prepare → fit × 3 → freeze-terminals → readout` 的完整实现。当前只做源码核对、精确分数算术和协议故障测试；**真实 BP 模型 forward、Torch autograd、optimizer step 均为 0**。没有生成 BP child，没有读取任何 BP sealed 输出，也没有得到 BP 性能结果。必须先完成真实 meta 形状检查、独立代码审查和物理命令批准，再进入数值训练。

v2 `PROTOCOL.json` SHA256 为 `dd8953dc53522f0ac92f7764b21432b525106094afc5c940e5566ed5da8b41d3`。它在训练前明确完整成功/已知失败/未知终态的处理，没有改变三种 recipe、数据、学习率、step 网格、选择规则、资源门或超时预算。v1 的 CODE_FREEZE SHA 为 `719853073165e0dd655ef2fbb3c9ebc7beaabcaea4a7dfe59e8208499e5475cd`，完整快照保存在 `pre_terminal_policy_v1/`。`bp_kernels.py` 仍为 `815a326500ad65d99a7c9ed54275f6598e0621ecf8378c18d64627e66f643c18`，`meta_resource_precheck.py` 仍为 `85d7b941d13726a5ccd4812b8b5a675dc85a2fedcc1cac2cec6b6044bba047fd`；实际环境尚未 import-ready 时不运行它。完整新身份见 `CODE_FREEZE.json`，完整变更见 `TERMINAL_POLICY_V1_TO_V2.diff`。

## 1. 数据准备仅做重建和身份核验

`run_bp.py prepare` 需要外部传入的源码 freeze SHA 与实际 meta 回执 SHA。它从固定官方 source snapshot 创建新的 558 文件执行副本，并核验 Git blob 与可用 SHA256；已有 `__pycache__` 和未跟踪文件不会进入副本。它再复制 12 个 HF 文件、原 SHA256SUMS 和七个原始 SCAN 文件，严格验证原摘要。所有运行目录和输入目录分离，已存在输出目录拒绝覆盖。

此阶段读取原参数数组、导入 forward 定义，但不调用 forward。用原 `build_condition_splits`、`check_disjoint` 和 canonical `params_sha256` 验证五个 private split 与公开 sealed split；用原语法生成器建立固定 4,000 行，并独立对照 tasks.txt 标签。完整经验、生成行、顺序、重复、每方法 fit IDs、所有 check/select/sealed 的 ID 交集都保存。不会构造作者 active-store index，也不声称完整 `run_reference/execute_run` 的 active-store gate 通过。

实际 meta 报告的三个 shape profile、重复 storage 的唯一计数、参数字节和工程内存公式会独立重算。只有预先确定的 full-batch 或固定 accumulation256 分支可以进入 lock；不能在候选数值或 check 结果出现后选实现。准备结束再次核验原源、副本、HF、SCAN、meta、协议和执行源码，生成完整 `PREPARATION_LOCK.json`。训练子命令只有匹配外部批准的 lock 才能继续。

## 2. 官方 full-batch 路径的观察器

`bp_kernels.official_generation` 直接调用原 `scan_generator`，它继续使用原 `SG.adam_checkpoints`、`token_loss`、Adam 与 frozen-entry 检查。记录器暂时包住 parity、saliency mask 排序、Adam trajectory 和参数 export；所有 wrapper 返回原调用的同一结果，不改参数、梯度、随机种子或损失。`finally` 恢复原函数引用。

参数 export 发生在原 checkpoint loss 之后。每个 checkpoint 先保存完整 generated child，再返回原参数字典；调用原生成器之后验证八个 config、slot 顺序及返回 child 的 canonical identity 与保存的一致。新增 artifact I/O 会增加测量时间，因此每个 checkpoint 的 artifact 秒数单独记录，不能把包含 I/O 的 wall 当纯矩阵运算时间。

## 3. accumulation256 的准确差异

当且仅当 meta 资源门选择回退时，使用 `global-token-mean-accum256-v1`。该路径保留原 fit rows、trainable names、seed、两条学习率轨迹、Adam 选项、per-tensor 19% mask 和八个 checkpoint。

每段计算 `cross_entropy(..., reduction='sum') / N`，其中 N 为全体有效 OUT token 数；每个完整 fit batch 只执行一次 optimizer step。这里各行恰有 48 个标注位置，代码也显式核验。一次 4,065 行迭代为 15 段 256 行和最后 225 行，不把尾段当作与完整段等权的 batch mean。saliency 梯度采用同样全局分母；checkpoint loss 也按段加总后除 N。固定模型没有跨样本的 batch normalization 或 dropout，因此实数目标相同，但 FP32 reduction 次序不同；没有逐比特等价声明。

回退路径不额外增加“遇到非有限损失就提前终止并换超参”的规则。与官方路径一样先完成并保存原网格，再检查冻结坐标、候选有限性和 patch 约束。非有限原始数组仍可作为失败证据保存，不能用 JSON `NaN` 偷渡成功；诊断标量以明确的 nonfinite 字段编码。因原 frozen-entry 检查失败而终止的方法也是失败，不生成补充候选。

两条轨迹的计时起点均包含 rebuild/optimizer 初始化和 checkpoint loss；参数保存时间另列。训练生成与经验验证、parity、patch/check/selection、最终读出、全部 phase wall 分开报告。专用 cgroup 的 cpu.stat 前后差值用于完整 CPU；memory.peak/events 同时保留。外部 supervisor 仍需保留实际资源、退出码和 whole-task timeout 回执。

## 4. 候选、选择和最终读取

每方法先完成并保存全部八个候选，再创建原 `JointPatchCheckOracle`。实际 baseline check 错误数必须与 private.json 相符。每个合法候选经过原 delta writer 和 patch executor；记录 generated child 与 applied child 的 roundtrip 差异，最终评分的始终是 applied child。合法查询最多八次，拒绝候选不消耗查询但保留原始记录。没有任何有效候选时，该方法失败；不把只有 base 的空网格写成完整训练结果。

主要选择为原 `choose_final(S_new + S_old)`；严格诊断先过滤 `broken_old == 0` 再用同一规则，base 共同竞争。每个成功方法保存这两个确定选择、完整 oracle log、输入/child 文件 SHA 和 fit IDs。三个方法都必须有已审阅的实际停止证据，所有成功方法的选择同时冻结；失败方法没有合格选择，未知终态阻止 readout。最终执行还会用原选择函数重算所有成功方法的两条规则，并核验被选 child 的 canonical SHA 与原已计数 query 一致。

readout 只对去重后的 canonical child 进行一次完整公开 sealed 预测，顺序固定为 base，然后按 SHA 排序；最多七个不同模型。new/old 部分保持原 1024 外层 batch 顺序，使用原 NumPy forward、predict、part_summary 和 construction_masks。相同 child 跨方法/规则复用同一保存预测。主要与严格规则结果都报告；另外给出拟合 ID 内/外的分层结果。没有 V_select 或 sealed 驱动的新选择，也没有新 Hepta 80 题调用。

## 5. 未知终态、输入变更和失败

每个 fit 与最终 readout 都在准备目录下使用 create-only phase marker：`O_EXCL`、文件 fsync、父目录 fsync，必须在任何真实模型调用前完成。已有 marker、失败、崩溃或未知 launch 不自动清除和重试。该门是本次固定准备目录内的协作执行约束；它不提供跨主机、跨新复制目录的全球 at-most-once 认证。

每个 phase 在 `finally` 复核完整输入清单、执行源码和 reservation；readout 还复核全部成功/失败方法文件、预约、外部停止证据、成功方法原选择及所用 child。任何后置故障都会清除 `execution_complete`，原始结果保留。固定内部 phase 时间有末尾检查，外部 supervisor 的硬上限仍是独立必需条件。最终 fit/readout JSON 采用临时文件 fsync、原子 rename、父目录 fsync；若因 kill/OOM 来不及写终态，已保存 checkpoint/日志与 marker 保留，不推断成功。

新增 `freeze-terminals` 不导入 Torch/NumPy。它要求按外部 SHA 固定的已审阅停止声明，并保存该声明引用的原 supervisor 回执 bytes，拒绝 unknown/running、重复 job、多个 attempt、不匹配输入 lock 和资源/时间合同。声明与回执本身由独立审阅者核对实际 scheduler 状态；代码不提供外部 scheduler 认证。每方法原始保存目录和 phase marker 都加入冻结并在 readout 前后重核。

外部 exit 0 还必须与内部完整八候选成功、预算、零 sealed 调用、原选择和输入完整性一致。已确认 failed/timed_out/killed 方法一律不选择已有 checkpoint。任何明确共享输入完整性错误阻止全部读出；其他方法的资源/数值/执行失败不会阻止完整成功方法按事前政策报告，但失败方法原样保留。所有成功选择在任何 sealed forward 前同时固定，读出不能只挑其中好看的方法。

全部失败时只产生明确的零调用行政摘要，`execution_complete=false` 且 `usable_bp_result=false`；不会调用模型，不创建 sealed once marker，不报告编辑方法获胜。终态清单一经 create-only 固定，任何后续 fit 都拒绝。一个成功、两个失败的声明也必须包含全部三种实际停止证据，不是忽略失败方法。

## 6. 零数值测试及剩余实际门

`test_protocol_zero_numeric.py` 共 23 项控制。原 15 项保留（其中旧“缺失完整 fit”控制调整为缺失新终态清单），新增 unknown 拒绝、半网格拒绝、已知失败无可选 child、共享输入故障阻止全部、已停止超时但无优雅记录、全失败零调用、一个完整成功加两个失败、冻结后 phase marker 变更拒绝。它仍用精确 Fraction 标量替身检验不等长分段必须共用全局分母，并检验原选择规则、资源分支、storage alias、已有 marker 重入/并发、后置输入失败覆盖成功和默认不执行。测试中的停止回执和成功记录是明确的合成协议控制，不能充当实际 supervisor 或模型证据。测试没有导入真实 Torch/NumPy、运行模型或计算实际梯度。

还必须获得实际 meta 报告、准备输入 lock、三种实际停止证据和可得 fit 回执、独立批准的终态清单，以及成功方法的一次去重最终读取、所有原始 child/patch/prediction 和外层 cgroup/终态证据。只有三种方法都完整成功，才能报告三 recipe 的完整结果；失败不能被算成方法性能差或编辑优势。没有结果时，不能把内存形状分析、控制测试或编辑程序的 257 个改值当作训练速度胜利。
