# 实际输出质量约束下的固定三候选回溯

本目录是后续开发修订的 source-only 实现，尚未 import 候选或执行模型。它针对一次已保存的 joint update：proxy 增益与实际 codec 效用下降并存；保存路径归因显示概率贡献为正、payload/反馈贡献为负。

## 固定改动

从同一原 Stateful before 的22块原字节与同一18块原 recursive gradient 独立生成三个候选。复用保存的原step=0.125（原norm=.08787321831325211<1），分别乘1/4、1/16、1/64，实际乘数为0.03125、0.0078125、0.001953125。每坐标依原合同独立F64乘法、加法、box clamp，再cast回原dtype。没有after checkpoint插值、候选串接、新梯度或新梯度范数。四个unused flow块逐字保留。

## 完整生成与评分

直接复用冻结的 `stateful_actual.generate_actual_two_step`、原codec和实际decoded-feedback状态转移。每个候选先生成并保存全部八棵树，再从原输入bundle语义读取32个目标payload并评分。输入准备阶段只读取已保存的embedding、mask和元数据；包的完整字节哈希不等于将target交给生成器。每棵树仍有9节点、76payload、81边、73叶。

本轮只做每context与自己的目标评分，不重跑原64格cross-target矩阵，因此不声称本轮测了paired contrast。保存全部三档24棵树、1824份payload、1752叶评分和三个完整22块checkpoint。所有候选均从同一原before出发，之后才统一选择。

## 接受门

八输入条件actual CE的均值至少提高1e-6；joint G及四模态q的精确Fraction期望逐项不得下降；all_payloads_valid_probability和text_valid_nonempty_probability必须同时精确等于1。CE比较用保存F64值的有理表示之差与1/1000000比较。该余量是工程判定门，没有统计显著性或外向舍入区间含义。pooled CE另报，不参与接受。

全部三档完成后，按固定步长从大到小选择首个通过者；全部完成且均未通过才保留原before。不选择CE最大者，不继续缩步。异常、缺失或保全不完整是incomplete，不能写成none-pass。科学侧SELECTION记录仍待真实native exit和完整原件门完成，不自动部署或覆写原checkpoint。

## 最小实现与资源边界

- `backtrack_inputs.py`：三份原始输入准入、完整布局与每块词身份；延后目标payload读取。
- `backtrack_common.py`：同一稳定F64 CE、精确质量期望、双有效性门和first-pass规则。
- `backtrack_run.py`：三个独立投影、实际生成/评分和完整检查点保留。
- `SOURCE_BINDINGS.json`：既有19个执行源码、上游完整科学原包、保存before/grad、原before评分、原环境和已完成独立审计的身份。
- 现有Colab private-input合同要求总输入≤8MiB、每文件≤4MiB；拟用before.words、gradient_recursive.words和一个metadata ZIP。source-only检查发现所需原件齐全；不会上传98MB原科学包代替小输入。
- 入口沿用原600秒CPU、AS16GiB、4MiB单文件、96MiB全部native artifacts边界；science510秒、入口576秒是上限而非要求填满。完整原件超过限额则保留已有前缀并失败，不删字段挤入。

新入口须保存原Python/NumPy/Torch/SciPy/mpmath环境原件，并在forward之前核对版本、包入口字节身份及单线程设置；差异要写明并停止，不静默安装升级。包入口身份不能当作全部编译库或CPU特性逐位相同的证明。

## 本轮能回答的问题

是否有一个事先固定的缩小提议通过所定实际训练表门。三档均被拒绝同样是完整可报告结果。该研究继续使用原八个训练输入，有明确的自适应开发历史，不建立新输入泛化、条件语义能力、全局最优、一般recursive NDU或实际硬件成本的结论。原大步失败和此次所有失败候选均保留。理论边界见 [ACTUAL_QUALITY_BACKTRACKING_ZH.md](ACTUAL_QUALITY_BACKTRACKING_ZH.md)。
