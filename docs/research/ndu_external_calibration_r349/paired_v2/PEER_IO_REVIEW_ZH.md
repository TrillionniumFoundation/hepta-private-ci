# R349 paired V2：最小 IO 后继独立审阅

## 接受范围

V2 两项 IO 修复在源码控制流上闭合，未发现新确定阻断。这是源码接受，不是再分析或故障注入实际资格。

完整后继：5df859a414d26237b876a693a788edd635c489b2，450829 B，SHA256 0aae05d3d4f4a3b9492af3403805c1ca9b7cc6318b86d56e2e38eae4c5389736，36成员。

绑定文件：

- source/saved_inputs.py：15982 B / 33a3f0bdbee86368eeb122bf0aa923f1f3dbd129c5e8ccca20671cd2cd76f95e。
- source/reanalyze.py：12495 B / 9c40fe88af2003f58f63beab607f39b1884c69274f4b6118b9c872eaaa9a846e。
- SOURCE_DELTA.patch：11227 B / 1b173e38c24439e0af547ac80e4a7dfc7e9d2dc42bcceadacb4c50984d130c1b。
- paired_bounds.py 仍为12382 B / c6ac6cda518a6389472198890de58b10cf3b93cc3e99864fb3e371e2b96861f5。

## 精确变化和静态核对

一次独立纯文本/AST/身份审计62/62通过，exit0，内部耗时0.10365071101114154秒。没有导入候选、执行mock、求矩或计算新界。

完整统一差异从V1 before和V2 after重新生成，与作者11227 B patch原字相等。只改变saved_inputs.py、reanalyze.py、PROTOCOL_ZH.md、THEORY_ZH.md、CONFIG.json、LOCAL_INVOCATION.json六件。

paired数学核和旧父文六件原字不变。THEORY/PROTOCOL各仅改一行histogram口径，没有改定理。CONFIG仅更新两源pin和新输出目录；invocation只更新v2路径及相关pins；归档、500成员清单、profile、置信预算、菜单和资源上限不变。

saved_inputs的旧函数只有Saved.__init__及Saved.verify_archive_after的AST改变，新增member_bytes和独立verify_archive_after。reanalyze旧函数只有main的AST变化，其余Output、source_snapshot、audit_saved_truth等保持；导入增加新helper。

## 首错与资源所有权

member_bytes先接管stream；read出错先保存原exception，finally独立close一次并记录cleanup。已存在primary不被覆盖，只有没有primary的单独close错才成为primary。

Saved显式保存BytesIO与tar句柄，try中的读取、数量或pin错误先成为primary；finally依次尝试tar、buffer各自close，前者失败不阻止后者。成员close错误已由member_bytes上抛，外层后继清理不能覆盖它。随后重新抛原异常对象和traceback。

这修复了V1的context-manager双故障覆盖和临时extractfile流未显式关闭问题。源码没有把关闭失败写成已关闭，也没有重试同一fd。

## 构造失败后的独立后验

read_regular成功后立即向caller-owned result["archive_before"]发布实际观察，先于whole pin、成员和shape检查。Saved构造后续失败也不会丢掉这份已取得的身份。

main finally根据config和archive_before独立回读，不再依赖Saved构造是否返回。回读仍核同一固定路径whole pin及真实metadata；其异常经原primary/late规则处理，不能覆盖原构造失败。

若初次read_regular没有成功，不捏造before。成功构造后的原对象method保留为新helper的薄委托。唯一现有调用者main已传第四个progress参数，CLI入口按新pin绑定。

## 数学、菜单与结果口径

新progress只传证据，不参与critic、概率、差值、半径或事件。paired_bounds原字可直接继承本peer对L5–L11的数学接受。

文案现在准确记录108 raw均构造直方图，其中36份train histogram不拟合、72份calibration histogram重建原矩。158976 index计量不变，无重新抽样/训练。

BoundInconsistency仍是记录在案的条件拒绝。完整流程complete与bound_rows_complete、实际新根数必须分开；不能把exit0当作八根全有有效数值。新正负界、时间、资源和事件实际状态尚待Root唯一入口，不能由这份SOURCE_ONLY peer填入。

## 未执行维护案例

若Root另行安排维护回归，最小有意义情形为：

- 成员read抛A、member close抛B、tar close抛C、buffer close抛D；A为primary，B/C/D独立记录。
- tar open抛A、buffer close抛B；A保持。
- 归档read已完成，成员pin或工作帽失败；Saved未返回仍有archive_before，after-read仍尝试。
- 前一情形after-read再抛B；原错误仍保持。
- 健康路径原字成员及数学输入与V1一致。

本agent未执行这些案例；V2控制流接受不冒充故障资格。

