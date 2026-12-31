# T7 保存结果的独立只读核验工具

`hepta-cell-222d-t7-saved-results-check.py` 读取唯一一次 T7 实验的原始 `hepta_t7_artifacts.tar.gz`。它不导入实验中的 fit、world generator、evaluator 或 native 模块，不执行归档内的程序，也不抽取新随机样本。输出写入指定的新 JSON 文件；已有输出会被拒绝，源码目录内也不会写入结果。

## 使用

```bash
python -B hepta-cell-222d-t7-saved-results-check.py \
  --repo /absolute/path/to/hepta-private-ci \
  --artifact /absolute/path/to/hepta_t7_artifacts.tar.gz \
  --cloud-receipt /absolute/path/to/OWNED_COLAB_RECEIPT.json \
  --plan /absolute/path/to/hepta-cell-222d-t7-saved-results-verifier-plan.json \
  --output /absolute/path/outside/repo/t7-independent-review.json
```

`--cloud-receipt` 可省略。省略时，科学数据检查可以通过，但输出明确标记物理 provider 和释放生命周期未独立核验。完整的 provider 核验使用保存的公开 router 投影，检查新 owned Colab CPU request、一次分配／绑定／执行／释放、代码身份和收回 artifact 的字节身份；不会发起新的云端请求。

复核绑定远端冻结提交 `d03960646fbb1b00f2a7a54b13c453dc74e1c603`、35 源锁 `ea21c37960d4b595e0fd6a12d4932763a63b022d72e11fe86e669d6019b38a86`，以及云入口 `00f48921842e6c535997f6786d850ddf4c2ac53b8e3da7dc8313dbe291def13c`。无需让提供的 checkout 停在该 commit，但所有冻结路径必须仍保持这些字节。远端提交身份来自事前冻结记录；此工具只验证本地提供文件和保存 receipts，不联网查询 GitHub。

## 数学与数据独立性

模型部分使用 Python 标准库 Decimal 的 80 位精度，基本运算分别向负无穷和正无穷舍入。它沿 action-expanded Bellman 递推计算值和两个独立 policy 坐标的偏导，随后把两个偏导相加取得 tied 方向导数。原实验沿合并后的 transition matrix 计算二进制浮点区间，两份实现不共享 evaluator 代码。

每个保存的 world 都从声明的完整 24 目录、保存的 jitter、精确 Fraction 参数重建系数，再只进行一次 binary64 舍入并逐位比较。这里的“重建”是校验已保存输入的代数定义，不抽取新样本；工具没有调用 RNG，也不声称独立重放从 seed 到 jitter 的伪随机序列。

保存的普通浮点评分和梯度诊断，使用预声明的绝对容差 `2e-14` 与独立区间比较。差值正负、是否满足严格改善 floor、接受门的结论都不用这个容差。被接受的门控更新必须在独立有向区间下满足正方向导数，以及实际改善不小于 `1/4 × 方向导数上界 + 精确十进制 1e-12`。

同一数据集上完全相同的 Q32 参数给出精确平局。不同参数的独立差值区间若仍跨零，保留为 `unresolved`，不强行归为平局或胜利。`computed_zero_shared_gradient` 停止只说明原实现算出的梯度为零；工具报告独立导数界以及该最终诊断没有单独曲线行的可观察性限制，不把它当作精确驻点。

## 覆盖范围

- 核对全部 35 个源文件、37 个嵌入 payload 成员、实际输出清单和执行资源上限。
- 核对 24 族的 12 个训练 world 和 32 个评估 world，共 1056 个保存输入，保留每族 jitter 计数。
- 核对全部 72 个 fit 的旋转执行顺序、逐 fit JSONL 与最终 JSON 一致性，以及评估前 barrier 的完整文件摘要。
- 用独立有符号 Q32 整数乘法和截断规则核对每个 native intent/return、完整 trace、序列、输入符号、步长和投影。
- 重算每一候选的独立值和导数界；核对三臂接受决策、保持或更新状态、永久减半、固定门首次拒绝停止，以及接受态循环计数。
- 核对接受、拒绝、零更新、计算零梯度、未用预算和额外诊断评估的全部实际成本；计时范围分别报告。
- 保留全部 24 族的初始变化、两项 control 对比、主训练差值、适应机制激活和预声明 qualification 结果，不择优选种子或终点相位。

保存的 source、barrier 和流程顺序支持“先拟合再生成 assessment”的实现结论；它们不是独立数据托管证明。该工具也不把有限已知模型的实验结果外推为 Agentd 生产采用、通用 RSI 或超越现存 agent 的证明。

## 独立成本与失败保留

计划上限是 CPU 180 秒、wall 300 秒、11000 个唯一的保存 world／参数状态；内部在 CPU 165 秒或 wall 280 秒预留写报告时间。世界按精确系数字节和 Q32 参数缓存，数据集均值独立向外舍入。这些复核成本单独计量，不记入原 T7 的研究预算。

artifact 只在内存读取：最多 64 个 regular relative members、压缩 64 MiB、解压 128 MiB、单 member 32 MiB，不解包至文件系统。结构错误立即终止并保留失败阶段；可继续处理的数值不一致累计至 `anomalies`。成功也保留逐候选的独立改善／导数界、72 个 fit 计数和全部 24 族对比。

工具的固定算术预检只使用三组低次多项式、五组整数截断、三组接受门算例，以及区间倒置、非有限输入、溢出三个拒绝负例。预检没有读取实验结果、生成 world 或调用 native。完整结果核验必须等唯一冻结云端 attempt 的 artifact 取回后进行。
