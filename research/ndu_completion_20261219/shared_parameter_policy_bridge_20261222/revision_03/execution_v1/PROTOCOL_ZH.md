# 共享政策14例的单次实际入口

只调用已发表revision_03的run(q, progress)与既有Exact；禁止调用旧main/旧案例、模型、梯度、LP、SDE或Native。原14例、256位和100000次 checked values 上限均保持，原helper20秒保留，整个新入口也限制20秒。H外层30秒、256MiB、CPU100。源码与15件外部来源、158件运行时在执行前后逐字核对，输出为create-only finite_run_v1。实际运行前须发布本入口并把正常ref核过的提交SHA作为参数。所有失败保留progress/首错，RESULT快照不能替代实际H终态与双EOF。来源文稿的SOURCE_ONLY字段作为冻结历史保留，实际运行另存结果，不覆盖原SOURCE。
