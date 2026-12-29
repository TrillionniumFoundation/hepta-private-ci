# WSP4VLA：公开逐试验记录重算与能力保持检查

## 结果与范围

固定 [DSBA-Lab/WSP4VLA `d3696207de5e49d9a8e63f15f443beb96e433306`](https://github.com/DSBA-Lab/WSP4VLA/tree/d3696207de5e49d9a8e63f15f443beb96e433306) 的 10 个输入文件。原 `results/reproduce.py --check` 执行一次并以 exit 0 完成：所有原表格单元和图中计数匹配。随后用独立标准库程序按 model、condition、task、start、seed、input 核对 592 条 transfer 记录，形成 296 对同起点的 clean/perturbed 结果，覆盖 8 种设置与 4 种方法。

这是对作者已发布结果的重算，未重新执行机器人、模型或 Agent 搜索。记录已经公开，不能作为新盲测，也没有用它们选择 Hepta 候选。原脚本及输入未改动；本目录的 SOURCE、PROTOCOL 与 RESULT 记录本轮的实际工作。

## 逐样本保持的重要性

下面仅列原模型与 protected 方法的配对计数。数字由本轮独立聚合生成；“损失/新增”以各设置中原本成功/失败的 clean 样本为基准。

| 模型、扰动 | 配对数 | 扰动成功：原→编辑 | 干净成功：原→编辑 | 干净成功损失/新增 |
| --- | ---: | ---: | ---: | ---: |
| Smol、LIBERO90、blur | 32 | 5→10 | 11→10 | 3/2 |
| Smol、LIBERO90、shadow | 32 | 7→9 | 11→9 | 3/1 |
| Smol、LIBERO90、translation | 32 | 14→8 | 11→11 | 1/1 |
| Smol、MetaWorld、occlusion | 52 | 9→15 | 24→21 | 5/2 |
| Smol、MetaWorld、shadow | 52 | 8→14 | 24→24 | 6/6 |
| XVLA、LIBERO90、blur | 32 | 0→21 | 32→32 | 0/0 |
| XVLA、LIBERO90、shadow | 32 | 30→31 | 32→32 | 0/0 |
| XVLA、LIBERO90、translation | 32 | 13→15 | 32→32 | 0/0 |

8 种设置中，7 种的扰动成功数提高；这 7 种中有 3 种 clean 总成功数下降，4 种至少损失一个原本成功的 clean 样本。MetaWorld shadow 的 clean 总数保持 24→24，却包含 6 个成功损失和 6 个新增成功。这不等于全部旧能力保持。translation 的失败同样完整保留。

每种方法都验证恒等式 `编辑成功数−原成功数=新增成功数−损失成功数`，以及 `保留成功数+损失成功数=原成功数`。原始不同模型、任务或扰动并非独立同分布样本，本报告不把它们任意合并成一个总体显著性结论。上游 bootstrap 的任务与起点分组、种子和 20,000 次抽样保持不变；没有重新选择区间算法。

## 对 Hepta 的具体影响

真实 ACT 的保持检查需保留逐样本身份，分别报告旧正确样本是否仍正确、新修复样本、旧错误样本是否恶化，以及 raw margin、温度概率、最终建议和 NDU。均值改善与“没有损失任何旧成功”是不同条件。若要求 PRICE 字节完全保持，还需逐行比较原生输出字节，不能以总体 PRICE 准确率相同替代。

WSP4VLA 的保护性代数依赖同一物理状态的 clean/perturbed 激活对；当前 ACT 历史缓存不包含这样的观测对，因此本轮没有把现有标签或相邻行伪装成该方法所需的配对数据，也没有声称已在 Hepta 重现其机器人编辑效果。方法来源：[论文](https://arxiv.org/abs/2612.41035)、[固定编辑源码](https://github.com/DSBA-Lab/WSP4VLA/blob/d3696207de5e49d9a8e63f15f443beb96e433306/wsp4vla/edit.py)。

## 成本、身份与发布范围

Python 3.12.16、NumPy 2.3.5；原重算子进程墙钟 0.419407 秒、CPU 0.421815 秒；含本轮配对审计内部墙钟 0.438666 秒，协调器 CPU 0.022228 秒。新增 forward、backward、机器人试验、Agent session 和权重修改均为 0。

- SOURCE：7,910 B，`75cea7ce07be7433de3f9e531e6cf77922f436d30f532aa5c24efb7e305b15d5`。
- PROTOCOL：3,650 B，`3d8d67d4f01439b5ed3d0f3d8c5682e43a665a701da4a1f3264817bfb3892936`。
- RESULT：15,639 B，`058d95cb248a5209a5a2951b5cacd0ab754067607987dd96e8d3d8e71455c57c`。

公开本轮原创程序、来源 pin、协议、聚合计算结果与分析。已检查的上游树中未找到许可证，因而本次不重新分发上游代码、完整表格、CSV 或模型；重现者需自行从上述固定版本取得输入并遵守来源条件。
