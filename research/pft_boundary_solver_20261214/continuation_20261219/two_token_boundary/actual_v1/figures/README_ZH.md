# 两 token 真实结果图

左图呈现两步实际 greedy 全词表 margin，与固定验收线 0.5 对照。中图保留全部 16 个曝光保护样本的 NLL 变化及原行序，红色为发生 top-1 改变的第 12 行。右图比较原胜者在父模型与候选上的 margin，负值显示该原胜者已被超过。

该单候选解出了 285→EOS 0，同时改变一行保护预测；四个状态分别解释，不作统一成功标签。父参数与 buffer 已恢复。没有重新运行模型、选择最好样本或新的候选。图数据逐项来自 main SHA fd76ec1c17592e268b122d643bb0c96ee18a8dd5dd8dfb0ab873495cd7ad32e2；外层 SHA 9ca3fa484ad0af0658862f6461fb310d194a69919a3043c7e110b1e0ba283e73。

PLOT_DATA.json 与 protection_rows.csv 保存全部绘图值；FIGURE_MANIFEST.json 给出图与数据 SHA、作者后处理成本和脚本身份。该作者后处理检查 JSON 内部一致性，完整原数组独立复核另有记录。两步 full-vocabulary margin 是针对既定 prefix；16 行保护数据已曝光，不属于新 holdout。

生成脚本位于 ../../analysis/plot_actual_boundary.py。原始结果文件位于本目录上一级。运行脚本需要 NumPy 与 Matplotlib；目标输出目录必须尚不存在。
