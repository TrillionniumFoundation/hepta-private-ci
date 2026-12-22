# upper32 保存残差传播诊断 V1

一次已冻结、已实际执行的离线数值审计。原模型实验没有重跑。

- [完整中文结果](RESULTS_20261221_ZH.md)
- [计算前协议](PROTOCOL.md) · [冻结身份](FREEZE.json) · [实际 source 身份](SOURCE_IDENTITIES.json)
- [机器可读结果](execution-v1/REPORT.json) · [实际终态](EXECUTION_RECEIPT.json)
- [192 个候选](execution-v1/CANDIDATES.json) · [6144 对逐例记录](execution-v1/EXAMPLES.jsonl.gz)
- [768 个实际矩阵](execution-v1/MATRICES.json) · [常数](execution-v1/CONSTANTS.json)
- [完整残差/三组界轨迹](execution-v1/trajectories/) · [结果清单](execution-v1/OUTPUT_MANIFEST.json)
- [5662 项检查](execution-v1/CHECKS.jsonl.gz) · [错误记录](execution-v1/ERRORS.json)
- [固定输入读取清单](execution-v1/INPUT_USAGE.json)

唯一执行 exit 0，全部 24×8 个 Direct 候选完整处理。三组传播界的 CE 足够门均为 0/192；域截断的特征 L∞ 界全部为 2，真实保存误差中位数为 0.00742787。96 个实际候选 CE 改善、93 个过原完整门，不能由充分条件失败推成全部真实失败。

body forward、law replay、VJP/JVP、模型 FD、回归 solver、新训练、云科学请求均为 0。新增的 7,680 个固定 affine head/CE/softmax 行、1,966,080 个残差和 5,898,240 次误差递推不记作零成本。wall 16.4791 s、CPU 17.2218 s。binary64 诊断不是 interval 严格数值证明。

NPZ 的 bounds 轴为 [candidate,variant,example,time_including_zero,upper_cell,B_or_E]；variant 顺序 linear_sum / column_max / column_max_state_cap。residual 是带符号值，cap 标志单独保留。所有读取均可使用 allow_pickle=False。

