# 两区重排的七段版稠密前向

使用[两区不压缩方案](SEVEN_ZH.md)在六路反馈版上重排第七段，实际执行 38 个双状态块。3,300 个有效地址全部正确，最小绝对分数 0.942810。520 个未分配地址最大绝对分数 0.002747。目标页 2,560 个字与匹配层投影的最大分数差为 0.003427。新字段还原到连续位置后，与[实际输出头](../joint_signal/README_ZH.md)使用的 71,680 字节逐字节一致。结果见[DENSE7.json](DENSE7.json)。

这里只运行第七段的双区版。后来的双语音与数学版都在连续位置版本上发展，有不同的矩阵和映射，不能直接借用本次稠密结果。

```sh
export OPENBLAS_NUM_THREADS=4 OMP_NUM_THREADS=1
python3 -IB dense7.py "$W/signal/linked"
cmp "$W/signal/linked/dense_view.u8" "$W/signal/linked/signal34.u8"
```
