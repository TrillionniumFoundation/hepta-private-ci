# state-flag理论V2增量独立审阅

结论：V2的两项边界及CE/仿射措辞已落实，未见新增确定数学错误。全文106行/8320B，SHA b3481da982c2a45f69ce468c46a336cb3b9d0aa1ea9b2ec98689e6422dba2da9；实际完整读取及原V1精确diff为9ab7a1/0。

- S2明确固定根law下仿射两子树贡献相加，CE的−log一般耦合。
- S4明确h=(k,j)、固定评估target、确定性I、200+120叶，以及wrong最终token与IT可修正初始错误token的区别。
- 随机I/省略j改用条件指数矩，不用条件平均回报的指数。
- S5区分理想P导数、固定数值节点q52 law、公共prefix/CDF规则与raw export额外舍入。

另外实际全文读取旧shared训练源torch_objective.py 51行/SHA8b9facae8f6240f2e8ecd1deb56c5db6a86041dc7893e89fad8a9d4453e46849，conditional_utility确为逐输入指数CE；proposal_masses.py55行/SHA5d1eb7e9fb6b01f6dfae8cd941270e07337cd42fc59e9cce83d8848f9ba2cd96，确实保留累计CDF归一、ceil中点cell数、正P零q记录及原拒绝门。读取工具5aa210/0，无模块import。

新实验协议是另一个SOURCE ONLY候选，尚待绑定最终三checkpoint/运行时/开发集；不以本审阅代替其执行资格。没有数组解码、forward、搜索、训练或新增科学检查。原V1审阅及原稿不改。
