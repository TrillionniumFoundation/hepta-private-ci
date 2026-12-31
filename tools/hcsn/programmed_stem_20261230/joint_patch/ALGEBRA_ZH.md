# 数学入口与两个发声头共存

[第九段](algebra.py)在 [双语音版](DUAL_ZH.md) 的尾部 [68488,70328) 新写入 [230 字节运算及路由页](../quantity_math/field.py)。实际改写 980 列，每版 2,508,800 个 F32 值发生变化，剩余尾部 1,352 位。投影最小绝对分数 0.944144，非目标位最大绝对漂移 0.062508，未翻转其判定位。反向计算恢复旧矩阵，清除新增载荷后恢复六路逻辑视图。见 [ALGEBRA.json](ALGEBRA.json)。

从本目录分别生成两份 math34.f32、math34.u8、math.bin 和 six_view.u8。保留相邻目录依赖。读取权重实际进入解析器及运算门，算术和句法仍需宿主程序。两组评测按[本地冻结协议](../quantity_math/PLAN_ZH.md)执行。协议摘要先于合成集生成，本次公开提交晚于本地封存和开发计分。TAL 题已见，不再是首次盲测。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -IB algebra.py "$W/signal"
```
