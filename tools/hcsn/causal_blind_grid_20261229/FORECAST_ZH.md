# 八位前缀的第二次冻结

第一批设计位于 `6eb4b77a4b5feeb834eb85dbbedea8e9396d56a2`。本批不读取候选项目记录。它覆盖 256 个理论输入，每个输入均从冷状态独立推断。主体按 0.1B、0.5B、1B 分次在 CPU 运行，原生 HIA 递推分别核对 50,331,648、125,829,120、199,229,440 对状态，共 375,390,208 对。三档 PRED 成功概率分别落在约 [0.13035,0.86724]、[0.13831,0.86632]、[0.14127,0.86513]，没有需要夹紧的输出。四模式再核对 8,192 对状态。原生 HIA 处理 Q24 双读出 6,144 对和旧 guard 1,536 字。FP32 读出及矩阵运算由 CPU 完成。

`BODY.json` 存物理权重摘要和三份原始 256 路向量，`GRID.json` 给出每个 (size,cost,encoding) 对应的方法和列号。依次读取 BANK_00.hex 至 BANK_03.hex，每行是一个 256 × 4 字节的列，从零编号。共同列合并后有 78 列。由最早到最新的八个成功位构成二进制下标，最高位最早。每列按小端 binary32 或小端整数除以 2²⁴ 解码。always 和 never 仅比较费用，其余十四种预报均逐位冻结。六候选在两个成本、两种编码上的 6,144 项告警检查都与相应父模型一致，跨编码也未改变。未读任何新目标，不能根据这个一致性判定收益。

仅需 Python 3.10 或更高版本标准库，运行 `python3 -B verify_grid.py` 即可从三档原始 PRED 复算全部 43,008 个预报并对照每一位。它不重新展开稠密模型。程序入口 `from verify_grid import outputs`，访问 `outputs()[size,cost,encoding][method][index]`。每个返回值是可由二进制浮点精确表示的成功率。计分程序应检查冻结摘要并验证覆盖，再将样本索引映射到这些已提交值。

复现完整模型需相邻已有 causal_stem、causal_history、causal_guard、causal_risk、causal_risk_blend 的 20261229 目录和原 Hepta HIA 编译器，使用 Linux x86-64、GNU ld、Python 3.12、NumPy 2.3.5。设置 PYTHONPATH 指向 Hepta 根目录，限制 OpenBLAS、OMP、MKL 单线程。依次执行 `python3 -B physical.py` 和 `python3 -B forecast.py`，默认逐字节核对。空白复现实验副本才加 `--create`。其他 BLAS 或 CPU 可能使 FP32 结果发生舍入差异；不得用新数值替换已冻结列。
