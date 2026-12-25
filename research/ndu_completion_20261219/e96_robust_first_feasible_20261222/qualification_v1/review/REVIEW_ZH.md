# 新32项有限资格的独立源码复核

## 结论与范围

在本报告限定的固定源码、32项预期及入口范围内，未发现确定阻断。结论是静态审阅，不是实际32例通过，不证明跨运行物理确定性、真实来源数组或新增端点九门成功。Root独占实际H与Git调度。

候选SOURCE_MANIFEST.json为1280 B / d0cc9cb9140f958a36270d7bcc8cce6f2e1491ef6938729fd380a216398ee463。10候选加22件直接来源/依赖，共32文件233883 B，首末全文/SHA/不可变版本全部相同。完整路径在READ_IDENTITIES.json。本次没有import、AST执行、资格运行、模型、AD、LP、exp/log、H或Git操作；关于AST抽取次数的讨论仅说明未来程序行为。

ENTRY_DIFF.patch从原e96_state_boundaries.py精确重建新入口：3 hunks，+8/−5，完整文本相等。旧158文件stdlib清单27507 B / 990268d3a715d13303127cdc29367a21e3afb6831ece3e76ae5635d16defd50e全文已读；本次没有另外核读其158个运行库文件。未来入口真实逐文件首末核验。

## 32项固定预期

| 范围 | 手核结果 |
| --- | --- |
| 1–3 | combine保留旧五门；新pixel失败拒绝。旧cheap拒绝时原CE与新root保持None。同权重比值区间[1/2,3/2]保持unresolved。 |
| 4–8 | k-major/seed序正例新增次序7103/k3、9301/k3、8207/k4、9301/k4、8207/k5，首次选择3/5/4。旧十槽按原位置消费；最多14新槽；零新槽无当前物理计数。旧槽禁止重放，首错后不能next或覆盖首错。 |
| 9–12 | epsilon=1/256拒绝。同权重比值恒1/2，零新log下界1/10；错配极值50未被采用。pixel一行1、其余−1/511，均值0而support=1/512。MAC support恰0合法。 |
| 13–20 | 完整14状态字段后才剔除3个历史RNG字段；18parameter+3buffer、state_dict无额外tensor；当前RNG不可变。22源字节、固定路径和别名门，逐项覆盖缺RNG、非RNG改变、额外role、字节/别名/目录项改变。 |
| 21–26 | 部分来源不可ready；原九字段key含历史RNG。实际OriginAudit定义处理3×512合成行。26数组首位篡改、尾部1B拒绝；close次错独立记录，原数组主错保留。 |
| 27–28 | 父端独立IO重折叠先成功，再以一个NPY返回数篡改拒绝。新child adapter和parent Checker分别处理512 cheap及512 CE合成行，三个signed向量及same-weight moment相等；父端3072次解析单列。 |
| 29–32 | 非零exit与布尔False均拒绝。实际History.saved消费旧扁平表及诊断包装files，未重写包装；错误schema拒绝。合成H不认证真实旧H。 |

32分支名称/顺序与CASE_PLAN逐项一致。旧115/10/15实际资格不换名为本32项。最终SOURCE_FREEZE仍须包含本4新Python及全部生产/复用依赖；当前小包不是完整可执行冻结树。

## 替身与保留范围

Search、combine、OriginAudit、parent robust Checker和IO refold正常消费固定定义。robust Work、StagedAcceptance、CrossRunState/source_closure、ClosedOrigin和旧BaselineReuse只抽取完整定义，核名字集合/基数，未改函数体。

Tensor/FixedState/isfinite、原CE返回、selected NPY服务是显式合成替身。origin使用真实内存gzip/EOF/close，但ARRAYS只返回预制payload，没有ZIP/NPZ解码。source_closure读真实源码字节/路径，以局部namespace构造模块与别名；未更换进程sys.modules。唯一模块全局注入为gzip关闭故障，finally恢复原对象。

这覆盖信息给定时的代码门，不证明Torch内核、真实tensor、RNG非干扰或实际来源。parent正例没有运行原物理打分器，源码明确original_physical_checker_executed=False。

## 固定工作界

OriginAudit构造3×34=102成员读；完整run再读48组ARRAYS/TRACE=96，正例合计198。1536×26=39936哈希，1536×171952=264118272 B。key案例成功构造102读，伪key在再次成员读前拒绝；其余三个来源负例各102+2=104，五fixture共612读。

gzip构造5×48=240卷，打开48+3=51，selected同为51。哈希39936+26+832+26=40820；payload为264118272+171952+5502464+171952=269964640 B。EOF负例先处理32行再读1B；两个数组负例各26次哈希后在整行比较拒绝。费用保留失败前缀，不把全计划记为已执行。

完整定义抽取3个schedule+8个state/source+2个not-ready+1个parent=14。三个source fixture各1个HISTORY_INPUTS和22源码，加抽取共83次额外源码读，声明8MiB上界。全freeze/stdlib双遍身份工作另外执行，不含在83内。每个新槽522 attempts/331085056 MAC仅为合成Work登记，不是真实前向测量。

有理核沿用saved_error_budget；same-weight和父子重折叠按真实算术定义计数，父端3072个字段解析另列。没有把替身byte生成冒充模型算术。

## 失败、保存和实际H

指定拒绝仅捕获ValueError并要求精确文本；TimeoutError及其他异常不会被当预期拒绝吞掉。execute在每例前后checkpoint；异常记录当前失败并重抛，已完成前缀保留，未到案例不计passed。100s cooperative、120s H、256MiB、CPU100、RESULT单件1MiB均保持；固定界不是按时完成承诺。

入口try内首错保存type/message/traceback。初始source/runtime准入、导入前准备或最终写入/回读失败可能直接非零且没有完整RESULT，不能将本报告理解为全部故障都保证产出记录。成功路径核完整source/runtime首末、FE_TONEAREST、隔离no-site/no-bytecode及已载入模块位置，拒绝Torch/NumPy和pycache。

RESULT以xb写入、flush/fsync、全文回读和精确单文件库存闭合；打印flush后再检查deadline。晚期失败可能留下passed=true的旧JSON，但实际H必须非零；未来gate不可仅凭JSON通过，须完整32例、同freeze/runtime、实际H0与双EOF。

本报告不要求改冻结候选或追加案例。真实来源三origin全量字节、父子科学复核、新九门结果和本次资格H均未执行。
