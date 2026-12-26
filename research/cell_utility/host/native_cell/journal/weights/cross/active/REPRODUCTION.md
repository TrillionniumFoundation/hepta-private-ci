# 第二台机器独立编译和执行 40,740 次服务

按[原先固定的构建、教学与面板命令](README.md)复验，使用 rustc 1.96.0、Python 3.12.16、NumPy 2.3.5、openai-agents 0.28.0，进程内禁止外部访问。独立编译 active.rs，调用已构建的本地 Cell 和日志程序。先跑六项单测，含一次原生 SDK 教学和消费。再完整执行 5、6 维及七条计分路线。

[首轮](results.json)为 477.426 秒，[复验](reproduction.json)为 1755.645 秒。相同构造，机器和并发负载不同。逐字段比较结构、最少教学、费用、终态服务和通信计数，139 个纳秒字段不同，其他值相同。在六维七问下 4,920 次评分错 9 次，八问允许的完全识别树错 0 次。复跑不增加独立的任务分布。它只复验这里已经锁定的四种教学政策，后续[新费用树](delivery/README.md)的结果另计。

~~~sh
python -B -m unittest host.native_cell.journal.weights.cross.active.test_reproduction
~~~
