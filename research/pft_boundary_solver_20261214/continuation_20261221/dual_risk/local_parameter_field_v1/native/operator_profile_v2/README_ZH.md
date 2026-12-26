# Operator profile v2：加载完成后启动事件观察

## 目的与范围

v1 唯一实际 run 的事件上限在模型导入阶段耗尽，科学输出同值但 profiling 失败。本版本保留其所有源码、日志和成本，仅修复观察边界。没有新候选、拟合、模型权重、科学函数、科学门或未见数据。

原 `actual_v1/run.py.main()` 仍只调用一次。绑定仍为科学提交 `fb041a61b1796128090b1babcad745d95bdfdc00`、科学 manifest `a1568e825cadb79e7324d4094e5864a430d26d24a6a25b55266cab365ca70dba`、旧 FIELD `14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c`。所有旧参考数组、完整词表 hash、面板/路径结果、计数与父状态仍须精确一致。

## 观察从何时开始

`load_boundary.py` 使用固定 CPython 3.12 的 `sys.monitoring`，仅对原 `runtime.load_model.__code__` 设置局部 `PY_START | PY_RETURN`。不设置全局 monitoring 事件，也不调用 `sys.setprofile` 观察加载内部。加载前后的两个 monotonic 时钟样本给出整个 loader 的边界耗时；该值包含边界开销，不能解释为纯导入、磁盘 IO 或纯模型创建成本。

原 loader 正常返回时，回调取得其原返回值，只注册 backbone/head 的代码对象和实例身份，然后启用原事件观察器。此时 loader 函数体已经结束；原 driver、原函数对象和模型 hook 都未替换。只观察当前 Python 线程，底层工作线程的时间只能包含在调用 wall 内。

新观察起点之前的两次 NPZ 保存（EVALUATION_INPUTS 与 THIRD64_INPUTS）不计入组件事件；故预定 `save_npz` 计数由 11 改为 9。科学文件仍是原来的 11 个 NPZ、130 个数组；这不是减少科学执行。其余 118 次 backbone、118 次 head、40 次 field 等计数保持原值。加载本身由单独的两次边界事件验收，不混入 warm 区间的函数统计。

工具只申请未占用的 3 或 4 号 monitoring slot；已有 profiler/slot 不覆盖。收尾先撤销自己设置的局部事件及 callback，再释放自己拥有的 slot；不重启其他工具的事件。加载异常不会触发正常返回，故不启动 observer，并保留原科学失败。discovery/观察器异常单独记录，禁止以科学同值替代计时完整性。

## 固定限额与成功含义

科学 deadline 120 秒、子进程 wall 150 秒、H 外层 600 秒、warm profile 5,000,000 事件上限全部保持。新任务使用独立明确身份，失败不自动重试或提高上限。源码必须先发布冻结；机械检查不构成实际运行授权。

只有原科学全部通过、所有等值检查通过、loader 边界恰好一次开始/一次正常返回且完全释放、observer 完整、所有预定 warm 计数一致，`all_checks_passed` 才为 true。Python profile 的 return 事件仍可能来自异常展开；科学成功由原结果单独判断。

inclusive 区间有包含关系，不能相加当总成本。self 只扣除被本工具测量的子区间，仍含 Python 调度和其他未拆工作。callback 时间不能代表完整干扰，禁止以减法估算未观测运行速度。本轮是旧轨迹的组件定位，不是新独立质量验收、HIA 部署或训练加速测量。

## 必要机制检查

`python -B -m unittest -v test_observer test_load_boundary` 在原固定 Python 环境运行。原四项覆盖对象过滤、真实四元素 F32 Tensor.numpy/copy 的 C 事件配对、事件上限失败与既有 profiler；新增五项覆盖加载中 1000 次嵌套调用不被观察、加载异常、discovery 异常、slot 占用和激活后的原事件上限。没有模型权重、tokenizer、corpus 或科学面板调用。

Python 官方接口依据：[3.12 sys.monitoring 文档](https://docs.python.org/3.12/library/sys.monitoring.html)。该接口将 PY_START/PY_RETURN 列为局部事件，PY_UNWIND 属其他事件；本工具不为捕捉异常而启用全局 unwind。文档还明确 free_tool_id 本身不会撤销事件或 callback，因此这里显式清理。
