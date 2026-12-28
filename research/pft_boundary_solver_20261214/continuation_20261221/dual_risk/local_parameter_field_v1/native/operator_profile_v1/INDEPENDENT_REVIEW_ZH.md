# 算子观测包装的独立静态审阅

结论：当前源码在限定的旧轨迹重放任务中未见阻止冻结的具体控制、预算或身份绑定错误。本次只读源码/协议/清单，没有运行机制测试、模型或新轨迹。实际是否成功须由冻结重放的原科学回执和字节对照判定。

绑定清单 861b372477af0a1dfa73e5c7e22dfeb11b06127486da9e1d8772303cea6a30c3；observer.py 为 70588f04bf758f592b5dc3b99977d630056b47a95a956d709faa543a4622d8f6，worker.py 为 be971aea71c537354fd4dd5fecea96b84f09a6b737d6f40f013019f466120066，run.py 为 19a597a026ce7df0c085b3a51397313f6c2c90c9607efff179078687f0c5c93c，PROTOCOL.json 为 c18982742a97d3c771f7f94d2dfb16785d17d7dfb47194647d220eb4b87ebf82。

## 核对要点

- sys.setprofile 仅观测当前 Python 线程，按 code object 和目标 module 的 self 匹配；科学导入路径另外绑定。没有替换科学函数、模型 hook 或 forward 路由。
- C_call 与 C_return/C_exception 使用调用 frame 的 LIFO 配对，未选中调用也保留栈占位；不再依赖临时 bound-method 的 id。回调内部不被自身 profile，避免 classify/register 污染配对。
- Python return 可能是异常展开，不被当作成功次数；C 异常另计。超事件预算、配对异常、未闭合调用或 profiler 身份变化会使观测失败，原科学成功由原程序回执另判。
- inclusive 时间重叠；self 仅扣已观测子调用。callback 自测不是全部开销，不能相减获得无观测延迟。复制、路由和未拆分 residual 不冒称纯训练计算。
- 一次原 driver.main；120 秒科学预算、150 秒子进程监督和外部 600 秒上限分层，无科学重试。超时只终止自有进程组，保留已有输出；未写出的内存 profile 不可补造。
- 原 11 个 NPZ 的键、shape、dtype、数组原字节逐项比较；结果投影保留完整词表 hashes、指标、真实生成轨迹、计数、路由与父状态。忽略的是容器 ZIP 头等存储元数据，不是科学数组。
- finally 尝试恢复 profile，并写 WORKER_RESULTS/PROFILE；原始与脱敏异常分别留存。底层写盘失败仍可能阻止最终 JSON，外部 missing/parse/timeout 必须继续按不完整处理。
- 六面板及生成轨迹均已曝光，此次仅评估旧轨迹成本和语义保持，不新增 holdout 证据，不构成 HIA 部署或训练加速结论。

首次 C 临时对象 id 配对失败应保留；后续限定修复不能改写旧版本结果。本审阅未改变冻结源或协议。
