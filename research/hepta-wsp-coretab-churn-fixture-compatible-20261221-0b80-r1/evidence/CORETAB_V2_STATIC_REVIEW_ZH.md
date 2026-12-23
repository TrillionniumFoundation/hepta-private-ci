# CoreTab v2 独立静态复核

对象：`/tmp/wsp0b80-coretab-fixture-preparation-v1/run_fixture_once.py`，25,232 字节，SHA-256 `f41f49e862bd0a1b39fef6513fc2cdfa8e0475f50114342d29bc9110ff20579b`。本次只读 v1→v2 完整差异及 v2 计数、比较、终末写入段；未导入模块、运行夹具、查询环境或安装依赖。

两项原审阅发现均已修正。兼容数组门直接调用 `np.testing.assert_allclose(got, want, rtol=1e-9)`，与原测试 API 和默认参数一致，不再使用更宽的 `np.allclose(..., atol=1e-8)`。固定版本严格门仍独立保留。

计数已区分调用意图、原实现返回、observer 完成。`original_program_call` 透明返回原 build 的对象，并在上游 network.check 之前记录 build 返回；run_build、forward、load_task、AUC、预处理和静态检查也各有返回层计数。observer 保存失败不再抹去已返回的原计算。evaluate 前置日志失败发生于 `scientific_started` 置真之前。新增计数没有改变成功路径的原调用次数或返回值。

没有发现这两项修订的阻断问题。调用意图仍不是实际底层每个乘法的执行计数；明确的命名保留了该边界。源码成功不代表路线或数值配置已经合格，也不代表论文全部重放或新模型改进。本审阅不授权未冻结环境的科学运行。

终末资源口径：Python guard 延续到保存、目录 fsync 和 stdout flush；完成认定仍需 durable exit 0，不能仅凭输出中较早的 `passed` 字段。解释器退出不在该 Python 20 秒快照中，外层 30 秒监督单列。
