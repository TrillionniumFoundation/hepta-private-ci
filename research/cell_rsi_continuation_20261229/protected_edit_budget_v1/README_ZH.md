# 保护约束下的有界精确 head 编辑参考

本包把已审阅的最小编辑预算推导变为 Python 标准库 Fraction 参考。它从实际 F、X、Y、旧 head 和参数预算重算合法空间，报告目标是否相容、唯一最小 Frobenius 增量，以及精确预算接受或拒绝。整个 head（包括使用时的 bias 坐标）均须可编辑。

唯一公开求解入口是 `reference.edit_head(F=..., X=..., Y=..., old_head=..., budget=...)`。Y 是输出**变化**，不是目标绝对输出。矩阵方向、固定维度与位数上限见 `PROTOCOL.json`，逐条证明到代码映射见 `PROOF_TO_IMPLEMENTATION_ZH.md`。

```python
from fractions import Fraction as Q
from reference import edit_head

result = edit_head(
    F=[[1], [0]], X=[[1], [Q(1, 1024)]], Y=[[Q(1, 32)]],
    old_head=[[0, 0]], budget=Q(1, 2),
)
# 精确最小增量是 (0,32)，平方范数 1024，故预算拒绝。
# proposed_head 为 None；诊断不是被授权的权重安装动作。
```

所有输入数必须是原生 int（排除 bool）或精确 Fraction；有限 float 也拒绝，以免静默引入存储舍入语义。调用方不能传入 projector、rank、cached witness 或布尔许可来代替实际数据。输入不会被修改，结果矩阵不可变；再次求解会重新认证实际输入。

## 冻结与唯一执行

源、协议、说明及 runner 在 `SOURCE_FREEZE_V1.json` 中冻结。计划命令如下；正式原始结果位于 `local_v1/`，是否通过只由其 `result.json`、`tests.json` 与完整日志决定，不能从本说明的存在推断。

```text
python3 -I -B run_once.py --output local_v1
```

supervisor 只启动一个受限 worker，地址空间≤512 MiB、CPU soft/hard 20/25 秒、worker 墙钟≤25 秒，整个微型测试预期在30秒内结束。输出目录独占创建；已有目录会拒绝，不会覆盖或自动重试。保存实际命令、21 项方法的真实计数、失败/错误/skip、stdout/stderr、源前后 SHA、CPU/墙钟/峰值 RSS。预期 skip=0。没有 Torch、NumPy、训练、模型推理、GPU、云请求或 native mutation。

## 使用边界

预算 B 是 Frobenius 参数幅度上限，不是 MAC、时间或能源预算。保护空间完整性、任务质量和评价权限都不是输入矩阵本身能证明的。现实中有冻结坐标、mask 或低秩因子约束时必须另建合法空间；F32 后继还必须按最终存储值重验。这个研究参考没有接入 production adoption，也不构成 RSI 闭环。
