# 真实账本规范排序回归与原覆盖汇总错误

源码 6cb367e72dec0074609503cd25917f3b8539ee5f；父源码 fe353a5。
唯一原 job 1a2561e60d8-e37d-1cb07。
原测试真实追加原生 Decision 后读取规范顺序，并保留原 selected、
propensity、support、独立签名和 Outcome 关联条件；不是 mock 排序断言。

实际 cargo/nextest 返回 0，1 个测试运行、1 通过、391 跳过。
测试 1.036 秒，完整命令 68.681728147 秒；10812 个源文件前后不变。
原 TEST.stderr 134911 B，SHA
7de7ed116c345664a3bfbb60a6015c91208cef3a6f16d269c7a07ccab36390b6。

原 wrapper 只匹配复数 tests run，遗漏原日志的单数 1 test run，
所以原 RESULT-ORIGINAL 保留 FAILED_OR_MISSING_COVERAGE 和 count=null，
不把它改写为通过。独立只读 reconciliation 逐字校验完整原日志、
原 RESULT 和两个源 manifest，确认原实际 1/1 PASS；没有重跑测试、
Qwen、工具程序或拟合。两个回执分别保留，没有把新校正伪装成原记录。

源 manifest SHA cf80270d593ca7ea3cd63991dadadacf59c0773d2c574f92ce31ec43a6599460。
原结果 SHA df869bf9544ee792b79ca1389f20cd028e5e5b010f3c07223ebe8777dc3d9744。
只读覆盖回执 SHA ef6aa1c92a97c8829ea4bf41d90fda5a5fcb6f4b4b806fed2a7ffe207be9bdd7。

这只闭合原生候选顺序回归，不代表正常入口完成、科学收益或采用。
