# Operator profile v2：独立结果与计时复核

仅读ROG保存的三个回执、实际科学JSON的计数/状态及analysis_v1报告，82项身份、计数和计时算术检查全过。没有重新运行模型、优化或打开NPZ数组。本审阅核对130项数组等值的冻结worker回执及12个未变化档案的SHA记录，不冒称独立重读了数组。

冻结提交3184be8ea62530d2714ddc7ae15d2073c1a740b5。监督与worker各一次启动、exit0、无重试/超时；科学和profile都完成。15类starts/returns匹配且C异常为零：

| 类别 | 各自次数 |
|---|---:|
| observation、backbone_forward、head_forward | 118 |
| F32 Tensor.numpy、F32 ndarray.copy | 236 |
| field_timer_envelope、field_apply、field_coordinates | 40 |
| save_observation、panel_metrics、compact_actual | 8 |
| parent_statistics | 9 |
| path_metrics | 2 |
| save_npz（加载后观察范围） | 9 |
| write_result_json | 2 |

实际模型为403行、53168输入tokens；field为40次、370行。全部11个科学NPZ仍存在，加载前两次保存不属于v2观察范围，故观察save计数9不应改成11。130数组回执及28项结果投影全部同值。父/骨干状态前后相同。

加载边界仅2个callback、1次正常返回；激活前observer事件0，slot已释放。随后3442909事件低于不变的5000000上限，开放Python/C调用均为0，profile恢复为空。

## 不重叠账目

每类inclusive=self+已测children都在整数纳秒上成立。observation的children精确等于backbone、head及两类F32转换/复制之和；field三层self合计精确等于16484437ns。15类self总和为3962062044ns，加加载边界2014650620ns后为5.976712664秒。worker6.443268519秒剩余0.466555855秒；analysis_v1的全部6个聚合组及5个observation百分比均独立复算一致。

inclusive总和7664752583ns存在嵌套，不能当总耗时。8次save_observation的children也不能等同于全部9次parent_statistics/9次save_npz；报告使用self聚合的做法正确。未保存逐call时间线，具体每次嵌套的重建依赖已审阅Observer栈语义，而不由聚合数字单独证明。

callback自测1.390010659秒与被测范围/剩余部分重叠，也不涵盖全部观测开销，不能再加到分解中或从wall扣掉来得到自然基线。科学wall采样早于最后JSON写入，报告使用覆盖这些工作及结果对照的worker wall作为总容器是合适的。supervisor-worker差也不能直接称为网络时延。

旧未观测轨迹的field占比与条件Amdahl上界1.0029720927790753已复算一致，但前提是其余成本完全不变；它不是实测加速，不外推新模型、batch或类别。受观测的backbone/head比例不保证自然运行时比例相同。

输入PROFILE SHA c101849748f9b23f624de1491c847ff8a53b9797236d162c007a4970c4e92d77；WORKER_RESULTS SHA324c735541866481cb80c3187cbcabe9d1faacedfaf3a348e880c49e1b13d7e5；监督RESULTS SHA3d047639c8006607c3c32583378aa87cf7e64f001eb2d8b3dcaba7a0fa035023。报告SHA7c1a813d6c4c909b1b4c808c2f683cb4e8172af3063968621a1fcec669dffd7b及数值分析SHA86bb1d955d2e09794f5c46e3d18ac0ee2011ec471afffa90bbfb60b66d706880均绑定于INDEPENDENT_RESULT_CHECKS.json。

这次闭合的是固定旧轨迹的完整观测与账目一致性。v1事件预算失败仍保留；v2没有增加holdout、拟合、HIA部署或去中心化训练收益证据。
