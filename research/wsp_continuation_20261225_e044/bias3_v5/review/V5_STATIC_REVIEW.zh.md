# v5 独立静审：严格分量门与原 J 选择合同

结论：当前源码没有发现阻止预注册封存的功能或数学问题。本审查不执行 programs、selection、materialize、evaluation 或 bootstrap；没有新的模型调用、world、拟合，也没有读取旧测试记录。它不证明候选有效，更不是生产采用授权。

## 审查范围与身份

本次核对 v5 的 `contracts.py`、完整 `run.py`、入口增量、统计增量，以及 prepare、下一阶段组包器、实际资源限制 wrapper。18 份 Python 模块和三份 host 工具均通过 AST 解析。与 v4 比较，原科学文件只有 `run.py`、`cloud_entry.py`、`statistics.py` 改动，新增 `contracts.py`。13 份已经通过 v4 功能资格的执行依赖逐字相同，并逐项匹配原资格收据；未重新跑旧 world 或资格模型。逐文件摘要和检查结果见同目录 `V5_STATIC_REVIEW.json`。

## 选择集合关系

对共同的有限选择集，令语义合格集合为 S，原 E6 的指标为基准。严格合同再要求 mean 不降低、CVaR 不增加、calls 不增加，并要求原 J 严格高于 E6 才允许替换。J 合同只要求属于 S 且 J 严格高于 E6。将 E6 加入两者的回退集合后，严格合同的可选集合包含于 J 合同的可选集合。因此，对同一组精确有限混合指标，J-selected 的选择集 J 至少等于 strict-selected。

这里的集合关系必须包含“严格优于 E6”的替换规则；不能把仅通过分量门但 J 恰好等于基准的 raw 候选当成必须被替换选中。实现从 E6 开始，只在严格大于当前最佳 J 时更新，按固定 γ 顺序遍历，所以同分保留先到候选。`choose` 的最终断言与上述关系一致。

该关系只针对共同选择指标。新的测试 world、独立 law、总体分布上的 J 均不受此支配关系保证。J 合同允许用某些分量退化换取标量 J 改善；源码的 `component_gates_all_arms` 保留全部分量成败，报告不能把 J 门通过改写为原严格门已经闭合。

## 原权重和实际 Actor 合同

五个 γ、原半径和三偏置修改程序均继承原资格版本，没有新增 γ、标签、梯度或拟合。真实 F64 写回、以保存后的实际差计算半径、其余 4321 个网络词及其他字段保护、完整零编辑 gzip 恒等、实际原 Actor 预测与有限图前缀检查均未改。语义失败仍保留实际动作与 PMF，不用基准行为覆盖失败候选。

前缀资格与调用数界仍限于完整检查的有限状态图，以及相同 law 下的路径耦合。均值、尾部风险和完整 J 不由前缀性质推出。两种 law 的每 world 调用界均在实际 PMF 上另作检查。第九个逻辑臂只是已有物理 checkpoint 的别名，复用须以完整 checkpoint 字节身份相同为前提。

## 信息流、别名和回滚

programs 和 selection 阶段拒绝出现 independent law 或完整原 checkpoint；输入模型也明确没有 `nominal_raw`。选择后将两个标签连同五个不可变程序和全部选择指标 seal。完整 checkpoint 只在验证 seal 后进入 materialize，并检查三偏置词、canonical reduced model、实际原 Actor 逐词桥接。新 test 随机数在 verify seal、materialization、完整基座及源摘要之后生成。

两个选择结果即使指向同一个 immutable checkpoint，仍分别写入两个 staging 文件，分别保存 edit receipt。测试时 strict-selected 检查两种 law 的 prefix、score、mean、risk、calls；J-selected 检查两种 law 的 prefix、score、原 J。任一所属门失败，仅恢复该 staging 的原完整 gzip。恢复需当前与 before 双端摘要匹配；不可变候选和全部测试证据保留。基准回退返回 `no_edit`，不会制造一次“成功修改”。

测试后没有重新选择 γ、重做 selection 或调整门。所有九臂、两种 law、所有分量均报告。主比较固定为 independent law 下 J-selected 减 strict-selected 的 J。原统计实现除 schema 外逐字不变，沿用完整 world 配对、重池化 PMF 后重算 CVaR 的 bootstrap；本审查未运行统计。

## 结论边界

这是一项对固定五程序的选择合同比较。静审通过不等于新样本收益通过；有限测试门也不是总体统计采用规则。未证明整个权重空间最优，未进行同目标 Adam 比较，未访问生产 broker、未修改 Pocket4 执行状态。本审查仅支持继续既定的封存与预注册流程。
