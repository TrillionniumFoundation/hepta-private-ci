# 完整输入 bank：源码接合状态

本目录保存已审阅的完整 binary64 输入 bank 与原48 tensor恢复器。frozen_input_bank.py 保持全部输入字节与有序 raw32 token；input_bank_restore.py 只恢复原始 checkpoint 的完整原值，不构造缺失模型或用目标均值替代输入。

完整原稿包 5b87a8e247b79954509a592455fda64b2e3782a1（411037 B，SHA256 22ebb2709563744e1ba33feb377126ddcde9e10f4ecd0d38d88c8810129a764c）及独审/窄修订另行保留。现行 stream 的 Q2 修订使用初始化合同解释历史费用；Q1 资格脚本保存 caller-owned 实际原字。完整实际运行结果尚未产生。

bank、完整 stream V2、恢复器、12项储存资格源码与 Q1/Q2 修订已经接合；一次性实际资格另按冻结执行合同运行。本目录保存的源码审阅状态为 SOURCE_ONLY，不记录测试 PASS。

输入完整留存、神经状态充分性、实际 decoder 质量及全局 NDU 策略最优性是不同验收对象。旧 checkpoint 的恢复只证明值来源；改用 raw32 新推进过程之后，模型质量和费用需重新实测。旧两步 joint 目标及其未知 provider 请求没有重派。

当前原本地 bank12 请求 ndu-input-bank-stdlib12-282018-local-v2-once 未启动；HeptaRuntime 的独立 Colab 资格正在按正常现行资源合同准备。实际数据、权重和终态不填预期值。
