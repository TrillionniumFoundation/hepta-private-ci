# 固定 P3 77 维二次读出的有限精度消费者

状态：候选实现已写，资格尚未执行；结果由独立的运行目录保存。本目录不会修改旧 P3/P4 冻结包或原 Stem。

## 解决范围

P3 的 77 维向量是同一组 639 条约束上的代数可行点：目标 episode 0、原 637 条正确终点、COLD 终点。它尚不构成消费者、FP32 保持或未见数据增益。P4 的联合事件保持 QP 是已记录的数值拒绝，不能作为本候选通过证据。

本候选保留原 P3 verified_vector、全部 77 个坐标、原始标签、行顺序和阈值。没有优化、再缩放、重训或删项。定义为 11 个无符号特征，随后按 i<=j 字典序排列 66 个二次乘积；标签只在资格检验时相乘。

## 两种表示与实际接口

- single_word：每个系数和输入坐标各一个 binary32，乘积及逐项累加均为 binary32。
- two_word：每个源 F64 数分成 hi=RN32(x)、lo=RN32(x-hi) 两个 binary32。入口差值计算显式使用 F64；原生 C 读出内部仅用 binary32，最后输出一个 binary32。77 个系数共 154 个字、616 字节。
- 原 Stem 的 F32 参数、F64 状态与特征生产器保持原样。这不是整个核心的 FP32 移植，也不是单字 FP32 参数资格。
- QuadraticStem 调用原 Stem.step，返回其原 next_state 和 features；仅将 PRED 8/9、CTRL 12/13、ACT 20/21 替换为 (-score/2,+score/2)。其余 22 个输出通道逐事件保持。读出不反馈到原状态更新。
- 新消费者有独立身份；原 checkpoint 的 schema、runtime、payload 和 core 检查全部保留。

输入域为每批 1–50000 行、11 维 F64、有限值且绝对值不超过 16；冻结系数高字绝对值不超过 2^20。C 入口在写输出前检查全批。编译关闭 fast-math 和 FMA contraction，并检查 binary32、最近舍入和次正规数算术。

## 运行

使用 Linux x86_64、小端、NumPy 2.3.5、SciPy 1.17.0 和 C11 编译器。生产器的原 runtime guard 决定能否加载；不能改 guard 来使执行通过。

    python -m pip install -r tools/hcsn/quadratic_readout_fp32_20270101/requirements.txt
    python tools/hcsn/quadratic_readout_fp32_20270101/qualify.py --output /tmp/q77-result --replay full

输出目录必须尚不存在。none 只做冻结特征资格；cold 另做 65 步原 COLD；full 做 768×65+COLD65=49,985 步。执行优先 Colab/Kaggle；HeptaRuntime 阻塞时，由根任务授权的 GitHub Actions 承接。没有定时任务。

## 资格与证据

[PROTOCOL.json](PROTOCOL.json) 冻结各门。SOURCE_BINDING.json 绑定每个源码及输入的 Git blob；UPSTREAM_SOURCES.json 记录固定仓库、commit、路径、字节数和 SHA256。原文位于 frozen_source，原始数据位于 frozen_inputs。

1. 原 639 行逐行严格 signed_score >= 原始 b；目标 b=.020001，其余 b=.0001。另独立报告目标 >=.02、旧 637 条符号和 COLD 符号。
2. Fraction 独立求值原始 F64 数所定义的精确多项式。每一行均要求输出误差不超过该行原精确余量的四分之一，使用有理数比较。
3. 标准库 struct 软件 binary32 独立复现舍入序列；639 行、两种表示的最终位必须与 C 一致。
4. 单独诊断单字系数和单字输入的精确实数误差。某种直接舍入失败不能证明所有可能 FP32 多项式都不可行。
5. COLD 65 行及其他 767×65 行的原实际 PRED margin RMSE 各自检验 <=.01；目标非终点 64 行仅另报。事件保持失败不能由终点通过抵消。
6. full 使用原 generator 与顺序恢复固定输入，完整 NPZ 必须匹配原 SHA256，才允许 replay。全部 49,985 行特征逐字节对旧导出；49,984 行实际父 teacher 对旧存档，目标另核 native margin；每个新读出对冻结特征读出。
7. 保留全部新输出、原输出和返回状态数组。记录 step 尝试、原 step 成功返回和已保存消费者 receipt 三种计数。没有旧全状态存档的逐位比对声明。
8. 所有失败及部分输出保留；真正实现缺陷的修复必须形成另一份明确版本。不得改输入、阈值、源参数或原运行门消除失败。

FINITE_INPUT_RESULT.json 和 PRECISION_ROWS.json 属于有限输入数值资格；REPLAY_RESULT.json 才给实际 producer 执行资格。RESULT.json 合并它们，但事件保持、单字表示、未见数据、设备/HIA 和 live adoption 仍分别判断。所有面板均已暴露，不宣称独立 heldout 增益、全域误差界或全能力提升。
