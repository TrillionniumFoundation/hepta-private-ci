# 以语义结构迁移到第三个数学题来源

[1B 子体实验](../story_revise/README_ZH.md)表明，九处旧动作改写的所有子集都不能使新题净分超过父版。本实验改动从题面到事件的映射，允许同一时间核处理不同步骤。SVAMP 全体和 ASDiv 全体都作为可见开发材料。将每条题干和问题拼成一段再解析，避免依赖它们预先提供的句界。

## 新面板

- 首次登记时只读了 [CogComp 项目介绍](https://cogcomp.github.io/arithmetic/) 与 [上游说明](https://github.com/CogComp/arithmetic/blob/9c8b5855e9d25dc312f25569fccb740cab6ab61e/README.md)、目录和对象号。说明中有单个示例，包含 4.0 与 36.0。尚未取 [Aggregate 问题文件](https://github.com/CogComp/arithmetic/blob/9c8b5855e9d25dc312f25569fccb740cab6ab61e/data/questions.json)，文件为 598,951 字节，Git 对象 23ee9f8525a080a010174a06f421c2da8f3160bd。
- 引用 Subhro Roy 与 Dan Roth 的 Solving General Arithmetic Word Problems（EMNLP 2015）、Unit Dependency Graph and its Application to Arithmetic Word Problem Solving（AAAI 2017）以及 Mapping to Declarative Knowledge for Word Problem Solving（TACL 2018）。只取 sQuestion 生成模型输入，不能用作者给出的数量数组、方程、对齐、类型、题号或标注的比率。仅在提交预测摘要后才读 lSolutions 作参考。数据公开，可能与其他公开库或模型预训练重合，不宣称独立用户。
- 按原始顺序覆盖每道题，无法解析仍保留在分母。保留全部与去近邻两组。归一化整数、小数和按千分位书写的数字为相同标记，小写化英文，取连续词三元组集合。排除和 SVAMP、ASDiv 以及上游单一说明例子中任一条整段归一相同或 Jaccard 达 0.5 的输入，剩余为去近邻。不能保证排除所有语义相近的题。
- 正确 +1、错误 −4、拒答 0。输出须为单个有限数。仅 lSolutions 是单个数且绝对误差不超过 0.000001 时可计对。主方案要在全部与去近邻两组均达到作答率至少 15%、净分为正、净分严格超过同文本归一的旧父版、答对数不少于旧父版。首次不达门槛保留失败。开发成绩不作新来源证明。

## 实验约束

宿主可作分词、数词解析、数量和单位归属、构造事件、分步依赖调度及拒答。选择算子的权重从手写语义依赖直接编译，包含一次及多次应用，数值计算由已有数位头承担。所有宿主操作都需要披露，额外编码不能被算成模型自己学会。主版、弱化版、同语义直接操作表和旧父版的具体差异在开发后再次锁定。每道题只送入同一条程序，禁止查询旧答案或按题号路由。封存推理版本之后再获取新面板。
