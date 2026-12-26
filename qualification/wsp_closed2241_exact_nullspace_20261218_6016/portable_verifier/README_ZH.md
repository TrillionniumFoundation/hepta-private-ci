# 从完整归档独立复核固定标签的不可能性

本工具只读取保存的输入和有理数见证，使用 Python 标准库精确复核。它不运行归档内任何源码，不调用求解器、Actor、DP 或模型。独立解码器使用 `struct` 和 `float.as_integer_ratio()`，与原求解程序不同。与 root 已运行的独立复核相比，数学循环和七个解析/算术辅助函数完全相同；唯一功能变化是从显式指定的完整 ZIP 读取原件，不再依赖研究机的绝对路径。

## 输入

完整文件：`Hepta_Closed2241_Exact_Nullspace_Complete_Evidence_20261218.private.zip`，1,713,055 字节，SHA256 `8d0b39ff96085c231551791bdf4e79c4c8bea6eea4a39a25d727836105d9350c`。

[Hepta_Closed2241_Exact_Nullspace_Complete_Evidence_20261218.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-d8052fedd08c8191bd5a8935a637699a_8da960a3c0b48191a74898256d846263&account_id=personal)

## 使用

在 Linux、Python 3.11 或以上环境运行，无第三方依赖：

```bash
python3 -I -B verify_saved_proof.py --archive /absolute/path/Hepta_Closed2241_Exact_Nullspace_Complete_Evidence_20261218.private.zip
```

输出为 JSON。程序设 CPU 10 秒、地址空间 256 MiB 的上限，不解压文件到磁盘。输出中的时间和 RSS 是本次复核成本，不是原求解成本。

## 检查的结论

50 个乘子严格为正；原 49 维未缩放矩阵的加权和精确为零；理想固定终端 RHS 与原 R4 必要外域 RHS 的加权和都严格为正。由此，旧固定标签、固定隐藏表示、固定终端分数下，任意半径的理想实数 WAIT 线性头均不能实现这些标签。实际 F32 的结论仍限于原 R4 预算，因为浮点误差外域依赖这个预算。

该工具不重新求秩；这个矛盾推理只需要上述三个代数事实，不需要接受求解器的秩报告。新 2,272 行版本改变了三个根标签并增加了 31 行，不受旧标签定理直接判定；这里也没有证明新问题不可行。
