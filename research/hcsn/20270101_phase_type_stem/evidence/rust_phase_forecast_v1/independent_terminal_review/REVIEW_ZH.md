# Forecast V2 保留结果与格式身份独立复核

本复核仅解析已有源码、日志、JUnit、冻结和终态回执；没有导入模型、driver、oracle，没有编译、测试或科学调用，也未修改候选。
来源基线固定为 `475bae8f978796e2fb8cd7ffc33bd4f72a8ad230`。
V2 冻结 SHA256 为 `e919ea0d67fa3c4ee8f3910bf5ef3c3609ff17319267e9cf5a952a17a572b975`。
远端 gate 的 FREEZE.json 为 `b693a8ab1f51432d761ee4a7b142f1b550871733d481ddf7744a9e8b55947260`；它额外保存 V1 的 previous_files，所有 V2 字段和新增前像数组均逐项核对。

## 执行记录

- V1 在 E0659 宏导入歧义处编译失败，exit 101；34 条诊断不是 34 次试验，未执行测试案例。
- V1→V2 13 个候选文件中仅新增测试模块变化，精确只加 `use pretty_assertions::assert_eq;`。
- V2 定向原始 PASS 记录和 JUnit 都为 4；控制台过滤跳过 509，8 binaries，exit 0。
- V2 包回归原始 PASS 记录和 JUnit 都为 512；控制台默认跳过 1，8 binaries，exit 0；JUnit 有 7 个非空 suite。
- 默认 ignored 项未被计入 JUnit testcase；控制台跳过数与 XML testcase 数不混用。
- 两轮均无 RETRY/FAIL 记录，四个新 forecast 案例在定向和包回归各执行一次，不能算八个独立案例。
- gate 与 formatter 的 durable 终态均为 exit 0、output_complete/output_durable，stdout/stderr 未截断。

## 实际信号与边界

两轮的四条 PHASE_FORECAST_SIGNAL 对象逐字段相同，使用整数 JSON 解析保留超大绝对时刻。
now/delayed 的 time 均为 `9223372036854775826`、sequence 为 2、完整 posterior 四个 u64 完全相同；
Q24 分别为 `[16037362,739854,0,0]` 和 `[7957834,8819382,0,0]`，实际选择分别为 a、b。
同 H 标签控制的 p4/Q24/目标/操作/选择/时刻均相同，checkpoint 身份摘要不同。
这些 marker 来自测试内同 tick 额外只读数值重算；其 checkpoint 与真实提案相等的断言已在先前静态审阅中核对。
当前结果支持既定 H 被实际消费及有限 owner 功能合同；不支持新知识、任务泛化、校准风险或 HIA 消费声明。
包回归中两项旧 Phase fresh-process 案例确实通过，但没有执行新的 forecast genesis 跨进程恢复；新 forecast 恢复仍为同进程 drop/reopen。

## 源码与格式

V1/V2 各 13 个冻结 SHA 均匹配；13 个 tested、after_fix、final、最终分片源逐件重算，旧路径前像 SHA/Git blob 均匹配。
just fix exit 0 且 13 文件字节全未变；just fmt exit 0，只有四文件改变，未见范围外变化。
四份差分限于空白、尾逗号、相同导入的排序，以及一个已逐行检查的单表达式 map closure 外层块。
保留字符串/注释内容的有界 token 比较及导入多重集比较通过；这是格式审阅，不是 Rust 编译器语义证明。
实际 512 项通过绑定 V2 格式前字节；格式后没有重测，发布分片也未分别执行额外 gate。
最终新生产模块为 250/140 行、测试模块为 608 行；测试源与最终源 SHA 全部在 CHECK_SUMMARY.json 中分列。

## 审阅过程说明

本审阅首个纯数据脚本因误要求远端扩展 FREEZE 与本地 FREEZE 字节相等而失败；检查发现唯一附加字段 previous_files 后改为精确字段/前像核对。
该审阅器失败保留于 PARSER_ATTEMPT01.json，不属于候选编译/科学 gate，也没有改变源码或验收门槛。
修正后的确定性字节和日志核对 exit 0；CHECK_SUMMARY.json SHA256 为 `2a54969e089ccd2cbdb9c020aff5e8421f823946101e8d72b6ae35eacc67bcf8`。
本次未发现必须修改候选或已读发布说明的问题；归档 tar 最终成员校验由封包方完成，本复核不冒称检查尚未冻结的 tar。
