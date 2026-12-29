# Owner failure preservation：首错保留修复与真实方法边界回归

本目录给出两个独立 successor bridge，修复 `step` 在主执行失败后，又遇到失败状态提交异常时的首错覆盖。完整原来源、历史别名、原稿与逐字 diff 在 `SOURCE_BUNDLE.original.json`。历史 frozen_repo 保持原字。

## 实际结果

Root 导入四个完整原始/修复模块，调用真实 `step` 方法，以显式 adapter、owner、编码器边界替身注入故障；21 个行为用例通过。两份原代码确实复现后一个异常成为最外层异常、history 为空；修复后重新抛出同一个 primary 对象并记录一次失败 history。

覆盖执行失败、失败提交成功/双失败、BaseException、异常字符串格式化陷阱、Durable payload 验证与两次编码失败、成功路径、提交结果不确定及第二次 step 拒绝。原成功提交不确定分支保持原行为，禁止第二次执行或再次失败提交。

`owner_failure_commit_confirmed=false` 仅表示没有得到确认；测试包含先发生失败标记副作用再抛错的边界，不能据此推断数据库回滚或批准重试。新字段只出现在失败历史中。

## 接入范围

`source/owner_bridge.py` 与 `source/durable_bridge.py` 是可审查的完整 successor 源码。它们保留原依赖导入，需在对应冻结依赖树中采用并重新绑定 source/profile；本目录不自动改变历史实验入口。

`tests/test_primary_error.py` 是边界回归入口；完整实际 JSON 和原工具回执保存于 `REGRESSION_COMPLETE_RECORD.json`。测试执行过实际桥接方法，真实神经模型、Torch 序列化、SQLite、native、控制求解与 H job 均为 0。

数据库事务集成、硬退出/OOM、history.append 本身失败、任意故障下的持久日志，以及生产调用者迁移，不由这些边界用例覆盖。最新 JointForward 的对应路径已有独立二级失败处理，不将这两处旧缺陷扩写为其现有成功结果失效。
