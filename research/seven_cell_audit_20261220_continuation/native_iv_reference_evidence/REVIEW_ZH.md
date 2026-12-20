# IV-W 独立参考资格的离线复核

**结论：PASS_SAVED_REFERENCE_OFFLINE_REVIEW。** 本次只读取已经封存的原始 before/after 字节，没有重新调用参考 ABI、fixture factory 或 native，也没有生成训练或确认样本。

root 发布的八源提交为 `8caf979bc2d2536c48f87a32bf301b384942126c`，封存源 pin 为 `74bf4592316b52f991762e171d849f64587375764ef3653dfea27c4213829a80`；实际 host reference 的 RESULT pin 为 `10f21009ae73ff935e842aabf6205fd28c653e3c88af17bc765876c685f226e5`。

离线复核源码另存并在执行前固定，清单 SHA 为 `62a12020e3075c3af126a6a21732c54f7bbee5ba8054e1ed8b4d96366aa29a5e`。它不导入原参考/原生实现，直接从 trace 解码行，将 Q24 状态、Q8 时间、Q12 drive/instrument 转成物理单位的 Fraction，累加 2×2 矩条件，再用 Cramer 法解方程。输出通过直接 floor(x+1/2) 和坐标投影复算，与生产参考的整数阈值搜索分离。

## 实际核对的记录

| 项目 | 已封存执行 | 离线复核 |
|---|---:|---:|
| 原始 ABI frame | 58 | 58 组原始 before/after |
| 数值 candidate | 18 | 18 |
| HOLD | 6 | 6，所有 payload 不变 |
| 拒绝 | 34 | 34，独立检查违规字段及零写入 |
| 合法输入行 | 3,091 | 3,091 次附加 Fraction 行复算 |
| candidate fold 行 | 2,575 | 与原执行账本一致 |
| 参考校验访问行 | 3,622 | 含非法 frame 已访问前缀 |
| 比值/盒检查 | 44 | 44 |
| 整数阈值比较 | 774 | 按保存比值与固定搜索日程核算 |
| 新 native 调用 | 0 | 0 |

24 个合法案例的全部 A/B/C/E/Q/D/Nλ/Nω、格点系数、未投影有理数值及所有 240 字节输出均一致。24 个源/结果/工件文件在复核前后哈希一致，外部 RESULT 和 source manifest pins 也一致。原运行是一次独立 Python 过程，外层 exit=0；没有把后续离线复算计为原执行或新增统计证据。

## 宽度、抵消与边界

固定合法输入实际达到 D=2^133，因此该分母占 134 位；最大 |Nλ| 占 142 位。A/B 最大 67 位、C/E 最大 75 位，不能把此 IV 算子塞入已验的 OLS 128 位容器。

跨行抵消案例在每行非零、Q>0、C 仍非零时，整体 A=B=0，确实 HOLD。另有“几乎抵消”案例产生极大未投影系数，最后只因盒投影而获得有限系数；这说明数值可表示和统计信息充分是不同条件。候选等于 prior 的案例仍返回数值 candidate，并没有被计成模型改善。

U/W 分离案例包括实际 drive 为零而 instrument 非零、instrument 为零而 drive 非零、反号 instrument、重排行、半格和越界输入。它们只验证算术与数据流。某些代数 fixture 刻意用 Z 构造 W，不具备统计外生性的含义；不能作为在线轨迹上有效工具变量的证据。

## 成本与结论边界

原 reference 过程内 wall 为 0.322202335 秒、CPU 为 0.320368569 秒；其外层过程 wall 为 0.482125568 秒。独立离线复核另增 wall 0.395208534 秒、CPU 0.384930275 秒，外层 wall 0.532210083 秒。各外层包含对应内层，不能再次相加。

本记录是 **host reference 算术资格**。新 192 位 HIA 实现的源码审查已单列通过，真实 B3 构建和原生 58-frame 结果仍需分别记录；不得由参考 PASS 代替 native PASS。它也没有验证在线 instrument 外生性、自由 rollout 学习收益、owner 采纳或 RSI。
