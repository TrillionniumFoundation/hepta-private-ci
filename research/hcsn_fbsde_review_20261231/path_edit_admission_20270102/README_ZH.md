# HCSN 路径编辑准入与有限费用编辑界

日期：2027-01-02。规范理论为 [`THEORY_ZH.md`](THEORY_ZH.md)，独立代数审阅为 [`INDEPENDENT_REVIEW_ZH.md`](INDEPENDENT_REVIEW_ZH.md)。本目录补充同一路径合同的编辑准入和原目标误差门，不创建第二套控制器。

## 结论

固定原物理路径律、温度、终点、滤过、支持及控制族后，完整未来费用编辑振幅为 R 时，原目标的编辑退化不超过 R²/(8λ)。若实际执行律对编辑后目标律的正确方向 KL 不超过 κ，合成界为 (√(λκ)+R/√(8λ))²。界使用完整路径成本；计数 KL 仅在给定计数后的条件路径律相同时可替代路径 KL。它们不声称编辑后可严格优于同问题的原精确最优律。

同扩散、同 reset 的活动漂移编辑可在原能量合同内比较；扩散二次变差改变、已经执行的不同 reset 规则、初始原子或信息滤过改变，需要重新判断支持、适应性和可实施性。对物理参数求导与能否用固定 P 的费用倾斜实现，是不同问题。

## 独立检查与唯一规范源

[`RUN_ZH.md`](RUN_ZH.md) 说明 12 个有限分布案例、116 项断言的实际运行及范围。它们验证代数界、1–4 节点的原计数势统计、扩散网格 KL 发散公式和 reset 支持反例；0 节点为空概率积检查，未扩展原 `CountPotential` 的至少一节点合同。输入分布是预设有限正分布，不是实际 HCSN 设备数据；没有路径训练、owner 执行或全任务胜出声明。

发布脚本 [`validate_path_edit_bounds.py`](validate_path_edit_bounds.py) 只导入仓库唯一 [`count_potential.py`](../../../tools/hcsn/stateful_linear_operator_20261231_r19/count_potential.py)，并核对原 blob `3296bdcc1d5b56fb491e41ed03634f15ab452b9f`。本目录没有复制该实现。所用固定基线为 `hepta-private-ci@27944c924debe7f03289d15b506e1bbffbb9ceaf`。

从仓库根目录运行，给一个尚不存在的输出路径：

```bash
python3 research/hcsn_fbsde_review_20261231/path_edit_admission_20270102/validate_path_edit_bounds.py --output /tmp/path_edit_bounds.new.json
```

脚本依赖 mpmath，使用 100 位十进制工作精度；不会覆盖已有输出。若未来规范费用源身份改变，应先审查兼容性和新源，不能静默删除固定源检查来继承旧资格。

## 恢复、重跑和去重

原临时环境丢失后，理论和原脚本从已完成的工具调用恢复，并与此前记录的 SHA256 一致。旧磁盘 raw JSON 未被找回；恢复后真实重新执行，生成 [`PATH_EDIT_BOUND_CHECKS.rerun_after_reset.json`](PATH_EDIT_BOUND_CHECKS.rerun_after_reset.json)。它的哈希与重置前记录相同，仍明确标为重跑而非旧原件。对应 [`PATH_EDIT_RERUN_RECEIPT.json`](PATH_EDIT_RERUN_RECEIPT.json) 保留原启动路径错误及其修正后有效运行。

发布时仅适配脚本的规范源导入和新输出路径，再实际执行一次；[`PUBLICATION_RERUN_RECEIPT.json`](PUBLICATION_RERUN_RECEIPT.json) 记录该次源码、时间、命令和输出身份。新结果与上述已存结果逐字节一致，因此只保存一份结果内容、保留两个不同执行回执。原脚本哈希和发布脚本哈希不相同，不能互相冒充。完整对应关系见 [`PROVENANCE.json`](PROVENANCE.json)。

本目录的数学条件不等于森林预算新源码的正式资格。森林实现与重构决策分别见 [`../forest_budget_20270102/THEORY_ZH.md`](../forest_budget_20270102/THEORY_ZH.md) 和 [`WORKSTREAM_DECISION_ZH.md`](../forest_budget_20270102/WORKSTREAM_DECISION_ZH.md)；独立运行身份保持各自范围。
