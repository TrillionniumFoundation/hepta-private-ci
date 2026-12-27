# F32-word→Q24：真实 crate 资格的 Root 接受

完整实际包 `3ee9738650b655a48bda7305f251ead5bda3836d` 为1104532 B，SHA256 `28d469573783dceb53703a9b597a42c6856981d10378a4c2042d7af4845f34a0`。
Root 全文核73件payload，独立643项原始内容、请求、日志、源码与时序检查通过，没有新增H或测试调用。

实际准备→完整crate测试→scoped fix→fmt全部H0、双流完整持久、terminal确认。
测试原H为desktop / `1a2b8ad6715-49c7-79e`，digest `7479563175232295a1599fd5f00f599a20e608daab19439c8692a2284349008c`。
原stderr48730 B / SHA256 `f847c214416ab87bb80f0f807d54e579d070a20333eaed259909deec9507d78d`。

**332/332 PASS，0 skipped；六个新增测试各通过一次。**
Root 核连续1…332序号和332个唯一测试名，以及唯一nextest总结。
runner起始行报告7个binaries；PASS记录实际涉及6个不同binary名称。两种计数分别保留，不推断未在PASS行出现的第七项执行了测试。
四个原process_read页逐字接合为完整日志；早期页在当时达到EOF不等于进程已经结束，最终以终态和最后完整字节范围接受。

## 实际来源与源码保持

实际本地HEAD为 `4840389aac7761332e76deed788116148dd393a2`，原bridge格式化dirty差分逐字保留。
逻辑内容父是PR8822格式化head `5b454df88fe96c1f7d47d3f05983ee71260512dc`。
本轮三候选为lib增加1mod与2pubuse，以及两个已独立验证的转换/测试文件。
全部11件测试前后源文件和lock/workspace的完整pin/version一致。
fix后与fmt后13件观测文件内容、metadata完全一致；最终三候选逐字等于已测试输入。
遵守AGENTS，fix/fmt后未重跑测试；本轮没有stage、ref或target清理。

## 闭合范围

这关闭了F32-word→Q24原语在真实hepta-neuron crate内的模块注册、公开导出、编译和该次完整测试资格。
原语拒绝NaN/Inf和超出[-8,8]的有限数，使用整数实现nearest-ties-even，不执行剪裁或自动归一化。
实际模型的tensor名称、F32LE解释、模态顺序、归一化半段、trained projector以及shared encoder语义接合仍由后续数据链验证。
本次结果不代替全模态训练质量或完整NDU收益评估。

ORIGINAL_MEMBERS.jsonl保留全部原content，宽整数不重写。
ROOT_RETAINED_VERIFIER.js接收原包文本、成员映射、执行审阅包、三源候选及父格式化记录；辅助函数体见ROOT_VERIFIER_HELPERS.js。
ROOT_CHECKS.jsonl分组保存643项独立检查，ROOT_ACCEPTANCE.json保存接受结果。
