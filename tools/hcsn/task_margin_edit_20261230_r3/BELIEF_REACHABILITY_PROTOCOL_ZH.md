# 25 维已存信念列：两个固定 TRAIN 可达性探针协议

## 事前范围

本协议与三个 Python 源文件先发布，再执行 HCSN+b 和 EWMA+b 各一次 HiGHS LP，总计只计划两次。该单位仅增加同一条已保存的 unknown_bayes 分数列；原核心、24 维特征、原 F32 prior、24 个 RMS、四个修复镜像对及各自 354 条约束均不改。

这不是新留出面板。旧测试已经被研究者看到，属于设计背景；本轮只解码旧 TRAIN 与字段，0 新种子、0 神经核心调用、0 Bayes 过滤器重放、0 BP/梯度下降。HiGHS 仍是优化器，不能称为“零优化”。

## 固定输入与模型

- 原 R2 结果包：tools/hcsn/task_edit_20261230_r2/results/TASK_EDIT_RESULTS.zip，SHA256 7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9。
- 原 24 维可达性包：本目录 results/REACHABILITY_V1.zip，SHA256 e7a002482412bcfe0174d25d32dae52f4523d4a99126ca61a990e9f13a1d8680。
- 该包原始 RESULTS.json SHA256 9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4。它给出原始约束、RMS 与身份；不从新结果另选目标。
- TRAIN 为 384 行/192 个镜像对。新列 b 直接读取其中 scores.unknown_bayes，两个表示用完全同一列。
- S_b=sqrt(max(mean_TRAIN(b^2),1e-12))。旧 24 个 RMS 直接沿用原记录并复核；新 prior 的第 25 个系数为零。
- 新 F32 字段形状为 2×25，保持两行精确中心化。实际有效权重是 W[1]-W[0]。

原四个修复镜像对为 seeds 12010000、12010004、12010007、12010010，共八个旧错误。纠错行目标为真标签，边际 0.0001；其他原正确静态行和全部动态行按原记录保护旧符号，边际 max(0.05 abs(old score),0.0001)。各表示仍是 8 条纠错、90 条其他原正确静态、256 条动态，共 354 条。不保护所选错误行的错误旧符号，不改边际，也不试另一组对。

b-alone 原有失败作为明确对照保留：它违反 16 条约束，分别为 2 条所选纠错、2 条原正确静态、12 条动态；新求解开始前复核总数。现有旧测试优势不允许把它直接认领为新编辑成功。

增加一列 b 是新的表示/状态模型。实际推断需要原 12 假设 bank 的 24 个预测浮点状态、23 个连续自由度及事件/日志记账；不能把单输出列误称为只增加一个内部状态，也不能把它的收益归为 HCSN 独有。

## 唯一优化与预算

令 H_new=[H,b]，S_new=[S_old,S_b]，X=H_new/S_new，beta=S_new*w，beta0=S_new*w0。对每个原约束行以其固定符号 s_i 构造 A_x。

    minimize sum_j z_j
    subject to A_x beta >= 1.1 mu
               z >= beta-beta0
               z >= beta0-beta
               z >= 0

每个 LP 为 50 个变量、404 条不等式。内部不放预算上限；先求最小浮点目标，再检查实际 F32 字段是否满足同一数值预算 4：

    sum_{j=1}^{24} S_j abs(w_j-w0_j) + S_b abs(w_b) <= 4.

这保留旧坐标的预算含义，并给新坐标明确计价；不是换基后偷换度量。旧 24 维不可行证明仍对 w_b=0 的子模型有效。

求解顺序固定为 HCSN+b、EWMA+b。method=highs-ds，presolve=True，maxiter=10000，time_limit=10 秒，primal/dual feasibility tolerance=1e-9，steepest-devex。只解一次，无重试候选、无公式/超参数搜索、无预算扩大。调用前计数，记录全部状态、迭代、耗时；若外部准备或执行失败，按实际调用数保留，不冒称已完成两个。

## 实际存储与精确下界

最优 beta 若可用，先实际存储 W[0]=float32(-beta/(2*S_new))、W[1]=float32(beta/(2*S_new))，再验证。新 belief_guard.py 只固定支持 25 维，不修改旧 guard.py。

所有存储数按精确二进有理数处理。预算检查计算两行差形成的有效权重变化，不用理想 beta 代替实际字段。对每一约束行计算精确点积，并覆盖两次 F64 点积及相减的误差：

    error <= gamma_53 * sum_{j,k} abs(H_new[i,j] * W[k,j])
             + 104 * 2^(-1074),  gamma_53=53u/(1-53u), u=2^(-53).

要求目标符号乘精确分数减此界仍不小于原 mu，并检查实际计算值处于界内。条件是有限已存 F64 特征、F32 权重提升到 F64、round-to-nearest、无溢出与渐进下溢。它不包围特征生成或 Bayes 模型误差。

对偶使用原始 25 列 A=diag(s)*H_new。由同次 LP 边际提出非负 lambda，再以 Fraction 精确计算 t=max(1,max_j abs((A^T lambda)_j)/S_new[j])，取 lambda_bar=lambda/t。核验 lambda_bar>=0、abs(A^T lambda_bar)<=S_new，则：

    L=lambda_bar^T(mu-A*w0)
      <= inf { sum_j S_new[j]*abs(delta_j) : A*delta >= mu-A*w0 }.

只在 L>4 时，才声称这些固定存储行与扩展模型在预算内不可行。HiGHS infeasible 状态单独不能承担该结论。L<=4 也不证明可行；成功必须由实际 F32 字段通过全部弱边际和预算来构造。浮点最优目标对应 1.1*mu，下界对应较弱 mu，不混为同一精确对偶间隙。

独立 verify_belief_reachability.py 不导入求解或 guard 模块、不调用 LP；从两原始输入包重建新增列、原约束、旧基准、尺度和实际预测，再核完整对偶及存储误差条件。结果包含新检查身份。

## 执行、产物与可主张范围

优先使用已分配的 HeptaRuntime Colab CPU，profile=public-ml-600s-work1g-art32m-v1，独立 request；先 fresh plan，再 execute、collect、release。没有 ready 资源时才用另行记账的小 CPU。实际 provider/Python/NumPy/SciPy 版本和源摘要必须写入结果，不把控制端 ROG 冒充科学执行环境。原 ROG 条件性任务已另行恢复归档于 50cd7c78；不重启该任务。

科学求解与独立检查分别限时 60 秒；云资源请求限时 180 秒用于环境准备、运行和打包。输入摘要及源码语法检查不调用 LP。保留全原始 RESULTS.json、实际 FIELDS.npz、独立检查、失败和完整来源。不得在失败后追加另一个配方或调大预算。

在仓库根目录运行，SOURCE_COMMIT 使用本协议及全部源码发布后的完整提交：

    python -B -m tools.hcsn.task_margin_edit_20261230_r3.belief_reachability \
      --training-archive tools/hcsn/task_edit_20261230_r2/results/TASK_EDIT_RESULTS.zip \
      --old-reachability-archive tools/hcsn/task_margin_edit_20261230_r3/results/REACHABILITY_V1.zip \
      --output-directory /new/output \
      --source-commit SOURCE_COMMIT

    python -B tools/hcsn/task_margin_edit_20261230_r3/verify_belief_reachability.py \
      --training-archive tools/hcsn/task_edit_20261230_r2/results/TASK_EDIT_RESULTS.zip \
      --old-reachability-archive tools/hcsn/task_margin_edit_20261230_r3/results/REACHABILITY_V1.zip \
      --result /new/output/RESULTS.json --fields /new/output/FIELDS.npz \
      --output-file /new/output/INDEPENDENT_CHECK.json

若通过，只能称为“新增信念状态下，这组固定 TRAIN 修复与保护约束在预算内可达”。不称旧 24 维证明被推翻，不称旧数据重新成为未见测试，不称总体任务保持或 HCSN 独有优势。八个开发失败、旧两次预算拒绝、b-alone 的 16 条失败均原样保留。
