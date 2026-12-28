# 同一有限动态模型的事件流 W 编辑接口

`dynamic_edit.edit` 将指定目标事件片段和旧片段转为 W 的线性约束，
求允许条目上的最小欧氏改动，并调用原始 `qvi_dynamic_v1` forward 接纳候选。
它不会写回调用者配置，也不会安装或发布候选。

## 输入与调用

```python
from dynamic_edit import edit, EditRejected

result = edit(
    original=config,
    keep=[old_segment_1, old_segment_2],
    targets=[target_segment],
    editable_mask=boolean_W_mask,
    row_l1_budget=per_row_budgets,
)
candidate = result["candidate_config"]
```

每个 segment 只含 `u,e,x0,b0`，可加一个 `label`。
`e` 是所有神经元、所有观测步骤的连续概率事件质量；不是单个粒子的 0/1 脉冲。
输入 u、完整初始分布 x0、初始消息 b0 已知；H、β、Z、局部通道系数、物理和网格全部固定。
允许最多 16 个神经元、16 个片段，总观测长度不超过 256 步。
事件恢复需要正首格质量、非零速度宽度和内部 sigmoid 速率；不合格输入明确拒绝。

调用 `reconstruct` 会先抹除 W，再由事件和初态恢复驱动、全部状态及 QVI 消息。
主编辑器随后逐行求解 `A w=r`，原有不可编辑条目按 binary64 位模式冻结。
H 和 Z 的本地 owner 约束、真实标量 QVI 求解和正概率更新都由冻结 forward 保持。
不同片段可以有不同的初态与输入，但所有片段必须同时满足一个候选 W。

L1 预算可大于 1；本显式有限动态模型不依赖代数平衡层的收缩条件。
有激活预算时，复用的 QP 内部留出 `1e-11` 的预算保护量；
最终仍对原始未缩放等式和声明预算做硬检查。这个保护量可能导致保守拒绝。
浮点对偶差提供数值诊断，不能替代全舍入最优性证明。

每个被接受候选片段只做一次原始 forward 重放。
保留片段另有一次旧模型基线重放，并直接检查新旧完整 x,b,e；不把这些成本藏进“零 BP”。
`EditRejected.diagnostics` 包含已完成的恢复、数值求解或重放记录和计数。
拒绝不表示已经严格排除全部可能编辑。

## 已证明与已验证的范围

[THEORY_ZH.md](THEORY_ZH.md) 给出事件递推恢复、线性约束及同初态有限轨迹逐步实现的证明，
并给出小占用/饱和条件下的噪声放大界、缺观测反例和满秩保留无编辑自由度的结论。
这些保证不扩展为未知初态、任意类别标签、未见输入泛化或大模型训练替代。

[RESULTS_ZH.md](RESULTS_ZH.md) 记录两轮开发：首轮 9 类，第二轮在原门槛不变的条件下增加实际变化发送边界案例，10 类全部通过。
完整原件、全部预期拒绝与执行源码收在 `evidence/`；没有生成新资格种子。

## 发布后的新资格

`QUALIFICATION_READY.json` 保存待发布源码的完整 SHA256 映射。
父任务发布后，应制作 receipt，包含完整 `published_commit`、匹配的 `source_sha256`，
以及 `authorization` 值 `root explicitly authorizes this fresh qualification`。
receipt 是父任务对出版状态的声明；runner 不独立查询远端。

```sh
python3 run_qualification.py --out NEW_OUTPUT_DIRECTORY --publication-receipt RECEIPT_PATH
```

通过 receipt 检查后才生成并归档 16 个新种子，按已冻结的同一门槛运行 160 个合成案例。
这是两个声明合成家族内的资格，不能称作全参数域、噪声数据或真实任务性能资格。
当前没有进行该步骤。
