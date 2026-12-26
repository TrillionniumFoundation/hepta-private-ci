# 复算研究快照

[固定版本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c1b5f2b1267f9aaa0e62246dbcca70f3fcf55fda/tools/hcsn/paired_renewal_20261225/active) · [691 项清单](evidence_cold.sha256) · [上级 105 项](../MANIFEST.sha256) · [复核程序](verify_cold.py)

在本目录运行。基础核对只用标准库，完整复算使用[上级环境](../REPRODUCE.md)，另有 tokenizers 0.22.1。预期 Linux x86-64 和 Python 3.12.16，NumPy 2.3.5，PyTorch 2.10.0+cpu。不要开启 Python 优化标记。

~~~sh
python3 verify_cold.py
python3 verify_cold.py --replay --negative
~~~

第一行逐件比对两份清单和文件摘要，检查当前快照的 Python 语法及 JSON 可读性。清单覆盖固定版本中本目录除 README.md 外的全部文件，后续新增文件不自动进入这份历史快照。第二行复制到临时目录，运行 36 个结果与汇总程序。九个历史程序会写文件，复算前只从临时副本移走对应的旧输出。35 个汇总要求程序生成的结果逐字节相同。另一个期权实验按原有格式恢复两段中断记录并核对全部数值及表摘要。最后人为改动四份临时数据，包含模型来源、预测摘要、命中数和是否收敛。实测 36 个程序通过，4 个负例均在预期位置被拒绝。

旧期权表在当前 Intel CPU 默认模式下，三张表分别有 84、56、89 个浮点系数与原环境兼容模式不同，最大绝对差 $2.274\times10^{-13}$。可在独立进程设置 MKL_CBWR=COMPATIBLE，配合 AVX2 或 AVX512 的 PyTorch 内核复算。程序只为这一个子进程设置该模式。四张表摘要、65,538 点检查、20 次训练的分批诊断和两段前缀证据都保持原有校验。不能复现完全一致的环境时保留失败并单独追查。

这次验证可发现记录与源不匹配、部分重算失配及数据损坏。没有重新训练全部模型、重放所有外部 GPU 请求或再次运行每个历史分支。训练数据、源权重和设备要求见各主题。旧研究结论允许被后来的试验推翻，复算通过只表示对应证据一致。
