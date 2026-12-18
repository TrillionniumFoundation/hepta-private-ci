# continuation 静态复核更正

本更正追加到此前静态审阅 blob `10aa8144242a3471665e673d6c936a2be9554ffb`；原审阅、原源码及实际失败记录均不修改。

event_control 报告一次冻结 continuation 实际执行在第一步 2 次真实 decoder 调用完成后，于 run_continuation.validate_prefix 的 `expected[k]["metadata"]` 访问抛出 KeyError。owner 已标记 failed，实际费用不退款；没有执行独立 audit 或自动重跑。以上执行事实以根与执行代理保存的原始证据为准，本审阅者没有重新运行模型。

我此前静态审阅没有发现这一数据接口错误，因此“未见阻断”结论不包含且不能替代实际旧数据 schema 准入。该遗漏应明确保留。

只读检查固定 ZIP `59cbbde5704301c34c62e7b6b447912e20e20cf9cdb57c8d8e941e68f4f591d8` 的 results/RESULT.json，checkpoint 摘要字段是 file、bytes、sha256、step、state_sha256、u。完整 metadata 位于相应 NPZ 的 metadata 成员中。原 runner 使用摘要的地方有两处相同错误：validate_prefix，以及 FINISH 后检查 k7 accepted state。摘要访问应直接取 state_sha256；独立 audit 中从 NPZ 读取的 metadata 应保持原层级，不能全局替换。

这次错误没有提供“原 prefix 字节不等”的证据，也不否定2次实际进入/完成费用已发生。新的修正仍须另行源冻结、审阅与授权，并在任何 decoder 调用前用原实际文件完成全部旧数据 schema 和摘要/数组身份准入；原失败与更正都必须随结果发布。

三节点学习设计已按真实 schema 区分 RESULT 摘要和 NPZ metadata；本更正本身没有进行新拟合、质量计算或模型执行。
