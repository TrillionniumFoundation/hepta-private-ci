# Stage A v2 实际结果

正常Colab qiqian已执行并收集原分析：740半空间、708原锚margin核验通过；HCSN和EWMA的alpha=0精确区间均空，下界为正而上界为负。原锚点通过，不能写成完整二维族不可行。候选、模型、训练调用均0。

[分析原结果的投影](actual/ANALYSIS.public.json) 与 [控制结果](actual/CONTROL_RESULT.public.json) 分开：控制器因依赖不存在的成功字段返回exit3，原终态保留。当前固定正常源码的keyed release/confirmed effect合同与保存回执一致，见 [字段后审](actual/RELEASE_FIELD_AUDIT.json)。没有重新科学运行来覆盖该终态。

[完整独审](independent_review/SOURCE_REVIEW.json) 与全部41源件均保留。748086B、30成员完整私包已核整SHA/CRC并存Library。独立保存件重构、最小冲突行与二维投影另有冻结协议，尚未执行。实际F64消费者和完整NDU收益仍须各自验证。
