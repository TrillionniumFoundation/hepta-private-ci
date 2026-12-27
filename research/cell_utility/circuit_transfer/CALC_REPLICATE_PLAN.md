# 固定核验组合，换到 CogComp Aggregate

已知 [SVAMP 上的补偿诊断](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/f027d9111ec01d028eeaa9d10e42a2ae69bece3c/qualification/trajectory-useful-learning/circuit_transfer/CALC_SETTLE.md)事后只有 0、1、3 三个来源核验、完整输入的一组固定补偿能承受三个顺序和一次完整退出。现在固定其动作、特征、单价、补偿和接收者编号，换到 [CogComp Aggregate](https://github.com/CogComp/arithmetic/tree/9c8b5855e9d25dc312f25569fccb740cab6ab61e)。仅查看了该仓库树和说明中的格式示例，尚未读取目标文件。原件 data/questions.json，598,951 字节，Git 对象 23ee9f8525a080a010174a06f421c2da8f3160bd。文档中的示例编号 1232857298 全部排除。

## 固定可见信息与顺序

- 依原文件顺序处理。仅使用 sQuestion 字段生成输入。移除说明样例和与 GSM8K 训练、测试以及 SVAMP 正文加问题在小写、压缩空白后完全相同的行，另按这一规则在文件内保留首条。所有排除按顺序计数。语义同题、模板或近似表述仍可能重合。其余题都在分母，数字不足、没有可用标准答案、无效运算均算错。按 lSolutions 中任意可解析数值精确匹配，不用四舍五入。不得读取题类或原方程作为输入。
- 以最后一处句点或感叹号之后紧跟的空白分开正文与问题，若无法拆出两个非空部分，则整段作为正文。动作使用完整文本中按书写顺序前两个阿拉伯数字。按留存行号从零开始取模四分给四个模拟用户。原序、逆序、正文摘要排序各从零开始，位置 j 的批次为 floor(8j/N)。重用 [SVAMP 动作选择器](CALC_ACTIONS.md)，本批先确定动作，后验收，最后一批不再学习。
- 固定 0、1、3 三端参与核验，以及其中各自完整退出的三种条件。比较全四端与其单次退出，以及四种固定动作。另作冻结权重迁移，使用全部 SVAMP 中原 0、1、3 三端训练的最后权重，整个目标集不做更新。冻结权重的历史核验成本另列，不免费计作新训练。

## 判断门槛

按答对一题 1 分、每个额外动作核验 0.005 分，基线是固定绝对差。每千题补偿按原编号分别为 +4.33、−2、−6.63、+4.30 分，按实际题数严格等比例缩放。主比较要求三端选择在三种顺序和四种退出条件下，固定补偿后每端净增都非负、各情形总净增都为正。另列若可重定补偿是否有解、是否胜过最强固定动作、相对冻结权重和四端的得失。不能因新题集结果不佳再换提供者或重新分组。公共基准不提供不同真实用户的身份或付款授权。

## 来源

Subhro Roy 与 Dan Roth，Solving General Arithmetic Word Problems（EMNLP 2015），Unit Dependency Graph and its Application to Arithmetic Word Problem Solving（AAAI 2017），Mapping to Declarative Knowledge for Word Problem Solving（TACL 2018）。参见[官方仓库说明](https://github.com/CogComp/arithmetic/blob/9c8b5855e9d25dc312f25569fccb740cab6ab61e/README.md)。
