# 固定 tokenizer 输入复演：独立源码与结果审查

## 审查范围

根审查读取 `tokenizer_replay_v2.py` 的完整执行路径、v2 冻结协议、32 行结果和原生进程终态回执，并从已落盘 JSON 独立计算行数、标记集合、长度区间、输入摘要数量及类别计数总和。没有重新运行 tokenizer、模型或新的样本，也没有重复计算科学样本数。

| 绑定对象 | SHA-256 |
| --- | --- |
| v2 源码 | `e7ff4c456d59262958f63ca6172ecfbc68af2415cbe47cbf7541cfb3b8a0cf09` |
| v2 声明协议 | `e58421188fee6e012f73fae108289119e2c30886e10f11ea8b47aed1f0556db1` |
| 结果 | `cba590143d5688210bc7b2ae488cfa65c29760a0e79804ff21d1f2d669bdb646` |

## 通过的范围

源码先校验原始 job、dataset、feature、child manifest、tokenizer 文件及所执行的运行时代码。每行根据原 measurement row ID 重建输入，校验 300 秒标签、`price_input_id` 与原捕获顺序。七个 return-bin 文本与类别索引逐项绑定。

实际执行了原 `load_local_tokenizer` 构造路径；序列构造使用固定 `laya/common.py` 中原函数的 AST 子集，包括 `build_sequence`、`build_head` 和文本渲染函数。没有重写这些函数的内容。原 `dataset.encode_rows` 整体函数与 Torch 张量整理没有执行，因此报告应表述为“原 tokenizer 与纯序列函数复演”。

32/32 行的声明检查通过。独立从结果重新汇总得到：

- 32 个不同的重放 token 摘要；序列长度 381–846，均不超过原 1024 门。
- 所有标记位置均为 `[49, 60, 76, 91, 106, 121, 137]`，完整 head 长度为 150。
- 每行七个完整 option span 与原渲染顺序一致；指令和状态没有截断。
- 原标签和原预测计数各为 32；分别为 `[0,5,8,9,5,4,1]` 与 `[20,0,1,0,2,8,1]`。
- 原捕获 `marker_mask` 的七项有效标志与当前七个标记相容。该 mask 只保存有效性，不保存历史 token 位置。

作业 `1a2c4ff065c-49c7-1c9d0` 实际退出 0，输出完整且持久化。结果记录 wall 6.41875 秒、CPU 4.48436 秒，网络连接尝试与 Python 模型权重文件 open 尝试均为 0；没有 encoder、模型 forward、GPU 初始化、拟合步骤、新观察或生产写入。

## 失败与资源边界

v1 因原 tokenizer 构造间接导入 Torch，触发审计程序自设的 `NO_TORCH_AFTER_TOKENIZER` 门，在任何逐行复演前退出 1。原 v1 源、协议和失败回执均保留。v2 预先声明允许该依赖导入，保留同一输入、原 tokenizer、序列参数、科学检查、网络/模型执行限制及 1 GiB cgroup。该变更没有根据分类结果调参。

v2 cgroup 的 `memory.peak` 为 **1,073,741,824 B，等于硬上限**，`memory.events max=1481`，OOM 与 OOM kill 均为 0；RSS 峰值为 944,152,576 B。协议的“不超过上限且无 OOM”条件通过，但不能据此声称资源宽裕，也不能把此测量用于批准完整 encoder 运行。

Python socket/open 监测和 GPU 初始化检查的范围应照实保留；它们不是操作系统全部系统调用的形式化证明。

## 仍不能推出的结论

历史 GPU capture 没有持久化 `input_ids`、`attention_mask`、`marker_pos`、`qtype`，因此没有历史编码张量可供逐字节比较。当前固定输入复演通过，不能反推未保留的历史张量完全一致。

本结果排除了当前固定版本下已检查的选项顺序、标记和截断错误，没有定位第 0 类偏置的唯一成因，没有测量 encoder 的候选位置敏感性，也没有验证完整 PRICE→ACT 策略。32 行全部已用于原训练或选择，不能改称留出集或新增市场观察。

**审查结论：支持“当前固定输入的原 tokenizer/纯序列函数复演 32/32 通过”；不支持历史 GPU token 身份、完整前向、泛化或收益改善的扩张结论。**
