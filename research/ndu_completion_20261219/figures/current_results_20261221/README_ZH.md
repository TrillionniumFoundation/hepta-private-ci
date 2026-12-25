# 当前 NDU 输出控制研究结果图

这张图汇总三组已经结束并保存原始结果的实验。绘图只读取五份已固定的 JSON，计算差值和比率，不重新训练、推理、抽样、评分或 bootstrap。`PLOT_DATA.json` 绑定全部输入的字节数、SHA256、原始数值及绘图所用数据；Python 3.12.16、Matplotlib 3.10.8。

## A：被选路径训练后的质量

三种路径训练方法各完成三个种子，共九次训练。图示相对原 joint 策略的平均 J 变化，乘以 1000 便于阅读。蓝、绿、橙分别表示随机策略期望、greedy 策略期望及保存的实际单路径结果。随机与 greedy 期望的六个比较均为负；LOO 的实际单路径差为正不代表其期望质量提升。359 个开发输入已在此前使用，不是新独立测试集；保留所有九个聚合比较，不筛掉负结果。

## B：完整记录路径的延迟

每个配置有 57,345 条正式路径，横条为总 wall time / 总正式路径数。散点是全部 3 个种子 × 5 轮的组均值，并非置信区间或独立数据样本。这里 HIA 是已资格的 fused guard/合法选择实现；actor/generator 仍有 NumPy F64 计算，不能将这张图解释为完整网络的 HIA F64 性能。

HIA 相对匹配的 guarded NumPy 路径约快 10.12%，但比 direct F64 logits、legacy F64 softmax 和 static T 仍慢。所有配置的实际时间窗口都包含其声明的状态、检查、记录工作，不是去除记录后的生产推理延迟。动态方法的线性 MAC 更少也没有自动带来最低 wall time。

## C：共享计算图与原 dense 实现

每个种子是一对固定数据、初始状态和批序的 600 步训练，共三对六次训练。比率是 shared wall / dense wall；小于 1 表示该时间窗口更短。共享图的 forward 时间上升，backward 和整个 fit 时间下降。整个 fit 包含保存与封存，运行于共享主机；仅这三对有限观测不能给出通用加速保证。参数差达到浮点误差量级，不能称逐位相同。

## 原始来源

输入均来自研究分支固定提交 `c37101407e0c298bbbba8fed5abe74510eb90489` 的以下目录：

- `selected_trajectory_evaluation_results_20261221/`：原始/新策略比较及保留策略汇总。
- `low_cost_control_20261220/raw_f64_wholepath_results_20261221/projection/`：五个配置与全部十五组记录。
- `factorized_exact_paired_training_results_20261221/`：六次成对训练的原始结果。

首次布局存在标题与图例间距问题，第二次只调整画布高度和上下间距；两次 `PLOT_DATA.json` 的字节相同。两次绘图进程实际退出均为 0；没有因此产生第二次科学实验。第二版 PNG 已实际打开检查。`MANIFEST.json` 绑定绘图生成时的五个文件，`EXECUTION_RECEIPT.json` 保留两个真实工具结束记录及范围说明。

文件提供 PNG 预览、SVG 矢量版本和 PDF 导出。原始 PDF 为 42,632 B；本次 Library 实际保存并回读的 PDF 为 67,503 B，SHA256 1f6ef21f5664f5c63aff8cd9e17f8d7e3ffc72fe796cb04fd01042569330d0d1。该 Library PDF 已实际核对单页、文本并渲染查看，图表内容与布局一致；字节变化原因未作推断。Git 中保留原始 PDF，不能将二者称为逐字相同。

