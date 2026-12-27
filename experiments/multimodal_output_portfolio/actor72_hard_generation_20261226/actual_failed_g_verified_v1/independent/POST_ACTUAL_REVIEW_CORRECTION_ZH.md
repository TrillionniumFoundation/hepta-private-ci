# 首次实际 G 失败后的审阅更正

原 Actor72 G/C 独立静审和 64 源均保留。原静审未发现的具体问题由首次真实 G 暴露：原 reader 的 capture manifest 只在 `frame.manifest_sha256` 保存该身份；G 的 readback 误读取顶层 `manifest_sha256`。同类字段引用还存在于尚未执行的旧 C prior 和 consumer readback。原静审不能代替这次真实接口验收，也不能据此把 G failed1 改为成功。

首次 G 正常作业 `1a2b565350d-d253-387ab` 的退出码 1、完整原 streams、两失败 receipts、两 ZIP 与 source 均固定。主研究函数返回和 GROUP_CLOSE 完成，随后后处理 KeyError；完整 1342/2514/322/2836 是否可恢复，交给独立只读实际验收，不从计划推断。

原 `KERNEL.semantic_counts.new_cache_consumer_named_calls = 35` 是未来 C 的计划，不是 G 已执行的 35 次调用。首次 G 中 C 实际为 0。原 KERNEL PASSED 指主函数已返回，不能覆盖正常作业 FAILED。

本次独立源码只改自己复制的 readback helper 的函数名、范围说明和 nested hash 访问；原 vendor reader 不增字段、不回填历史结果。新完整 normal、source、PROCESS、文件清单和 ZIP 成功是另一条读取证据。未来 C 必须采用同时承认原 G FAILED 与本次独立读取成功的新 composed admission，不能伪置旧 `normal_complete_exit0`。

先前“未导入递归 objective helper”的元数据表述也已由原作者单独 addendum 更正：helper 被导入，但本 G/C CE 路径只使用 `_ce/_context`，不执行 C0/native/递归 driver。两项元数据更正都没有改变原科学源或返回。
