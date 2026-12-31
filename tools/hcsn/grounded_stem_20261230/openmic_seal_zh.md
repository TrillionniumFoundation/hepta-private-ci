# 单类声学拒答读出，评分前封存

在 [5999115](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/59991155144646aa075332c23ccfe5370ec261cb) 固定方案后，Desktop Python 3.12.3、NumPy 2.3.5、SciPy 1.16.3 和 FFmpeg 6.1.1 通过合成单元检查，awb、kal16 的 probe 各两次字节一致，且两音色不同。单线程 BLAS。[实跑版本](openmic_runner.py)只替换原 openmic_eval 对 duet_eval 的导入。先校验原件，再按抽象语法树加载 decode、read_audio 两个原函数。显式注入所需库与 SHA-256 计算，避免加载用不到的多个图像评分器。分折、原型、阈值、HIA 和输出逻辑未变。

[收据](openmic_seal.json)锁定新预测、五份参考和各阈值，未读取新面板得分。共 761 次 V9 比较，26,635 步，包括 600 条真人录音、8 个旧词、5 个无效输入和 148 条新合成输入。按原加载器核对 26 个 VM 源的字节，执行实际载入其中 25 件。复验按[预注册说明](openmic_plan_zh.md)，评估入口替换为 openmic_runner.py。后续四种读出都用同一份旧的 5,980 条任务测试。仅 main 为主检验。
