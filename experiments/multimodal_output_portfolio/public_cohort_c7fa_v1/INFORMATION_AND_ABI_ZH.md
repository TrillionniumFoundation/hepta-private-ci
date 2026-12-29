# 信息、ABI 与失败合同

## 公开接口

`binding.public_inputs(budget)` 无 bank、world、split、context、target 或 RNG 参数。它只从固定 binary64 hex 构造长度 768 的交错符号模板，并验证 6144 B 的 SHA256。输入为 f64 [4,4,768]，第 o 行仅第 o 个模态槽非零；observed 为 int64 [0,1,2,3]。四个 public root key 只含 mode-only-v1、模态名与模板原字。

原 `InitialStatePortfolio.enumerate(features,observed)` 一次输出 f64 [4,21,4,768] 和 [4,21] path logs。actor hook 只捕获本次同一模型的五个实际 [4,5] logits。没有调用旧 `costs`，因此旧函数的 paired feature target 语义不会混入新任务。

`CohortAttempt` 构造函数不接受 bank。capture 完成并移除 hook、绑定模型与公共 tape 后，`value(bank,splits)` 才取得 assessor targets。八 world 的 [8,4,768] 目标参与损失和梯度计算，但不产生八张 encoder/actor 图，不作为未来公开反馈。eval 也使用同一 public output 和 logits，按其自己的固定八 world law 评分。

## 原 body ABI

3 个依赖原字继承 ref 6bb85878eed3cacb0e1f11a18efcae0d610e734e：

| 依赖 | 字节 | SHA256 |
|---|---:|---|
| InitialState model.py | 7481 | 524ca1199a8e190e3b02030d2f411d7ac315d85baa948c441400adb0de0a32fb |
| 上游 model.py | 12653 | ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26 |
| 上游 config.py | 4854 | 82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e |

原状态 feature 维为 109；initializer 输入 12、输出 96；rates 为 109→24；readouts 为 24→768；actor 为 109→5。模型绑定检查 exact class/method、module topology、29 个 parameter、126118 个 words、无 buffer、无外来 hook、CPU f64、eval mode、requires_grad 和 finite/abs≤8。每次 capture 与评分/反向前后复核同对象及 version/pin。它是当前 Python 原对象绑定，不构成独立 all-coordinate gradient certificate。

B4 的四个 encoders 各调用一次，initializer 一次，actor 五次，四个 rates 各五次，四个 readouts 各二十一次；总 114 Linear calls。路径顺序为 STOP、四个一步 STOP、十六个两步路径，与原 PATHS 完全一致。未修改 decoder 图或折叠被支配动作。

## 目标构造顺序

1. 同一 prediction 对八个 worlds 广播。实际先计算四模态 MSE，再 mask 提示模态，得到隐藏三模态均值。
2. s=768×hidden mean MSE，即隐藏三模态 SSE 的平均。每 world 独立形成 L=s/(1+s)，再计一次累计终端 fee：G=−L−depth/64。
3. 正确 cohort 先 `terminal.mean(1)`，然后递归。row-first 在 [4,8,21] 上递归；同一个 [4,5] public π 广播到八 world。
4. 每个节点先有立即 STOP 的 G，再对四个 child 值施加 Φκ，最后乘同一 public π 求和。κ=0 的 cohort 与 row RN 应相等，也应等于 path law 对 cohort terminal 的加权和。
5. 四次递归同时保留节点值：cohort_ndu、row_ndu、cohort_rn、row_rn。三个优化根分别为 cohort_ndu、cohort_risk_neutral、row_first_ndu，根 cue 权重均为 1/4。

Jensen diagnostics 使用 row continuation 的八 world population variance。叶 L/U=0，前层按证明递归传播；实际 gap、L/U、variance 均保存，容差固定 2e−12。这是浮点一致性诊断；失败保留，不调整容差。

## 梯度和更新

每个 arm、每步只有一个 selected scalar 的 backward。RN 选择 κ=0 根；row-first 选择逐 world 递归平均；正确 cohort 选择均值先行根。三个 root 都保持 autograd 连接，actor Dπ 不被 detach。评分函数不对 world law 求导，因为当前权重固定；不宣称覆盖非零 Db/DP/Dκ。

每步在同一个模型上 capture→value(train)→backward→transfer gradients，检查全部 29 个梯度张量 presence 与 finite。梯度克隆和 pins 保留；全部 proposal 在复制前已挂到 state，统一 norm cap=1、学习率1/64，全部 proposal finite/abs≤8 才按 named parameter 顺序应用，保留 commit prefix。每个 scalar 目标的反向图可能不同，不能把相同 F/B 次数解释为所有算子工作精确相等。

每 seed 的三个 arm 使用原 constructor 相同 seed，输出层只除以 sqrt(768) 一次，初始内容 digest 必须完全相等。无早停、超参数/seed/checkpoint 选择、自动重试。32 次更新完后完整保留最终权重。

## 训练均值 STOP

用八个 train worlds 逐坐标拟合固定四模态均值，不把 current world 或 split 作为预测输入；策略恒 STOP。16 个 worlds 的四模态误差先各算一次，再为四个 cue 复用。每 cue 先对每 world 的 bounded utility 求均值，根再均值。该均值是平方误差的熟悉基线，但不能据此称它是 bounded-loss 全局最优。

基线在训练前计算一次、模型入口为零，完整均值 f64le 私有保存。它在原 natural 开发结果已被 Root 报告后按明确指示加入，历史 eval 也不称独立确认。

## 结果与失败

成功必须恰有 config.LIMITS 中全部 exact counters；四个 quota-only 字段（input/normal output/failure output/model hash bytes）只验不超帽。源/数据最后重新核字节身份。正常结果不要求正 gain。记录 actual actor、path law、逐 world path MSE/L/G、cohort terminal、node values、Jensen variance/gap/L/U 和完整初末权重。

状态机拒绝重复 capture、重复 backward、评分后参数改变、目标 tape 改变、RNG 改变、hook 未移除和 eval law 的 backward。整个任务首错吸收；后续只做保留/清理。失败保存当前参数、partial grad、已克隆梯度、proposal 与 applied prefix，以及已存公共 tape 和 assessor tape，不调用 forward/backward 重建。最多 8 MiB tensor snapshot、1 MiB state JSON、512000 B 数据前缀与 2 MiB final result，独立计入16 MiB保留区。

文件为 create-only，输出目录 mode0700、文件0600，禁止已有输出覆盖；输入读取核常规文件、单硬链接、长度、SHA、前后 metadata 与 O_NOFOLLOW。外层 owner/环境/资源准入仍由 Root 新冻合同，不能由这些内部检查替代。
