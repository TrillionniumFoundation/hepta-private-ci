# 固定 P15 候选的区间 SSE 资格

一次 V2 编译和一次区间资格均实际成功：16/16 包含原实际系数精确 SSE，预先固定的 4/4 候选上界低于保存旧设计下界，320/320 检查为真。没有新增求解、target、训练、模型前向或重选面。

- [结果、16 区间宽度、4 个余量与完整成本](RESULTS_20261221_ZH.md)
- [所有 320 项原检查](execution/qualification-v1/checker-output/RESULT.json)
- [原生实际计数与 IEEE 观测](execution/qualification-v1/native-output/RESULT.json)
- [受管理事件与成本](execution/qualification-v1/RESULT.json)
- [精确有理摘要](summary/WIDTH_AND_MARGIN_SUMMARY_V1.json)
- [冻结推导](candidate-v2/THEORY_INTERVAL_SSE_20261221_ZH.md)、[协议](candidate-v2/PROTOCOL_INTERVAL_SSE_V1.md)、[V1→V2 差分](candidate-v2/V1_TO_V2.patch)
- [独立静审](independent-review/INDEPENDENT_INTERVAL_SSE_REVIEW_20261221_ZH.md)
- [输入 47 文件清单](input-bundle-v1/INPUT_MANIFEST.json)
- [实际编译与 ELF](compile-and-binding/build-v1-codegen1/RESULT.json)
- [完整交付清单](PACKAGE_MANIFEST.json)

新快检查复用原完整 rank/KKT/选面/实际 SSE/旧 lower 资格，不替代这些证明。0.016992 CPU 秒是区间核心时间；Q 整体在最终控制记录前为 0.197568 CPU 秒。两者都不能被称作全训练时间或同覆盖检查的普遍加速。

历史冻结文件保持原字；其“尚未执行”状态由本文及 actual RESULT 补充，不回写历史。所有模型/数据仍是原已曝光诊断范围。
