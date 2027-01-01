# PRED 新固定输入诊断 R1：原执行与保管状态

原唯一新诊断已正常完成：权威外层 exit 0、原 child 0、输出完整且持久。两家族各64个原seed与完整正负镜像，共128对、256条流，每流64个观察。冻结的entered/completed调用数全部相等；原权重、运行时、源码与隔离NumPy环境前后未变。

本目录保留原执行前的完整12文件输入。PROTOCOL.json的未执行字段属于冻结历史，不事后重写；后续实际执行见 [PUBLIC_EXECUTION_STATUS.json](PUBLIC_EXECUTION_STATUS.json)，静审见 [INDEPENDENT_REVIEW_ZH.md](INDEPENDENT_REVIEW_ZH.md)。旧512记录诊断仍是原调用UNKNOWN，没有恢复或重跑旧作业。

## 已核到的结果

独立概率域过滤器与整数质量oracle在保存数组上完成核对：1,257,728个数值、256条完整流、两候选。最大joint误差3.608224830031759e-15、forecast误差9.43689570931383e-16、分解误差4.413136522884997e-15；两条精确oracle路线投影到同一F64的差为0。readout域误差0、归一误差9.992007221626409e-16，原strict plus>minus动作没有替换。零oracle差不表示浮点数没有舍入。

原归档10,648,243字节，SHA256为35cc2560dc18c6f499bff285f5623245687052fc470d9e75d33e93ec77501379。root现已完整取回原归档，核对12个成员hash、全部1257728有限数组值及3120项聚合；原新科学执行未重跑。两家族的冻结性能、原逐对分数及明确标为事后的条件风险分析见[完整结果](RESULTS_ZH.md)、[实际执行与保管](PUBLIC_ACTUAL_EXECUTION.json)和[独立静审](SAVED_CONDITIONAL_RISK_INDEPENDENT_REVIEW_ZH.md)。原额外只读collector的派发与终态仍待对账；完整保管来自直接读取原科学数据，没有新key重投。

wrapper在结果写入前记录3.080729324秒，不是完整下载或归档保管耗时。精确接口调用数不等于全部内部helper/FLOP或聚合CPU成本。科学计算为CPU Python/NumPy；HIA、外部provider、生产采用均为0。

## 机制解释与下一步

冻结库的p约为0.600006、0.75、0.899994，h为0、约0.020004、0.100006、0.300003；诊断名义真值p=0.8、h=0.125/0.25不在网格。已知律oracle差距同时包含模型错设、假设不确定性和更新机制，不能全部归因于rho或某个协方差分量。

原逐对指标已取得，预先预测与观察后隐态评分已分别核对。下一步评估不使用真隐态的参数辨识、支持表示和联合后验修正。任何新权重、样本数或模型类都使用新的明确输入、计数和未来任务评价。镜像记录不能加算为独立样本。共享journal的assignment、实际Context交付、真实请求、原Outcome和credit仍在独立工程主线上闭合。

## 保存结果的复核入口

原RAW.zip完整字节保存在私密证据包；将该同SHA文件与本目录两个消费者置于独立目录后，可只读复核。两个消费者以create-only写入各自结果，不覆盖已存在报告。read_saved_outputs.py与conditional_regret.py保持实际执行时原字节；事后分析未改变冻结指标、旧512行消费者或原十族门。
