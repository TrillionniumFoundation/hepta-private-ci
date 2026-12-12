# 同主机 SCAN BP 对照：可执行源码审查说明

## 当前状态

本目录已经提供 `prepare → fit × 3 → readout` 的完整实现。当前只做源码核对、精确分数算术和协议故障测试；**真实模型 forward、Torch autograd、optimizer step 均为 0**。没有生成 BP child，没有读取任何 BP sealed 输出，也没有得到 BP 性能结果。必须先完成真实 meta 形状检查、独立代码审查和物理命令批准，再进入数值训练。

`PROTOCOL.json` 的既有 SHA256 为 `0bf0204fe6cd4f2c25739e5b393ac1cd7f9d6346419c3c5b7f8a75d328793a2c`，本轮没有改变三种 recipe、数据、学习率、step 网格、选择规则、资源门或超时预算。`meta_resource_precheck.py` 仍为已经审阅的 `85d7b941d13726a5ccd4812b8b5a675dc85a2fedcc1cac2cec6b6044bba047fd`；实际环境尚未 import-ready 时不运行它。完整源码身份见 `CODE_FREEZE.json`。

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

主要选择为原 `choose_final(S_new + S_old)`；严格诊断先过滤 `broken_old == 0` 再用同一规则，base 共同竞争。每个方法保存这两个确定选择、完整 oracle log、输入/child 文件 SHA 和 fit IDs。三个方法都完整结束并冻结选择之前，readout 拒绝运行。最终执行还会用原选择函数重算两条规则，并核验被选 child 的 canonical SHA 与原已计数 query 一致。

readout 只对去重后的 canonical child 进行一次完整公开 sealed 预测，顺序固定为 base，然后按 SHA 排序；最多七个不同模型。new/old 部分保持原 1024 外层 batch 顺序，使用原 NumPy forward、predict、part_summary 和 construction_masks。相同 child 跨方法/规则复用同一保存预测。主要与严格规则结果都报告；另外给出拟合 ID 内/外的分层结果。没有 V_select 或 sealed 驱动的新选择，也没有新 Hepta 80 题调用。

## 5. 未知终态、输入变更和失败

每个 fit 与最终 readout 都在准备目录下使用 create-only phase marker：`O_EXCL`、文件 fsync、父目录 fsync，必须在任何真实模型调用前完成。已有 marker、失败、崩溃或未知 launch 不自动清除和重试。该门是本次固定准备目录内的协作执行约束；它不提供跨主机、跨新复制目录的全球 at-most-once 认证。

每个 phase 在 `finally` 复核完整输入清单、执行源码和 reservation；readout 还复核三个原选择及所用 child。任何后置故障都会清除 `execution_complete`，原始结果保留。固定内部 phase 时间有末尾检查，外部 supervisor 的硬上限仍是独立必需条件。若因 kill/OOM 来不及写终态，已保存 checkpoint/日志与 marker 保留，不推断成功。

## 6. 零数值测试及剩余实际门

`test_protocol_zero_numeric.py` 共 15 项通过。它用精确 Fraction 标量替身检验不等长分段必须共用全局分母，同时检验原选择规则、资源分支反例、storage alias 不一致拒绝、已有 marker 重入/并发拒绝、后置输入失败覆盖成功、默认不执行、未完成方法阻止 readout。测试没有导入真实 Torch/NumPy、运行模型或计算实际梯度；这些控制测试不充当 BP 性能或数值一致性实验。

还必须获得实际 meta 报告、准备输入 lock、三种完整 fit 回执、一次去重最终读取、所有原始 child/patch/prediction 和外层 cgroup/终态证据。任何一个缺失都会限制结论。没有结果时，不能把内存形状分析、15 项控制测试或编辑程序的 257 个改值当作训练速度胜利。
