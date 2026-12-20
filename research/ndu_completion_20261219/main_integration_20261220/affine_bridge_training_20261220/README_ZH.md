# 单次有限条件生成器 affine 训练：协议与实现

当前状态（2026-12-20）：**唯一一次 100 步 affine 训练及独立评分均已真实 exit 0**。完整结果、负向对照、四位测试参与者、全部 96 个 context 差异和实际计时见 [RESULTS_ZH.md](RESULTS_ZH.md)。预注册开发测试主收益差 affine−NLL 为 **+0.012193607661012684**；实际 bridge 抽样与 MAP 并未全面胜出，不能把主均值正差解读为所有输出指标改善。

源与协议先发布于 `777d02967052c0a0412c0bcafadac699d29312a8`，100 步日志、最终 checkpoint 和 384 条输出在评分前发布于 `fcbc41de516b51dbf8b252f54375fbcc36c3a235`。原始训练和评分证据位于 [execution_once](execution_once/)，执行源、PLAN、SOURCE_FREEZE 和 run 均保持原字节。

**以下保留先发布的协议文字与执行接口。** 下文“尚未执行”“待测”“后续”等表述描述源冻结时的历史状态，不是当前状态；唯一实际运行已经完成，不应再次执行。发布前已完成一次独立人工梯度资格及 root / hia 审阅，真实训练没有调参、重试或选择其他 checkpoint。

## 固定范围

- 一个新增 arm：affine_expected_return。
- 模型仍为二阶 ASCII 生成器，float64 [9025, 94]，848350 logits，无学习型 encoder，无新媒体模型。
- 从原 run/models/initial.npz 原字节初始化，不重训、筛选或修改 original initial / conditional_nll / ndu 三个对照。
- 固定 100 full-batch Adam steps，32 个原训练 context 等权；lr=0.03，beta1=0.9，beta2=0.999，epsilon=1e-8，无 warmup、early stopping、超参搜索或 checkpoint 选择。
- 固定 delta=0，不使用 h 或隐式 Euler 尺度缩放。终端外部质量是缺字正确率；费用为每个生成 ASCII 字符 1/256，总费用 len(mask)/256。固定长度使费用不依赖路径或参数，梯度为零。该实验不提供主动偏好形成、动态资源分配、停止优化、四模态大模型或完整最优策略训练的证据。
- q_theta(y|x)=P_theta(y)/H_theta(x) on the original fixed public mask；推理复用原 bridge.generate(mode=bridge)，不得使用参考标签倾斜生成分布。

## 必须实现的新梯度

对每个 context，a 为缺字正确率，N 为完整 trigram transition-count matrix，m=E_q[a]，C=E_q[N]，W=E_q[aN]。

收益对 logits 的梯度为 score_gradient(prob, W-m*C)。其中 -m*C 是合法事件配分 H 的导数；score_gradient 必须使用整个 94-token 基准 row，包括当前不合法的 outgoing tokens。对 32 context 等权平均。

Adam 原实现是梯度下降，因此 loss=-mean(m-cost)，必须返回负的收益梯度；不使用小 rho 近似 entropic 目标。W 用同一 forward scales 下的质量一阶矩，以及同一 suffix scales 下的后向质量加权奖励计算。零洞输入拒绝；现有 32 训练输入均有洞。

## 先审阅、冻结与发布

正式目录：

research/ndu_completion_20261219/main_integration_20261220/affine_bridge_training_20261220/

执行源：PLAN.json、affine_objective.py、run_affine.py、score_affine.py、test_affine_objective.py。SOURCE_FREEZE.json 固定这五件字节；PLAN 另绑定 qualification_v1/RESULT.json 的精确身份。run_affine 会逐件核对本地文件与调用者提供的完整 Git commit 中的字节；GitHub 实际发布证据由 root 另行保留，本地 Git 对照不冒称远端发布证明。

人工资格已经一次执行通过，不重复执行。源码、协议和资格交 root / hia 独立审阅并由 root 发布后，再由 root 安排唯一一次训练。训练失败或达到事前固定上限时保留失败，不换参数续跑。训练使用独立于 --out 的 workspace 持久独占 claim；失败、超时、中断或完成状态不明均不删除 claim、不改路径重试。这是本研究工作流约束，不是防篡改安全证明。

## 预定评价

- primary：原开发切分 sealed_test 上的完整条件分布 mean expected affine return，新 arm 减 conditional_nll。该切分早已被评分及其他实验复用，不是新 sealed / prospective test。
- secondary：initial / entropic 对照；期望缺字正确率、两种 rho=2 CE、整句条件概率、原始 sampled / MAP 输出的缺字正确率、byte edit quality、约束有效率、各 participant 差异；都分列，不靠次指标翻转主结论。
- conditional_quality_ce_rho2 对四个分支均使用 accuracy、fee=0；conditional_net_return_ce_rho2 对四个分支均使用 accuracy-len(mask)/256。全 cohort CE 先对各 context 的指数矩等权平均，再取 -log/rho；不得平均逐 context CE。净收益 log moment 等于质量 log moment 加 rho*fee，费用因 context 长度而不同，不能在 cohort CE 之后随意减平均费用。
- 所有 3×32 个原 context 均保留。新 arm 只生成 bridge 的 3 个既有 seeds 和每 context 一次 MAP，共 384 条新输出；旧对照使用其已固定输出，无重采样或重训。
- 三个原 seeds 是同一个 checkpoint 的输出抽样，不是三次独立训练。
- 先完成并冻结新最终 checkpoint、输出、训练 trace、源/数据身份，再由独立 scorer 打开 calibration / sealed_test targets。不得用任何评分选择步数或 checkpoint。
- followup48 本次不扩展执行；其 6 位 participant 的旧结果如今已知，未来复用也只能称 participant-disjoint 的回顾性比较。

## 运行与证据

只用本地 CPU、Python 3 + NumPy，BLAS/OMP/MKL 各 1 thread。历史100步训练 wall 为 conditional_nll 68.9879647509988s / ndu 61.584002316001715s；完整旧流水线136.5559501530006s。当前重连前版本与旧运行同为Python3.12.16/NumPy2.3.5。新 moment-gradient 的实际时间待测，不预言相同耗时，不人为填充。

保留 final float64 weights、初末 raw-array/file hash、changed_parameters、L2/max delta、probability change、全部100步 pre-update loss/gradient norm/update norm、最终 loss、实际 wall/CPU、原始384输出及独立评分。仅初末checkpoint是实际保存权重；逐步hash不能冒称保存全部中间checkpoint。

generation_call_wall_seconds_sum / generation_call_cpu_seconds_sum 仅统计生成调用；generation_stage_* 还包含 topology、journal、输出写入。pipeline 在源/数据 admission、训练标签和初始模型载入、claim 之后开始，在 EXECUTION 写入与最终 manifest 哈希之前结束；它包含训练与 generation stage，两者不得再与 pipeline 相加。它不是完整进程冷启动耗时，执行者可另保留外层命令的实际耗时。

模型或输出超 Git blob 上限时无损分块，每块不超过480000 bytes，另保留总长度/总hash/各块hash；不得降精度或删原输出来适配容量。

## 已执行的唯一人工资格

由独立审阅者写的 test_affine_objective.py 使用 alphabet="ab "、四个固定 mask、28 条完整字符串路径，枚举 oracle 不调用 partition / path_statistics / score_gradient。48 个 logit 坐标逐一中央差分，预定步长 1e-5、atol=2e-9、rtol=1e-6。

- m / C / W 最大绝对误差 2.220446049250313e-16。
- 完整 loss 梯度对独立枚举值的有限差分最大误差 3.576798579540963e-12。
- 常数 reward 梯度最大绝对值 5.212238049782532e-17；固定 fee 改值、gradient 逐位不变；两个 zero-hole 入口均拒绝。
- 负控省略 H 导数时误差 0.3813178090281854；省略完整 row normalizer 时误差 0.06474481401757162，表明该 fixture 实际覆盖两类遗漏。
- 实际 wall 0.22125128599873278s、CPU 0.22090739299999998s。真实数据读取、模型 checkpoint 读取、生成调用、训练 step、cloud call 均为 0。

资格只验证有限人工模型上的实现，不能代替真实训练结果或泛化评价。

## 后续单次运行入口

以下仅为已经预定的执行接口，尚未执行。必须从正式 repository 的本目录运行，通过完整 published source commit 的字节校验；workspace 备份不满足该入口。BLAS、OMP、MKL 各设为 1。

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 run_affine.py \
  --repo-root /tmp/hepta-ndu-42f4deba94c4 \
  --source-commit PUBLISHED_FULL_40_HEX_SOURCE_COMMIT \
  --qualification qualification_v1/RESULT.json \
  --out run_once
```

新 checkpoint、384 条输出及 FIXED_BEFORE_SCORING.json 完成后，独立评分入口是：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 score_affine.py \
  --repo-root /tmp/hepta-ndu-42f4deba94c4 --run run_once --out scores_once
```

scorer 使用自己的 admission，不改变原三分支 score_bridge.admit。它核对旧三 checkpoint / 1152 条既有输出和新 checkpoint / 384 条输出，核对100步 journal和源/资格/claim绑定，先写 ADMISSION_PASSED，再打开 calibration / sealed_test 标签。新旧四分支在全部96个context上复用原纯评分函数，并以独立 dense-state DP 对照，绝对误差门事前固定为5e-12。训练首末 loss 另与独立评分的期望仿射值比对；正收益或胜过对照不是 admission 条件。

训练上限600s、生成阶段上限180s、评分上限300s，均在 PLAN 中先固定。异常保留已落盘 trace 和失败信息，日志写入异常不替换原异常。不会创建调参、重训或选择最优 checkpoint 的后续任务。

## 已核对旧身份

| 原件 | SHA256 |
| --- | --- |
| bridge.py | 05bf07e34c63ddc4583f20bc0c2dee7f0b8b5ff4e7e5a5a0614cf325cd9b13cf |
| initial.npz | 1b6de295a7a82735fb728d80972b2671b2a6250e804107059eb38156d58477ec |
| conditional_nll.npz | d9425601e44dfed032d50fe8e86f253f2ca3ebaf2916dfa54fd598880f96dbc8 |
| ndu.npz | f012e7c9652771d6e5df01ef1e6b8f9e906278dafd253248d70a8fa9e61b2eee |
| TARGETS_train.json | 62e22283e57d30deadb896faefe2cfd47c086ddf36c9b08bacc941e38effea35 |
| 原 selection manifest | 0cbbb6d1f40975173b6f6e0c4ecfff1fd8f46df2075e33a483d1e9e710eaf549 |

原源码入口只支持 conditional_nll / ndu；score_bridge.expected_missing 只有第一矩值，没有该第一矩的训练梯度。check_affine_ndu.py 是人工状态/7参数梯度核验，不是这848350个 logits 的训练。本增量因而不是重跑一个已完成的同目标训练。
