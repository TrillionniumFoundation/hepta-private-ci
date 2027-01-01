# 可学习 hazard 先验：真实 HIA 状态与解析学习信号

本片完成新研究 prior profile 的一次原生资格。原 HIA 图、已发出的机器码、原调用 child、基准节点及数值容差固定。生产 allowlist 和业务 owner 的采用资格不由本片扩展。全部 390 条 scalar 记录、三份模型字节及 rule 完整保留。

## 数学对象与接口

p 仍均匀分布于 [1/2,1]；h 相对 U(0,1/2) 的密度为 gλ(h)=2(1−λ)(1−2h)+4λh。λ 取 1/4、1/2、3/4，密度全域在 [1/2,3/2] 内，E[h]=(1+λ)/6。p 轴不变，h 权重采用一次 RNE：原 binary64 权重乘以在原 binary64 节点处精确计算的 gλ；打包器不再归一化。

λ=1/2 时每个数值输入字节等于原均匀模型，但新研究 profile 具有不同 rule/model 身份。另两份模型修改 h 权重；新模型不能静默复用旧 prior 的状态。每帧保留 2,178 个 joint 质量，component posterior 不代替完整联合状态。

在理想 Gaussian 求积规则下，T64 的本片统计量最高 p/h 次数不超过 65，33×33 是充分规则；这个次数论证不单独证明 binary64 或任意新统计量精度。本次用独立整数计数积分与实际原生状态比对所列量，没有测试 E[p²] 等额外二阶量。

## 实际结果

两条事前固定 64 步历史为全负与负号起始交替，各用三个 λ，形成六条轨迹。这不是六个独立抽样任务。

| 项目 | 实际数量 |
| --- | ---: |
| 原生调用 | 402 |
| 完整成功帧 | 390 |
| 全量状态槽位比较 | 849,420 |
| 连续精确标量比较 | 4,290 |
| 上一实际输出进入下一请求 | 384 |
| component responsibility / prior score | 390 / 384 |
| Q24 误差检查 | 384 |
| T64 耗尽 / 换模型拒绝 | 6 / 6 |

原 provider、执行封套、科学子进程及控制器均实际 exit 0，原进程组已停止。原完整 ZIP 为 15,008,955 B，小于冻结 32 MiB artifact 上限，共 2,436 成员 / 2,435 payload。根审另核每个成员长度、SHA、CRC、10 项冻结输入、402 份原请求/输出/回执、全部状态、384 条原前帧关系、条件因子、累计证据和学习信号，共 5,454 项保存件数值核对；没有重新调用 native 或重演精确 oracle 的状态递推。

最大误差：完整质量绝对值 5.5511e−17、质量 L1 5.2371e−16、连续矩 3.3307e−16、累计 evidence 相对值 1.5739e−15、单观察因子相对值 4.5052e−16、component 2.3583e−16、score 2.4231e−16。Q24 最大误差 2.9594e−8，在原半 LSB 加明确浮点误差界内。逐值见 [完整 scalar ZIP](HAZARD_NATIVE_SCIENTIFIC_RESULT_R1.zip)；[摘要](RESULT_SUMMARY_R1.json)不替代原记录。

## 学习信号和原 R0 失败

高 hazard component 的 responsibility 为完整 joint 下 E[λ·4h/gλ(h)]。prior-logit 的下一观察 NLL score 是反馈前 responsibility 减去反馈后 responsibility。读取与 Q24 编码当前仍在 host，未新增 HIA score 指令，也未执行参数采用。

原 R0 在第七次正常原生返回后失败：观察器把 frame offset128 的最近条件因子当成累计证据。t=2 时实际 43/72，整段证据为 43/144，前一步因子为 1/2。R1 分开累计各 λ、各 family 的实际因子，同时与独立浮点前向和精确 Z_t 比较，并逐帧检查条件因子等于 Z_t/Z_(t−1)，seed 哨兵为 1。内核、容差及八项其他输入不变。

原 R0 的 7 次正常 native、outer 1、成本、原静审及勘误保留；R1 的 402 次调用单独计数。[原审阅](r0_review/INDEPENDENT_STATIC_REVIEW_ZH.md)、[勘误](r0_review/INDEPENDENT_STATIC_REVIEW_ERRATUM_R0_ZH.md)、[R1 审阅](INDEPENDENT_FACTOR_FIX_REVIEW_FINAL_ZH.md)和[完整差异](R0_TO_R1_OBSERVER_DIFF.patch)可逐项对照。

## 成本及下一接口

R1 原 native 函数计时合计 2.402917323 秒，disposable controller 墙钟合计 23.635019436 秒；native child 用户/系统 CPU 为 19.612224/3.376243 秒，参考与主控制器 CPU 为 29.029139431 秒。封套约 54.341 秒，provider 约 54.675 秒。这些截点存在包含关系，不可直接相加为总费用；R0 失败成本另行保留。

本片关闭有限 prior profile、真实状态链及解析信号的一致性缺口。[完整 episode 拟合](../hazard_prior_exact_fit_r0/RESULT_ZH.md)属于后续候选选择；真实候选模型、同历史 joint 迁移、原 owner 采用、撤回和冷使用仍需组合资格。本片训练更新、随机观察及 owner adoption 均为 0。完整原始请求与状态归档保存在私密证据库；公开包包含全部科学 scalar 和模型字节，不包含 host、账户或原操作标识。
