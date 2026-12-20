# 原生时序 PRED → 持久 owner 原记录离线复核

## 结论与范围

**PASS，限于保存下来的原功能夹具。** 本次没有加载 HIA 动态库、没有调用生产组件、没有重新生成输入、没有运行原生实验，也没有改动冻结源码或原证据。复核代码只使用 Python 标准库，以 `Fraction` 解二维后向 Euler 线性方程，再独立执行 Q24 最近舍入（半值向正无穷）。

被复核材料是 `native_population/retained-v1`。它原本就是先前单元夹具的持久化补充运行，不能计作新的独立质量样本。复核者曾实现底层 HIA 算子，因此本报告应称为独立参考实现的离线检查；不应称为无关联第三方认证。root 编写的 owner 接入与持久 harness 均未被本复核修改。

## 已核实内容

- 外部固定的源码 manifest SHA-256 为 `5b976945d1ca656dc32233ed654406ff699c2cf54b22905136465318f55bf22f`。原冻结树和结果目录保留的 manifest 字节完全相同；94 个固定源码文件与清单逐一相符。
- 结果清单中的 14 个文件逐一匹配。子进程命令实际指定的库文件匹配 `d3147671163fc34e17f01646d11fc86b1c4702577c0654951e647fa52ef5d9e3`。开始和结束各复核一次来源及材料 pin，原结果目录全部文件字节未变。
- 两个请求分别从 `1000` 和 `9000000` 微秒开始，保留不同的 boot identity。两者的输入都在各自起点后 `500000`、`1500000` 微秒可用。因此第一次绝对 Q8 tick 为 128，第二次为 384，实际第二步差值为 256。独立计算直接从绝对时间得到 tick，未累加逐段舍入结果。
- 四次实际转移、每次两个二维状态，合计 **16 个坐标**，全部与 Fraction 参考逐整数相等。Q24 浮点读出、缺失掩码、可用时间、游标、绝对 tick 与 step tick 也相符；每个输出均满足状态球约束。
- 前后 SQLite 均以 `mode=ro&immutable=1` 打开，`integrity_check` 通过。六张被导出的表与相应 JSON 完全相等，最终数据库与 child 退出后保存的副本逐字节相同。
- 两条请求快照的规范序列化、session digest、request fingerprint、七成员 partition/identity、source population version vector，均与真实数据库行一致。每个真实转移的状态 digest、identity、epoch、sequence、预算扣除、原 intent payload/receipt 和唯一 settled attempt 对应一致。
- 21 个 cell 行中仅两个请求的 PRED 行发生变化，其他 19 行不变；session 表、成员表及 history 在冷续接前后不变。原生调用计数是父进程 2 次、冷进程 2 次；两进程 PID 不同，子进程退出码为 0，保存的 stdout 与冷结果 JSON 相同。

两请求的最终 Q24 状态相同：

```text
[[-202518, 2377269], [3848891, 3651512]]
```

相同状态来自相同的相对时间和输入；不同绝对起点、run identity 与 boot identity 仍由各自持久绑定保留。

## 重放证据的精确边界

原 harness 共执行四次 exact replay。两次首次输入的冷重放保存了完整回执，本复核与父进程原回执逐字段比较，相等。另两次对新输入的立即重试没有单独保存回执字节；其相等性由已固定且成功执行的 harness 断言支持。后者同时检查原生调用只增加一次，数据库也只有四个新 intent/attempt。因此不能写成“四条原始重放回执均已由离线脚本直接比较”。

这些记录证明固定参数 PRED 状态能经现有 Python `CellOwner` / `PopulationSessions` 接入并冷恢复，并支持本夹具上的回执复用。它们不证明一般学习、跨机器分布式事务、七类细胞协同收益或 RSI。

## 复核运行与文件

`owner-retained-review-v1` 是首轮检查，PASS。随后只扩充复核脚本，增加快照到数据库 session/member 行的对应及结束时来源复查；`owner-retained-review-v2` 也 PASS。两版快照和结果均保留，没有失败记录、重跑 native 或增加独立样本。最终可复核结果为 `owner-retained-review-v2/REVIEW_RESULT.json`，脚本快照及完整参数见同目录 `review_owner_records.py` 与 `REVIEW_INPUT.json`。

复现时须给 `--output` 一个尚不存在的新目录：

```sh
python -B continuation_20261220/hia_temporal_independent_review/review_owner_records.py \
  --source-root /workspace/scratch/1d6dbe589671/continuation_20261220/native_population/source_frozen_v1 \
  --evidence /workspace/scratch/1d6dbe589671/continuation_20261220/native_population/retained-v1 \
  --manifest-sha 5b976945d1ca656dc32233ed654406ff699c2cf54b22905136465318f55bf22f \
  --output /absolute/path/to/new-review-directory
```
