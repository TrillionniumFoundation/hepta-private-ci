# UTF-8 完成构造：实际性质测试通过

固定codec `1e6ede5207f0a41ab642e5d551460e025e1b5f97`（SHA256 628752ca394611eaa66ceaaf615e0a2ba61605734c5545368aead03af2353b36）和测试 `9e6da4f2881f4ff5c07818f574f7484851c77a1b`已逐字写入、正常回读并运行。

正常job `1a28d54fdf5-774e-7c84` succeeded/0，无超时或取消。32768个检查通过，覆盖30656条允许状态转移、18个Unicode/长度边界实例和257种首位置偏好；Python严格UTF-8解码作独立有效性核验。测试报告elapsed=0.21338400011882186秒，model_calls=0、rng_calls=0。stdout334B完整接收、stderr0；原60秒/256MiB/CPU100边界未改。

构造性不变量：开始时pending=0；每次允许的lead与continuation都能在63个payload槽内完成；EOS只在非空且完整Unicode scalar边界允许，末槽固定EOS。因而在实际调用前保有全head有限性检查时，生成的是1..63字节的非空有效UTF-8。ASCII控制字符及Unicode非字符仍可能出现；这是格式/结构完成，不保证语义或任务质量。

本组件保留原codec全部函数正文，只新增四个纯函数。此结果不覆盖尚在实现的合法菜单、horizon失败概率、oracle、四模态实际内容门或后继训练；旧四臂科学运行不修改。
