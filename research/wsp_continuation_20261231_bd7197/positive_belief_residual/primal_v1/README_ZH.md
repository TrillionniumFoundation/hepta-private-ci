# 固定旧 24 权重、12 维非负 posterior residual：两次冻结 LP

## 本单元结论

HCSN 与 EWMA 各执行一次预先冻结的 12 变量 HiGHS LP，均返回 status 2 / success false。没有产生候选权重；实际 F32 margin、舍入和预算准入因此不适用。两份原始 OptimizeResult 的 x、fun、inequality marginals 均为空，没有可直接认证的对偶或分离射线。

这只是 **1.1μ 缓冲浮点 LP 的求解状态**。本单元不声称原 μ 合同数学上不可行，不声称 posterior 扩展或权重编辑一般无效。另行授权的原 μ Farkas 单元具有自己的协议、源码、输入、owner 与计数，不能回写本单元的原始结论。

## 固定合同

沿用 384 条旧 TRAIN 行、每表示 354 条约束、原 F32 prior、原 F64 μ 与 q RMS。旧 24 列权重逐字节冻结，仅允许 12 个 a_j≥0。q-plus 和 q-minus 的有效读出差分别为 a_j 和 -a_j；如有解，输出行实际存储为 ±F32(a_j/2)，再按实际字节验证。

全部 354 行保留，包括保护错误父符号的 row_id 24220104、24220105。8 条既定纠错目标、90 条其他正确静态保护、256 条动态旧符号保护均未重选。优化使用原 1.1 缓冲；真正的存储准入仍使用原 μ、gamma_99 数值误差界及预算 4。延续原方法：LP 内部没有额外范数上限，以 q RMS 加权成本为目标，候选写回后再严格要求实际成本≤4。

M_ij=s_i[Fraction(q_i,j,+)−Fraction(q_i,j,−)]。固定父分数由原 F32 两行之差与原 24 个 F64 特征逐项精确内积构造。c_j=Fraction(S_j,+)+Fraction(S_j,−)，没有错误的 1/2。LP 数值数组由这些精确量转换为 F64；认证针对原存储字值，不以浮点合并后的 q 差或成本冒充原合同。

## 实际执行

| 表示 | 变量/约束 | LP 次数 | HiGHS 状态 | simplex 迭代 | solver 秒 | 新候选 |
|---|---:|---:|---|---:|---:|---:|
| HCSN | 12 / 354 | 1 | status 2，infeasible | 3 | 0.04673065597307868 | 0 |
| EWMA | 12 / 354 | 1 | status 2，infeasible | 3 | 0.0021085120097268373 | 0 |

科学 execution_id 为 f6ca3201-a774-45f3-be88-ed1fe1272cd7。实际 provider 为受限 ROG CPU，1 CPU，进程地址空间上限 1 GiB，外部科学限时 180 秒。科学主程序 0.22975871502421796 秒，包含 Python 启动/导入的子进程 0.7192539020034019 秒，峰值 RSS 89,628,672 bytes。环境为 Python 3.14.4、NumPy 2.3.5、SciPy 1.16.3。实际 2 LP、0 重试、0 BP、0 新状态恢复、0 新种子、0 核心 forward、0 R4 新面板解码、0 生产采用。

云端优先并非只引用历史可用性。新的 Colab 计划在 fresh evaluation 下提交，但原自含 payload 2,141,988 bytes 被 INVALID_SOURCE_SIZE 拒绝。对同一 request_id 的 inspect 明确返回 REQUEST_NOT_FOUND，确认没有保留的云任务后，才执行冻结的 ROG 回退。没有更改云门、替换执行身份或复制未知事务。云计划与 owner 原始回执只保留在私有证据中，公开导出为白名单字段。

## 冻结、独立核验与证据

源码/协议在 2026-12-31 10:43:18.956898 UTC 冻结，科学子进程于 10:47:25.030355 UTC 启动。此前已曝光 TRAIN 与 R4 分析均属于设计背景，本轮没有独立泛化评价。

- RESULT.json SHA256：882251b6d2c76bfc2b9736a7618a50a93a26d72c9b769257eba822e11f91febe。
- SOURCE_FREEZE.json SHA256：83fa642fc3b33f3952e68fee66ae06fb47d2633d67c0660fd14ff15f239c6e3f。
- SCIENCE_SEAL.json SHA256：7936be05e906716a5df3e57cbc44565486bc86e11a5c473eb17a40df0855bf1b。
- INDEPENDENT_ORIGINAL_LP_REVIEW.json SHA256：268ef7336cdbc755f72533f9e63df0df738d7f32a73891222d5bd6fab6826fcb。

独立审阅从三个旧归档重建两组 354 行 M、原 μ、parent、c，核对实际 LP_ARRAYS 每项二进位及 FIELDS 的原父字节，结果一致。独立单行 Fraction 检查在原 μ 与更强 guard 线性化下均未发现 witness；“没有单行 witness”不等于存在可行字段。本单元没有追加 LP 以寻找新的射线。

science/ 保存实际求解结果、逐项精确输入、实际数值数组、仅含 prior 的 FIELDS 及环境。INPUT_INDEX.json 给出上游输入 URL、固定 commit、Git blob 和 SHA256。科学原件在 seal 后保持不变；EXPORT_MANIFEST.json 明确区分原字节复制件、生成的公开说明/投影与未公开的运行时私有原件。原始 h_process_status、launch_nonce、云账号或凭据不进入发布包。
