# 保存输出的精确重建组合

本目录固定读取同一次真实 context_ndu 单步训练的 12 件保存 Tensor 和 8 件公开输入，重建每个样本的新旧输出质量与二次曲率。只在 validation 选择共同混合权重，先持久化决定，再评价 test 的固定权重。

生产路径含 7 个模块。output_mixture_optimizer.py 是已验证 V3 原字副本；来源、限定和历史见相邻 output_mixture_optimizer_r399。复制用于冻结原生执行的完整源码闭包。

Tensor 读取使用固定 Torch 2.9.1+cpu、NumPy 2.3.5、weights_only=True，仅接受已经绑定的原 CPU 保存 Tensor。逐字重建 binary64 对应精确有理数；原机器 continuation 与精确重建量的差另行保存。图像与语音是两组任务，当前没有共同语义配对证据。

原始 stdlib 资格包含 31 个案例、23 个检查，其中 18 次返回和 13 次预期拒绝，尚不等于实际 Tensor 提取。其源码与完整原结果保留在 SOURCE_AND_STDLIB_ACTUAL.original.json。实际 Tensor 提取结果另行提交。

owner/BIND_SAVED_INPUTS.py 只把指定原件复制到新私有目录；SAVED_OUTPUT_WORKER.py 在固定资源范围内读取、计算并保存；RUN_ONCE.py 只管理一个本地子进程，不执行远程重试。源文件与原输入前后完整身份均进入实际记录。

Root 已全文读审 7 个生产模块和 3 个 owner 模块。本次新增执行被限定为保存数据后处理：0 神经模型恢复、0 forward/backward、0 训练重放。生成质量、浮点输出混合误差与真实额外部署费用分别报告。
