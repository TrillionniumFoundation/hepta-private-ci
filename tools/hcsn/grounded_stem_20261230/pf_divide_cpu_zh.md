# 新二元转移母体的实物执行

[分裂设计](pf_divide_zh.md)与 Node 重跑的 pf_divide.json 完全相同。最初运行 pf_divide_physical.py 时，原文件 DRAFT 常量为 65 个十六进制字符，多了开头一个 a。程序在校验时拒绝，未运行实验。保留原文件。新入口 [pf_divide_checked.py](pf_divide_checked.py) 先验证原入口和 hia_draft.py 两份实际源码，要求原错误常量只出现一次，随后仅在本进程内更正该字面量。新入口需同时使用两个源文件。

在 Linux CPU 重新物化两个宽 96 的两层母体和共 34 个分化版本。每个真实初始权重都由对应原小核展开。Python 3.12.3、NumPy 2.3.5，单线程 BLAS。详见[回执](pf_divide_cpu.json)。

- 同一状态上分别令输入为正和负，共比较 2992 次。最小实值间隔 0.29409，终止最大幅值 3.631×10⁻⁶ 以下。快核指定的 88 个有效输入另以 HIA 从实存数位和定点时钟核验，共 94776 步。慢核不重复同一个 HIA 子集。两种无效输入也按预期拒绝。
- 442 个旧输入对应的 28 维旧输出逐字节保留，但 θ 变化峰值分别为 0.28004 和 0.14300。跨旧核心传状态被拒，同一核心复用过期状态会提前停止。只对齐旧输出不够保证状态互换。
- 兄弟互改的最大演示范数 11.97654，两核各有一次 12 格局部更改，逐字节逆转。九步反例换角色后能写入，范数约 1.94856。新固定核心的范数约 82123，不能从增量预算中隐去重建成本。原 66 项预算与快核不可行性仍按[原问题](pf_minimum_cpu_zh.md)判定。新实体共 80548 个 F32 参数，与已交付的约 0.1B 主干分开。

```sh
sha256sum -c pf_divide_cpu.sha256
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
node pf_divide.cjs | cmp - pf_divide.json
python3 -IB pf_divide_checked.py "$CPU" --hia "$VM_ROOT"
```

回执含运行秒数。定位重复性时比较权重身份、数字、状态及输出，排除计时字段。
