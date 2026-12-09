# 正式 Colab 中的 CPython 3.13.18 事件及原件收集

在 HeptaRuntime 的 sunfo CPU 上，一次零模型诊断记录了八个固定情形、十组函数与情形、41 个事件。独立读取正式收集器交付的两个原件后逐组比较，完整事件顺序和事件值类型全部符合事先冻结的要求。诊断进程用时 0.017230 秒、CPU 时间 0.017213 秒。正式资源释放回执时间为 2026-12-09 00:50:32 UTC。

普通返回 42 与普通返回 None 均产生 PY_RETURN。捕获 ValueError 后返回 42 的函数也产生 PY_RETURN。异常从底层函数传播到上层捕获时，底层记录 PY_UNWIND，上层记录 EXCEPTION_HANDLED 后正常返回，两处使用同一异常实例。重新抛出的异常和自然耗尽的生成器均保存完整原始记录。生成器经过一次 yield 后 close() 的实际顺序是 PY_START、PY_YIELD、PY_THROW、RAISE、EXCEPTION_HANDLED、RERAISE、PY_UNWIND。空异常允许集得到拒绝，未知事件和错误的外部版本分别得到 UNKNOWN_FAIL_CLOSED。

正式目标版本从以前公开提交的真实运行结果读出。收集端核对 Git blob，然后读取独立来源的 environment.python，逐字验证 3.13.18 的版本、构建时间和编译器，另核 CPython、正式解释器路径与 release tuple。该记录提供运行时报告的身份约束，缺少不可伪造的解释器镜像证明。十组完整序列的先验依据是离线 CPython 3.14.4 的已观察结果。早先 CPython 3.12.3 的同一研究因关闭生成器后缺终结事件而失败，原状态保留。正式目标出现任何未解释序列也会失败。[前一运行的固定版本记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1aea7317af7a4ce6b69422fabc5758b6e18f5a23/qualification/cell_diag_optimizer_transition_20261208/RESULTS.json)

正式请求为 hepta-hmm-runtime-trace-043f-20261209-colab-v3，适配器作业 a722e30d-21f7-4c20-85bb-312e008ba86b。活动资源检查排除了已有实例的 qiqian。sunfo 在正式计划时认证就绪、CPU 可用且活跃数为零。请求固定账号与其身份摘要，关闭自动轮换。请求只运行一次，状态为 COLLECTED。数据与读取结果如下。

| 归档件 | 字节 | SHA-256 |
|---|---:|---|
| originals/trace-control.json | 901 | e597ba8da72895f9f2aebaf056cd443b2d501ad75689915027bc10c9c7d6d7ca |
| originals/trace-events.json | 15118 | b2f565f5c8f057a6236839b8cfa1bd1a7e188537b2d8aa2451c0d0cb0a61d8db |
| RAW_READONLY_REVIEW.json | 3947 | 6a2f3e0fc4d15ed8dbb126623958c92c2ea31df9eb165629e2eef8425791536e |

readback.py 从原件重新分组事件，核正式回执与来源摘要，得到 0 个未匹配序列、0 个未终结组。读回时没有再次调用被测函数。第一次准备读回文件时，将正式 plan 回执与已冻结 PLAN.json 选作同一保存名。排他创建在写入前报错；保存首次 stderr 后将回执另存 PLAN_ROUTER.json，原冻结件与单次 Colab 执行保持原值。

这次运行关闭了这十种情形在该 CPython 版本上的可观测性，以及 901 B 和 15118 B 两个原件的正式交付。旧 HMM 聚合门的真实异常函数仍未知，原训练归档的学习效果仍未知。分片大包的服务端交付另需独立诊断。下一轮 HMM 的标签先后顺序、紧凑摘要、异常保留及研究进入条件见 HMM_NEXT_PROTOCOL.zh-CN.md。该协议没有启动训练。[原 HMM 冻结失败记录](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8235)
