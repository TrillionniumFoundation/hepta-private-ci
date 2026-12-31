# 配对统计组件：确定性合成资格

本目录保存一次已完成的**数值组件资格**，范围是区间包围、配对二阶矩、整数累计、输入绑定和拒绝路径。所有 8 对、16 条记录和 128 份二点有限测度都是确定性人工夹具。它们不来自真实世界或模型策略，不是 IID 样本，也不能用于人口置信结论、模型质量或交易收益声明。

## 实际完成的检查

| 项目 | 实际结果 |
|---|---:|
| 冻结数学对 / 原始记录 | 8 / 16 |
| 完整坐标 | 15,150 |
| 独立 Fraction functional 包围 | 121,200 / 121,200 |
| 独立 Fraction 平方包围 | 121,200 / 121,200 |
| Python 整数对 Q32/u128 moments | 15,150 / 15,150 |
| 独立均值 / 方差标量 | 15,150 / 15,150 |
| 独立重建比较报告 | 30 / 30 |
| 拒绝和绑定门 | 10 / 10 |
| 运行输入执行前后身份 | 27 / 27 |

唯一资格作业为 `1a2af48b4a1-d253-29ecf`，可信终态 succeeded / exit 0。CPU 1.632421084 秒，内部 wall 1.772570962 秒，峰值 RSS 58,548 KiB；使用 Python 3.11.15、NumPy 2.3.5，未导入 Torch。原始输出和终态分别见 `q1/` 与 `execution/`。这些时间只描述合成算术，不估计真实世界 PMF 的成本。

pooled 的两半均使用同一 pooled 网格和同一固定 candidate η，向外平均后才更新一次二阶矩。calls 夹具的一项可手算见证为左值 −5、右值 2：正确平方为 9/4，而两个平方的错误平均为 29/2。mean 和 risk 的完整精确分数保留在原结果。

## 文件与复核

`pair_gate.py`、`qualify_synthetic.py`、`SYNTHETIC_PROTOCOL.json`、`SYNTHETIC_FREEZE.json`、全部 `fixtures/` 与原结果均为原字副本。没有重新序列化科学 JSON，没有发布路径投影冒充原执行源码。发布清单给出每一件的字节数、SHA256 和 Git blob 身份。

`numeric_core/` 和 `design_source/` 是本次实际读取的固定数值支持与聚合设计材料；可确认的公开源路径与所有原字身份列在 `UPSTREAM_PINS.json`。其中历史候选 η 只是预先固定的数学参数。夹具中 D/A 的标签沿用待评价工件的名字，**并不表示这些工件已经恢复、被加载或被评价**。本目录不含 D/A 私有参数、真实模型行、旧私有 PMF stream、主机绝对路径或账号数据。

本次实际运行输入结束后复核 27 项。proof、diff 和 fixture builder 等文档由启动器在执行前核冻结身份，不属于这 27 项 after 计数。原冻结文件中的“未执行”状态是执行前记录，保留其原字；执行结果见本目录单独终态。

当前证明为 `PROOF.v2.zh.md`。旧 `PROOF.zh.md` 中“每坐标双侧 EB”措辞有误，按单侧 LCB 更正并保留 `PROOF_v1_to_v2.diff`。数值代码未因这项措辞修订改变。来源是 [Maurer–Pontil, COLT 2009, Theorem 4 与 §1.2](https://www.learningtheory.org/colt2009/papers/012.pdf)。

独立静审见 `INDEPENDENT_STATIC_REVIEW.zh.md`，完整结果解释见 `REPORT.zh.md`。重新运行本组件是新一次资格，应使用新的输出目录并另记成本：

```text
python qualify_synthetic.py SYNTHETIC_PROTOCOL.json NEW_OUTPUT_DIRECTORY
```

上述命令需要 NumPy，并且保留原协议的资源、身份、失败和大小门。发布整理没有执行这个命令，没有重跑资格。

## 尚未解决的原实验依赖

原 D/A 最终各 1,272 B 参数、原 512 世界 stream 仍未恢复。原 512 重放、实际 PMF 容量观测、新独立配对 world 实验均未完成；本合成资格不替代它们。未来实验仍需固定完整抽样与逐行来源合同。D 含解析梯度和导数线搜索；A 是同 159 坐标的一阶 Adam，model-backward=0 不能表述为严格无梯度优化。

本次新增真实世界、熵、模型调用、模型策略 PMF、训练、LP 和 native 调用均为 0；`current_population_qualification` 与 `production_adoption` 均为 false。
