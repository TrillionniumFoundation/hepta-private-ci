# 单次已保存同点 → 71 callbacks + literal5 → Q192

可执行源码交付，不是已完成数学实验。入口 `ENTRY.py`；完整接口、精确数据语义、失败门与资源见 `PROTOCOL_ZH.md`。

数学核 `f3148b9c…` 与保存图消费者 `7337888c…` 原字继承，`metadata/INHERITANCE.json` 列逐字来源。根只能先生成 draft、实审并 finalize，随后在独立 root 启动一次；不需要先单独运行71提取器。

## 根执行顺序

1. 安装完整新 source ZIP；安装器只写新 root 并 AST，不执行候选或区间。
2. 本地或远端用 `controls/BUILD_REQUEST.py --source SOURCE --source-sha MF --point-spec provenance/POINT_SPEC.original.json --output NEW_DRAFT` 生成实际来源 draft。
3. 根填写 `ROOT_REVIEW.template.json` 的三个 null；再次调用相同 builder，增加 `--review FILLED`，输出到另一个新目录。
4. 原字上传 finalize 清单里的两件，执行其 `NORMAL_REQUEST.json`。保全全部 request/start/status/logs 和终态原件。
5. 完整结果是 `generated/STRICT_RESULT.original.json`；每个 interval 的两个有符号十六进制整数除以2^192。若需人读小数，另做有标记的显示转换，不替换这份精确结果。

本次仅对一个已成功的旧同点定义严格值；无新端点、无新策略、无改善/采纳结论。原 F64 J 与四 H 保留为来源诊断；B law5/2、full94 及三臂新 TRIAL 的实际输入需要各自来源适配，不能自动接入本包。
