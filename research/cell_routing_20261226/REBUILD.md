# 从固定 Git 对象重新得到训练输入

原本机磁盘离线后，从 [Google 原始数据](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue/tree/e852981ae34990f4358979625854259302feaa78)重新读取全部 181 份公开对话和三个目录，核对原始长度和 Git 对象。没有重新导入任何个人轨迹。来源与使用范围见[原协议](DIALOGUE_PLAN.md)。

[第二套实现](dialogue_rebuild.mjs)先从当前用户话语、上条系统回复和历史计数生成特征，之后才读取当前系统动作标签。64 个二元量和一列截距另行保存，词汇表示按角色区分单词与相邻两词。保留原始按整段对话分组、首项服务、边选择留出和当前服务覆盖。中间的分块编码只保存在计算会话，不发布原始文本、逐行特征或模型。

| 原分区 | 对话 | 决策位置 | 非零词汇索引 |
|---|---:|---:|---:|
| 训练 | 16,142 | 164,982 | 6,240,574 |
| 开发 | 2,482 | 24,363 | 913,105 |
| 测试 | 4,201 | 42,297 | 1,703,040 |

[重建摘要](dialogue_rebuild.json)中三个分区各八组连续数组均与原 Python 运行的 [训练与开发摘要](dialogue_inputs.json)、[测试摘要](dialogue_results.json)逐字节摘要相等。本次在 JavaScript 环境从 GitHub 读取数据并运行转换，文件入口提供小端 Node.js 下使用本地 JSON 或 .json.gz 的复算途径。工作盘恢复后在 Node.js 24.24.0 重跑整个本地文件入口，输出与断线期间的重建结果逐字节相同。

~~~sh
node dialogue_rebuild.mjs "$SGD" | cmp - dialogue_rebuild.json
~~~
