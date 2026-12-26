# v2 收集器有限回归结果

本次普通 workspace 中的实际源码冻结为 `c2346404c76cdb0d64bab2fc584fd6d618468ac16bd03a620cadb78ebdc11431`（freeze_v2.json）。首次执行 `regression_run_01` 返回 0；五个合成子进程、十一项检查全部通过。源码在执行前后哈希一致。

| 场景 | 实际观察 | 收集判断 |
|---|---|---|
| 正常结束 | stdout/stderr 精确双流内容，返回 0 | passed |
| 预期 trap | 非空 stderr，返回 -SIGABRT | passed，原始 stderr 留存 |
| 0.5 秒超时 | 双流标记已输出，受控子进程组被终止，观察到 -SIGKILL | failed，partial_output=true |
| 子进程异常 | 原始 stderr 包含前缀与 RuntimeError traceback，返回 1 | failed |
| 验证器异常后注入存储失败 | 原始双流和验证 traceback 已保留；result.json 写入被合成 ENOSPC 拒绝 | 存储异常向上传播，不生成完成收据或 campaign |

前两个 result.json 在后续失败后逐字节未变。四个完成的 case 各有逐项 journal 结果事件；它们的 campaign 正确报告 all_expected_outcomes=false，因为包含故意触发的失败。独立 regression_summary.json 的 all_passed=true 只表示这些收集行为符合测试预期。

最后一个 case 的注入点仅覆盖 result.json 写入失败，不覆盖任意时间的真实磁盘、目录 fsync、机器掉电、孤立后台进程或网络存储故障。收集器不能保证不可写存储中继续生成失败收据；部分文件的存在不代表完整结果。

本轮 HIA 原生镜像加载次数为 0，没有重复 v1 的 2,837 个正常用例或 12 个 trap，也没有重新编译或变更 v1。native_campaign.py 的默认路径只打印计划；其执行适配器尚未在 v2 下运行完整原生集。v1 的已有有限数值结论、来源绑定和历史失败收集限制继续独立保留。

原始资料包含每个 case 的 intent、started、stdout.bin、stderr.bin、result（能完成者）、逐项 journal，另有验证器 traceback。发布清单排除 Python 缓存，不排除原始 stderr 或故障路径留下的部分证据。
