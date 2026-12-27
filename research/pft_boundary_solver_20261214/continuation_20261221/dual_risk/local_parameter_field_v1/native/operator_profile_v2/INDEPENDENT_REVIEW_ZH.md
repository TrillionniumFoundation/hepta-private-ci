# 仅加载边界启用的 profile v2：独立静态审阅

绑定 SOURCE_MANIFEST 138dffc82f83d60fe10b263a0fb398d4225635a139b21f8e13306dc554fa37c4，load_boundary.py f62c118c0e737989378a1c7bd0bf2ea27bbd3c3155f46dcfa6249aec83f06853，worker.py a30a13cb84ce18de12469f5c2095408fefdc687c7ec3f4115a5828225252b6f7。只读源码、协议及5项新增机制测试源码，没有重跑9项检查或模型。结论：未发现阻止冻结的具体问题。

Python官方3.12文档确认：PY_START/PY_RETURN可按code object局部启用，正常返回与异常PY_UNWIND不同；free_tool_id本身不会移除事件或callback，须先清理。代码的回调签名、边界选择及清理顺序与这些API条件一致。[官方说明](https://docs.python.org/3.12/library/sys.monitoring.html)

- 仅对原load_model代码启用两个局部事件，global mask为零。加载内没有sys.setprofile；正常返回后先discovery，再启动原Observer。失败展开不激活，正常返回数据不被替换。
- 首次返回后禁用局部事件，并将observer.load_code清空，避免随后profile return重复discovery或制造缺失start的统计。
- 只占用空闲3/4 slot；已有profiler、已用slot、残留活跃事件或callback会拒绝。关闭时核对owner，移除自身局部事件和callback后free；不覆盖改归其他owner的slot。
- worker在finally停止观测和关闭边界，load正常返回/slot释放/profile完整分别验收。边界时间含边界成本，不拆分导入内部，也不当作无观测基准时间。
- observer.py保持v1原字节，run.py唯一变化是监督回执schema v1→v2。原科学函数、模型hook、候选、数据、门、11个NPZ和完整词表hash对照不变。观察范围前两次save_npz仍执行但不计入profile，故profile预期9而科学总数11。
- 原5M事件上限及120/150/600秒限额不变。profile失败仍是失败；不能用科学等价代替观测通过。
- 新测试覆盖加载内零全局profile、异常加载、discovery错误、已占slot及激活后事件耗尽；本审阅未执行它们。既有v1失败与全部原始产物保留。

本版本改变的是观察开始范围，仍是一次新冻结旧轨迹重放；没有新增holdout或训练性能保证。
