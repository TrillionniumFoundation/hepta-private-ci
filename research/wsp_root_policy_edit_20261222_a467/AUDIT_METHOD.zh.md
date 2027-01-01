# 固定开发选择后的双law与支付分布审计

仅使用 SELECTED.json 固定的5个候选，另加E6父策略与原R3参考策略。所有组内选择已由own开发177精确均值完成；本审计不更新参数、阈值、候选排序或组内胜者。independent law属于同177个已暴露开发世界，不是新的确认集。R3只作为原始目标的更强参考，不参与本轮拟合或重选。

对每个世界、每种law、每个完整动作策略运行原冻结 exact evaluator：完整图反向DP，以及保留所有实际路径费用和Call/Put二元支付的精确PMF。验证两条均值计算相等、概率质量为1、期望调用数相等；父E6/R3分别核对已存canonical和PMF工件。新候选own根值必须与前阶段精确根评价一致。首次分歧、负优势、终点/Continuation贡献沿用root_eval，并与完整DP再次核对。

逐候选报告相对E6和R3的平均收益差、正/负/零根、最大单根损失、调用数差、逐世界CVaR95损失差，以及等世界权重混合支付分布的pooled CVaR95。pooled CVaR不能用逐世界CVaR平均替代。混合分布仅定义在固定177个世界上，不作总体风险声明。

调用价格与风险权重未取得生产binding，故只保留符号化开发目标差值 Delta mean - gamma Delta pooled CVaR95 - c Delta calls；不把任意自选gamma/c当成生产NDU准入。R3比较、风险和independent结果用于审计及拒绝理由，不改变SELECTED。

所有输入从原容器建立仅development177的白名单；只放行full_world及E6/R3动作、canonical、PMF。历史64/64与Pocket future226数值均不读取。全部源、选择和输入清单哈希先固定，单线程CPU600秒、wall1200秒、2GiB内存、整个增量32MiB输出上限；固定开发审计完成后再提交尚未运行的新确认协议供root审核。
