# 固定 eta=(1,1) 的两 law 共同策略 LP

本目录保存一次预先冻结的有限模型实验。结果是零共同改进，以及固定 hinge 问题的严格区间 `0 <= V11 < 305463/2^64`。它不是所有 eta 的不可能性证明，也没有修改或采用真实模型参数。完整结论与负面数值信息见 `RESULTS.zh.md`。

## 公开文件

`run.py` 是唯一科学入口；`common.py` 保存有界精确工件；`joint.py` 建立 U11/L11、核验对偶、构造一个 u32 policy 并做闭式根预算修复。`reference/legacy_probability.py` 是原已执行概率加载与 PMF 模块的精确字节副本，本入口只调用其加载、系数和概率函数，不调用旧 276 eta sweep。

`PROOF_ADDENDUM.zh.md` 补充已经发表的终端缺陷设计。`PROTOCOL.json`、`FREEZE.json` 固定源与次数；两份独立静审保留。`PUBLIC_RESULT.json` 是公开派生摘要，原科学 RESULT 的长度和完整哈希不变。`science_stdout.log` 保留 HiGHS 忽略微系数的警告。

## 复现合同

必须提供协议中 SHA 完全一致的三个私有输入：原 support archive、已保存 potential q1 archive、旧 primary 全 eta RESULT。不能用新 world、不同 checkpoint 或重新计算的近似概率替换。复现会构成新的科学尝试，需单独记录；本次只有 q1 一次执行。

使用协议中已固定的 Python / NumPy / SciPy / HiGHS 版本，无安装或版本搜索。以下命令中的目录均由复现者提供：

```bash
python3 -I SOURCE_DIR/run.py \
  --protocol SOURCE_DIR/PROTOCOL.json \
  --protocol-sha256 8991f44cfb987bc49c93eddacf30cf5b60d99e924cbc040b852d6ffa8688d1dd \
  --input-archive PRIVATE_INPUTS/SUPPORT_INPUT.private.zip \
  --potential-archive PRIVATE_INPUTS/POTENTIAL_Q1.private.zip \
  --inherited-result PRIVATE_INPUTS/inherited_primary_RESULT.json \
  --output NEW_EMPTY_RESULT_DIRECTORY
```

输出目录必须不存在。入口核实际源身份、输入完整身份与版本，设置单 CPU、CPU/wall/地址空间限制；两个 LP 各一次，没有自动重试。失败和部分输出保留。最终 policy 只是源图上的有理共同 Markov policy；根修复 lambda 不承诺 u32 实现，更不承诺原 159 权重或 live Runtime 接入。

先前数学设计可在同研究索引的 two-law potential / terminal-defect 材料中找到。后续全 eta 筛选属于独立只读分析，不并入本次冻结 source、计数或 RESULT。
