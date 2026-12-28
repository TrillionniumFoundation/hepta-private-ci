# 保存系数对照的独立只读复核

原始RESULTS为5d6a8c28ee4bc0cb8f3fd279fd9f520451708504528080bf788aae72b10204af；公版PUBLIC_RESULTS为b0b8da013662c2d9fcd636b3d477aa47c449e315e1743d484accae77f0c08a2d。独立结构比较确认仅删除两个threadpool filepath字段，数字、门、系数和失败均未改变。

独立源码读取保存q/s/alpha及四组b，不导入求解器或评估helper。原件与公开投影分别只读复核；公版INDEPENDENT_REPLAY.json的all_checks_passed=true，SHA bacf6647006ec4a2f9ebaaa20c2630f9a59157d637efd045c2e7d6942950f839。没有新增求解、模型、新面板或候选变更，原文件/输入字节未变。

d=sqrt(q)，F=sum softplus(s−db)，E=||b||²/2，g=b−lambda*d*sigmoid(s−db)。lambda≥0时拉格朗日函数至少1强凸，故E+lambda(F−alpha)−||g||²/2是实数理论的弱对偶下界。保存值按普通F64复算，未进行区间误差包围。

四组loss、能量、下界、gap、驻点和路径概率与保存报告差最大0；质量门与严格F64门一致。Newton/monotone严格可行；历史两组SLSQP约2.58e−14的正loss超差仍保留，不能把容差门通过改成严格可行。

Newton相对浮点gap为5.947352851679085e−7；monotone保存gap为0。后者是浮点相减结果，不是实数精确最优证明。25.4640与28.6073毫秒只是一次固定顺序、不同达到精度的观察，不给统计加速结论。历史SLSQP属于跨运行背景；212次低维autograd也不是全模型BP比较。

7项计数一致性关系核对通过，包括33×向量评估数、lambda分解与原80×80二分计数；它不是新采集的执行轨迹。公版重放源码为上一级independent_replay.py，--root指向local_parameter_field_v1，--output使用新JSON路径；不需要私有主机路径。结论需读取all_checks_passed及各门。
