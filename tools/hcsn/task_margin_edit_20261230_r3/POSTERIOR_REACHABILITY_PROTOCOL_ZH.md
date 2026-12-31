# 完整 joint posterior：两个固定 48 维 TRAIN 可达性探针

## 事前冻结与范围

本协议与全部源码先发布，数学准入经独立审阅后才执行。只恢复一次旧 TRAIN 的 bank 状态，供 HCSN+q、EWMA+q 两个表示共享，然后按此顺序各解一次 HiGHS LP。总预算为 **2 LP、0 新种子、0 留出解码、0 HX 核心调用**。这不是零优化器：HiGHS 仍是凸优化求解器。

旧 24 列特征、24 个 RMS、实际 F32 prior、四对纠错、全部 354 条原约束及预算 4 不变。新 24 列权重初始为零；失败不改目标、保护、预算、公式、模型格点或种子，也不增加候选。旧测试已是设计背景，任何本轮训练结果都不称未见保持。

## 固定输入与观察时点

- R2 `TASK_EDIT_RESULTS.zip`：固定提交 `df3f58100c20be2fb38b35b4ebab4eda7898fa8b`；SHA256 `7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9`。
- 原 `REACHABILITY_V1.zip`：提交 `020b83f3208b06d1413e1da5642c6003ea6dd35f`；SHA256 `e7a002482412bcfe0174d25d32dae52f4523d4a99126ca61a990e9f13a1d8680`。
- 原约束 RESULTS.json SHA256 `9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4`；TRAIN gzip SHA256 `4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea`。
- TRAIN 实际 384 行，均为长度 64 的 +/- observations，192 个镜像对，共 24,576 个旧观测。没有保存完整 posterior，只有 unknown_bayes 标量。静态结构核验见 `results/POSTERIOR_BANK_INPUT_INSPECTION_V1.json`；此检查没有回放过滤器。
- 特征构造器只接受 observations 字符串，禁止使用 label、latent_evaluation_path、seed、row_id、family、mirror、真实参数或 distractor。元数据仅用于与原约束对齐，不进入特征。
- 新 q 在第 64 个观测之后提取，**不推进终端 query 的 hazard**。冻结 R2 的神经 cell/EWMA 在 query 有一步静默更新，bank 的 latent_score 则直接读取最后观测时点；本轮保留该时点约定。

## 完整状态与源码来源

使用 `31c70c29434b8b7a9a356b827a359b0cbcb4e429` 的 `clock_organ_20261230/model.py`，源 SHA256 `8b1412f6ad9de1c63eaf61ded07ab0e4e0d06fbb045865c326e036b47e9d49f6`。`UnknownBayesBank`、normalize、weights 原样摘取到独立模块，静态比较 AST 源片段完全相同，不实例化 ObservationBank 或任何神经 cell。摘取摘要见 POSTERIOR_SOURCE_BINDING.json。

12 个固定假设按 p 外层 (.6,.75,.9)、h 内层 (0,.02,.1,.3) 排序。模型先验均匀、每模型隐状态先验均匀。运行保留 F64 log_odds、log_weights；每个 q_j+、q_j- 通过稳定 exp/logaddexp 从同一状态提取，并保存 log 状态与诊断损失。不得用 1-sigmoid 的消减表达求小概率，也不把量化后的 q 反求 log 当成比特无损操作。

在声明的模型中，q[j,z]=P(j,z|旧观测) 满足：

    r[j,+]=(1-h[j])*q[j,+]+h[j]*q[j,-]
    r[j,-]=h[j]*q[j,+]+(1-h[j])*q[j,-]
    q_new[j,z]=emission(j,z,x)*r[j,z]/sum(emission*r)

其中 emission 在 z=x 时为 p_j，否则为 1-p_j。24 个质量归一化，预测状态有 23 个连续自由度；它对下一观测闭合。标量 b=sum(q_plus-q_minus) 不闭合：令每模型条件隐状态均值均为 1/2，模型权重均匀的状态与按 h=(0,.02,.1,.3) 配重 (.4,.3,.2,.1)、p 仍均匀的状态有相同 b=1/2，但下一隐状态先验均值分别为 .395 和 .444。这是整个 posterior 单纯形上的反例，不声称已在 384 个具体历史中找到精确 b 碰撞。

该闭合性只针对此 12 模型混合。原任务包含 off-grid 参数及强制切换，不能据此声称过滤器校准、真实过程 Bayes 最优、HCSN 独有或语义能力。

## 唯一坐标与优化

新特征固定为 `[H_old24, q_1+,q_1-,...,q_12+,q_12-]`，共 48 列。两个表示共享完全相同 q。旧 RMS 原样保留；新列尺度 `S_q=sqrt(max(mean_TRAIN(q^2),1e-12))`，只计算一次并固定。prior 为中心化 2×48 F32，前 24 列逐字节沿用旧字段，其余为零。

原始 q 含 sum q=1 的常数方向；没有额外截距列不等于不能表示常数。23 个状态自由度也不等于线性设计矩阵必定只有 23 秩。48 维只对旧 24 维保留相同预算，不是上一轮 `[H,b]` 25 维 L1 字典的等距扩展：a*b 拆成 q 原子的成本变为 abs(a)*sum S_q，通常不等于 abs(a)*S_b。不得用坐标改变宣称旧 24/25 维不可行证明被推翻。

固定四对 seeds 为 12010000、12010004、12010007、12010010。8 条纠错目标是真标签、边际 .0001；90 条其他原正确静态及 256 条动态行保护原符号，边际 max(.05*abs(old score),.0001)。沿用原包所列行、符号与边际，不重新选行。b-alone 的 16 条失败继续核验并保留。

令 X=H_new/S、beta=S*w、beta0=S*w0，每个 LP：

    min sum z_j
    subject to diag(s)*X*beta >= 1.1*mu
               z >= beta-beta0, z >= beta0-beta, z >= 0.

每个 96 变量、450 条不等式；内部不放范数上限，只把实际存储字段与同一预算 4 比较。method=highs-ds，presolve=True，maxiter=10000，time_limit=10 秒，primal/dual feasibility tolerance=1e-9，steepest-devex。固定 HCSN、EWMA 顺序，调用前计数，不重试。

## 存储准入与理想 posterior 分开报告

先实际保存中心化 2×48 F32 字段，再以 Fraction 按两行之差计算完整 48 维 RMS 加权 L1 成本。实际 F64 行的两次点积/相减误差界为：

    gamma_99 * sum_{j,k} abs(H_new[i,j]*W[k,j]) + 196*2^(-1074),
    gamma_99=99u/(1-99u), u=2^(-53).

条件为有限存储 F64 特征、提升至 F64 的 F32 权重、round-to-nearest、无溢出、渐进下溢。原弱边际均须通过，成本须≤4。无论是否超预算，都保留实际字段、所有预测和失败。 每个 probe 开始即将阶段与 info 挂到共享结果；LP 尝试前、返回状态/耗时后、提出完整 beta 及原始 450 项 inequality marginals 后分别落盘。candidate 一经生成就立即进入共享 fields 并保存 NPZ，之后再检查；后续对偶或非 ValueError 异常也保留已返回的求解状态和已生成字段。RESULTS 与 FIELDS 各自采用临时文件替换，最终失败处理写回完整已知状态；不宣称两文件之间是跨文件原子事务。

同一次 LP 提出非负对偶乘子，以精确 Fraction 共同缩放使 abs(A.T*lambda)<=S，计算 L=lambda.T*(mu-A*w0)。只有精确 L>4 才能否定这些存储行与指定度量的预算可达性；HiGHS 状态或 L<=4 不能替代实际可行字段。浮点目标对应 1.1*mu，对偶下界对应原 mu，不能把它们混成同一精确最优间隙。

独立 checker 不导入主求解器、bank 或 guard，不调用 LP。它从两原始包和实际 POSTERIOR.npz/FIELDS.npz 重建命名行、尺度、prior、预测、预算与对偶；另核 q 与保存的 log 状态一致。实际 latent_score 与已存 b 最大差必须≤1e-12；超限记录失败且主程序不开始 LP。

独立理想概率参考使用 Python 冻结 F64 p/h 的 Fraction.from_float 值及其精确补数，**不换成十进分数**。以均匀联合先验开始，用整数未归一化质量递推：共同 p 分母 2^53，h 分母 2^58，每步分母相同可消去，终端再除以所有质量之和。首步均匀条件下加转移不改变比例；无额外终端转移。64 步质量位长有确定上界，代码保守限制总和≤7115 bits。

这给出声明概率模型 q_star，不等同于原浮点 log 运算逐位重放；两者的差被显式量化。保存 q_hat 与 q_star 的最大绝对差须≤1e-12，否则独立资格拒绝。对每个实际字段，精确计算 E_q=sum_new abs(w_j)*abs(q_hat_j-q_star_j)，再从存储边际下界中减去 E_q，单独报告 ideal_posterior_model_margin_pass 与其预算准入。此加强结论仍把旧 H 当成固定存储行，不包围旧神经状态生成误差，不是整链或未见轨迹证明。

## 成本、资源和失败

共享一次浮点恢复为 384×64=24,576 bank 更新、294,912 假设分量更新。独立整数概率参考另消费同样 24,576 观测，单独计数与计时，不能免费省略。0 HX 不意味着这些过滤运算免费。

新增 joint 矩阵 384×24 F64 为 73,728 原始字节；另保存两组 log 状态、诊断损失与 legacy scores，记录实际 npz 字节。每表示字段 2×48 F32=384 字节。推断预测状态最低为 24 F64 log 浮点=192 字节加计数；原完整 bank 另有 p/h 常量 192 字节、诊断损失 104 字节及数组对象/forecast 临时开销。相比 25 维方案并没有增加第二套 bank；相比旧裸 24 维表示必须计入整套过滤器及每次新观测的 12 模型计算。

科学主程序和独立 checker 合计限时 180 秒，监督限时 240 秒，1 CPU、1 GiB。独立精确参考自身限时 120 秒，不中途增配、改精度或增大预算；超时/内存/输入/数值拒绝全部保留，缺资格就不宣称通过。Colab 优先先做无分配 plan；若明确 owner/ready 拒绝，按相同冻结科学源唯一走小 ROG 回退。记录实际 provider，不能把 ROG 叫成 Colab。

## 冻结后的入口

    python -B -m tools.hcsn.task_margin_edit_20261230_r3.posterior_reachability \
      --training-archive INPUT_TASK_EDIT.zip --old-reachability-archive INPUT_REACHABILITY.zip \
      --output-directory /new/science --source-commit FINAL_FROZEN_COMMIT

    python -B tools/hcsn/task_margin_edit_20261230_r3/verify_posterior_reachability.py \
      --training-archive INPUT_TASK_EDIT.zip --old-reachability-archive INPUT_REACHABILITY.zip \
      --result /new/science/RESULTS.json --fields /new/science/FIELDS.npz \
      --posterior /new/science/POSTERIOR.npz --output-file /new/INDEPENDENT_CHECK.json

只在源/协议冻结且数学准入审阅完成后运行。成功最多称“完整 posterior 状态扩展下，固定 TRAIN 的这些约束在预算内可达”；失败全部保留，不据训练结果承诺泛化或对传统 SNN/Transformer 的全面优势。
