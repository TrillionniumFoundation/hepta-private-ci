# 当前数据资格与下一轮独立评价接口

## 当前结论

`profiled_critic.py` 已提供可重复拟合的 moment 头；
`continuation_20261220/theory/calibrated_selection.py` 可接受有严格数值范围的
逐独立单位 failure/moment 观测。两者可以通过下面的数据接口连接。
**目前这 12 名参与者的数据均只能用于开发诊断，没有可重新用于新方法独立
calibration 的数据。** 训练平均 moment 匹配不构成统计 calibration。

| 原角色 | 参与者 | 原用途 | 当前资格 |
|---|---|---|---|
| train，32 captions | P10、P18、P23、P25 | 拟合原 critic 和本轮两个参考头 | 开发/训练 |
| calibration，32 captions | P05、P20、P35、P37 | 选择原 ridge，参与后续方法开发 | 开发/调参 |
| 原 sealed_test，32 captions | P17、P21、P24、P29 | 评价原冻结 policy；之后已揭盲 | 开发诊断 |

原实验的 train/calibration/test 按参与者分离，这一历史事实仍成立。本轮
profiled estimator 是在知道旧评分和偏移后提出的；即使固定原 λ=1、只用
32 个 train labels 重新拟合，也不能使旧 test 对新方法重新独立。重新随机
拆分这 96 例不能消除这种选择历史。其他已经用于仓库开发或 prospective
follow-up 的旧参与者也须加入下一轮排除清单，不能只排除表中 12 人。

## 统计单位与准确的聚合顺序

下一轮目标总体预先规定为“抽取一个独立参与者，再按固定规则抽取其任务”。
同一参与者的 captions、生成 seeds、重试和多个模态都在同一 cluster 内。
每个 policy 对同一组参与者执行；跨 policy 使用配对输入/随机数是允许的，
不能把同一参与者的八个任务当成八个独立统计单位。

对参与者 u 的固定八个任务，接口应导出

\[
F_u=\frac18\sum_j 1\{\text{任务失败}_{uj}\},\qquad
M_u=\frac18\sum_j \exp(-\rho R_{uj}).
\]

先对每条完整 trajectory 计算指数矩，再在参与者内平均。不能把第二式替换
成 `exp(-rho * mean(R))`。`calibrate` 对参与者行做等权平均；如果部署目标
采用不同人口/任务权重，需要事先改变抽样方案或建立相应加权统计界。

本接口评价有限个完整 policy 的任务风险与终端 entropic utility；它本身
不验证任意 BSDE driver 的递归 NDU，也不证明 critic 的逐状态条件校准。
profiled critic 只能用于冻结 policy 的动作选择；传入统计入口的 moment 必须
来自该 policy 实际输出的独立任务评价与完整费用，不能用 critic 自己的预测
值代替观测值。当前导出的旧路径重放也不能冒称新的在线 policy 执行。

## 下一次独立验证的四个阶段

1. **训练。** 用开发训练参与者拟合 encoder/decoder、参考 moment 头和策略。
2. **开发验证。** 选择超参数、基线、效用与资源折中；然后冻结全部 K 个完整
   policy。输入条件、状态更新、提前停止、reset、失败处理都属于 policy。
3. **独立 policy calibration。** 新参与者与所有已知开发参与者分离；固定
   policies 执行后才读取评分标签。对全部 K 个 policy 同时建立 risk/moment
   界，允许在该预定集合内选择或混合。不能在看到这些结果后训练新 policy、
   修改 loss 或增加候选，再把同一界用于新的集合。
4. **前瞻最终评价。** 固定被选 policy/混合权重及其执行成本协议，再对另一批
   未用参与者执行。所有参与者、失败、超时和中断按原协议报告，不挑 checkpoint
   或补跑到结果满意。当前导出数据不能承担第 3 或第 4 阶段。

原有 selector 的混合是在观察未来输入之前掷一次独立硬币，选择一个完整
policy 并贯穿该 trajectory。逐状态按不同权重切换是另一个完整 policy，
需要事前冻结并单列评价。K、alpha、risk limit、semantic miss bound 和样本量
应在新 cohort 标签暴露前固定。样本量从采用的界倒推；不能用 caption 数
替代参与者数。当前四名参与者不提供新的总体风险保证。

## 必须冻结的对象

固定数据源/许可证、参与者排除名单、招募或抽样种子、每人任务数与缺失输入
规则；固定所有 checkpoint、tokenizer、合法输出约束、采样配置、policy 代码、
critic 权重、预算、动作支持、stop/refine/reset 及不可见信息边界；固定评分器、
质量/失败定义、费用单位、rho、moment 范围、K 和统计规则。用不可变提交与
逐文件 bytes/SHA 绑定上述对象，再取得新评价标签。只有声明性的 JSON 字段
不能证明这些时间顺序或独立性，执行入口仍须核对对应证据。

## 效用、任务风险与基线

当前导出只使用已定义的缺字任务：`q=missing_character_accuracy`，失败定义
为整句不等于原参考，`R=q-output_tokens/256`，rho=1，完整前缀最多128个
output tokens。因此 R 属于 [-1/2,1]，可用严格有理外包范围 `[1/4,2]`
容纳 `exp(-R)`。exact-reference 的机械判等没有该定义下的漏判；这不支持
把自然语义评分器的 semantic miss bound 设为零。

下一轮媒体任务应另外固定 task-quality、跨模态一致性与同步失败条件，并把
独立语义判定误差纳入风险界。已知字符一致性单列，不能让它主导内容恢复分数。
如果无法给出真实语义漏判的统一上界，只能报告被实际测量的任务指标风险。

全部候选共用相同生成器 checkpoint、输入、预算和调参资源。至少保留 input
copy/零计算回退、always initial、预算允许时的 always refine、开发集选定的
最佳固定资源分配、同特征的 expected-value controller，以及 profiled NDU。
新增动态策略和生成器版本需要新评价，不能在旧统计表中直接替换一列。

## 实际费用与未完成执行

下一轮逐调用记录 input/output tokens、开始/结束 monotonic 时间、生成和
critic/验证调用耗时、设备与软件版本、失败/重试意图及实际终态。按固定区组
轮换策略顺序、保留热身和冷启动；模型下载/加载等共享成本单列，只有预先声明
摊销规则时才能纳入每任务费用。controller 时间若已包含在完整 wall 内，不
再次加总。GPU event span 不当作 GPU 活跃时间、电量或账单；金额需 provider
实际计费记录。

如果效用包含费用，必须在任务前固定其单位、系数和路径上界，从而得到合法
moment 范围。token proxy 与实际时延/金额分别报告。未知效果或未知费用不
填零、不删除；按事前协议计失败并使用有效区间。若连成本上界也无法确认，
该批次不能形成这里要求的有界统计输入，须保留未完成状态。

## 本轮已导出的 reference 输入

运行 `export_participants.py --out <新目录>`，可离线导出原23个冻结 policy
与一个 profiled 参考头的 **24×4 条参与者行**。每行聚合八个原测试 caption。
96 条参与者行不是96个独立参与者。导出使用精确 Fraction 字符串，指数区间
由正 Taylor 级数和几何尾界构造；负指数用正区间取倒数。768 个逐caption
区间通过独立80位 Decimal数值核对，界的方向来自解析余项界。

`observation_rows` 默认要求 independent calibration，**主动拒绝这份
development 输入**。只有显式开发算术路径可把它转为 Observation，再调用
selector 检查数值接口。输出 `statistical_guarantee_applicable=false`。

实际算术示例使用 alpha=1/20、risk limit=1/20、K=24，四个参与者得到保守
半径 `1229565/1048576`（约1.17260）；全部观测任务失败均值为1，全部 risk
upper为1，选择结果为空。该结果不是新的独立 calibration，不能用于发布一个
被统计准入的策略。当前应推进新的有效生成动作及新数据，而不是把旧四人
重新标记为新的验证集。
