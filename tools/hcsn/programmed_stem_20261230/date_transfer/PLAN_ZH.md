# 日期识别和解析的独立来源

已知 [LoCoMo 日期实验](../dialogue_date/README_ZH.md)和先前 MASSIVE 区间读出的结果。采用另一套由开发人员编写的应用规格 [Microsoft Recognizers-Text](https://github.com/microsoft/Recognizers-Text/tree/da7edcff59f669b2a460ab9d400e36298f0d658e)，参考 [Specs 说明](https://github.com/microsoft/Recognizers-Text/blob/da7edcff59f669b2a460ab9d400e36298f0d658e/Specs/README.md)、[.NET 测试框架](https://github.com/microsoft/Recognizers-Text/blob/da7edcff59f669b2a460ab9d400e36298f0d658e/.NET/Microsoft.Recognizers.Text.DataDrivenTests/TestBase.cs)和 [MIT 许可](https://github.com/microsoft/Recognizers-Text/blob/da7edcff59f669b2a460ab9d400e36298f0d658e/LICENSE)。事前只取中英文 DateParser.json 两个对象的元数据。两份文件均在程序、规则和指标冻结后取得。每种语言先全批预测，两种全部完成后再开标注。仅保留汇总。样例可能重复或依赖，不能直接推断用户分布。此前公开资料有可能通过其他渠道被看到。

- 模型只接收语言名、Input、Context.ReferenceDateTime。日期缺失时停用相对量，照常识别完整的显式日期。不得读系统时钟替代输入。输入按原文，使用半开区间，评分换成 UTF-16 码元。语言是用户给定的分化角色。输入中可能出现多个候选或无候选。输出每个日期的起点、长度、过去与未来两种日期，不输出个人数据或设备指令。
- 以 LoCoMo 日历整数算子为父版，继承日历转换与日期偏移。直接写入英语、汉语分化触发器与备选区间权重，复用固定循环 ReLU 解码器。额外比较直接动态规划、最长优先、去歧义双值、仅绝对日期和仅相对日期。日期运算另用标准库核验。HIA 与 CPU 编译的 C 稀疏矩阵只用于前向，未训练、未用 GPU。主方法为 loop。
- 逐例主指标是按原顺序完整匹配所有日期的区间、过去日和未来日。另报只要求位置、只要求两种值、保留单一值的命中，以及非空候选。不给分的项目包括不支持的日期表示、缺少预期字段或忽略解析的标记，但都计入全体主分母。给出可复核的标准日期子组、无锚点组、去重复组以及不同语言，不能只汇报易题。空参考与空输出相符可计完整匹配，同时单列。保留原文、顺序与字符宽度，格式调整需记录原因。未核对 Timex 字符串、类型和其他字段，不主张通过官方完整测试。
- 只有 loop 与同目标直接动态规划全部结果相同，并在两种语言都严格增加非空完整匹配、未损害原有正确，才分别报告求解等价和相对于最长优先的语义收益。不能用比单个简化读头强来宣称优于原版 Microsoft 软件。没有使用原识别器输出作为权重。
