# 新风险保存件读取器：glue 独立静审

## 结论与身份

已全文读新的 `audit_all`、输出封存与 `main`，并核对它们调用的保留前缀接口和原生产记录格式；在本次静态范围内未发现必须阻断的问题。所审快照 58,819 字节，SHA256 `cfdc373c77aee56a51a370891bd6240dce6c6953facceaba8c7733f80af279b7`。新 guard 片段另行交付，尚需主审插入及对完整最终源重新冻结。

这不是保存数据执行结果。读取器、候选、compiler、native 执行均为 0；没有生成新实验样本，也没有重新拟合。科学原包本次仍在收齐，原真实 outcome 必须以完整原件与本读取器后续实际退出为准。

## 前缀与接口

原 37,328 字节前缀内的 25 个函数/类，在新文件中逐个完整源片段相同。前缀整体只有 `ENTRY_SHA` 更新和一条空行差异；新常量与实际保存的 R2 入口 140,922 字节、SHA256 `97d5275bf4d8e934fa329d8ff8676cce2d97e3d56f69335638425d1a3a229524` 完全一致。因此不称整个旧前缀逐字未变。

新调用 `original_guards(risk,binding,build,image)` 的四参数与独立片段一致；`risk` 是外 ZIP、`binding` 来自原外包、`build` 来自原内包编译回执、`image` 是原 `selector.so` 字节。所需全局 helper 和标准库名均已在主文件定义或导入。主文件先核原编译对象、完整 selector 身份与 ABI，再调用 guard，随后才核保存的全部 native 缓冲区，数据依赖顺序明确。

## 归档、字段与计数

外包 35 成员与原封存程序一致：21 输入、10 custody 件、entry intent、2 原 primary/terminal、1 外层 manifest。内包固定文件的 13 个名字与原 driver 所写集合相符；每个调用有 6 个完整文件，每个实际采样流另有两份 intent/result 及实际读取到的 prefix 块。

按主审刚取得的实际计数 657 fresh calls，闭集公式为 `(62+657+35)×6 + 96×2 + 657 + 13 = 5,386`，与其报告的原 primary 成员数相符。这只是计数及命名空间的静态对齐，不代替对原 5,386 件内容逐项读取。

62 固定正例的顺序与生产 `positive_cases` 相符，真实 alias 拒绝使用的首个正例确实相同。34 非 alias 拒绝加 1 alias 的名称、输入变更与长度和原 driver 一致。8 exports、foreign buffer extent 46,144、编译前 ABI 回执、两原 linker 调用及显式/隐式方法计数分别核对，不把 compile-only receipt 当作 native 执行通过。

原固定候选 JSON 只读核得 96 行、三族各 32 行，`shrink_word == BASE` 为 0；因此本限定输入的 192 个 final exact numerator/denominator 计数成立。对未来含 NoUpdate 的其他输入不能直接搬用这个硬编码统计。

## 统计与退出范围

新 glue 不设某个接受数量为通过条件。它保留三族全部结果、480 个 fee 记录的正负下界、缺少完整成本与 owner 证据的拒绝；首个门通过后的实际停止与未通过时完整 NMAX 前缀均按保存 RNG 状态、原 rank/word、完整包记录检查。读取器的 PRNG 重建只是核对已保存模拟流，不证明随机源 IID，也不构成新确认实验。

固定 7 个检查时点和每候选 1/3840 的系列合同未改；原旧 validation 字段不能进入候选投影或新 gate。主要资格依然是已固定正确模型与独立条件样本下的风险界，费用下界不等于完整收益或采用许可。

控制器 transport timeout 可保留为原观察失败，但成功判定还必须有同 UUID、同 entry SHA 的独立原 provider 停止且 exit 0，以及原 outer/child/full custody 相符。`CLOSED` 的状态明确为待外层确认，结果落盘后还检查 source/输入身份、目录 fsync 与最后 wall。输出计数在写 RESULT 前截取，不代表之后封存/最终墙钟检查被绕过；它们仍须由实际成功退出闭合。
