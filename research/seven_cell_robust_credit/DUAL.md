# 原生比较器与固定单价的精确边界

[原枚举](CALENDAR_BARRIER.md)有 19 条符合历史条件的继承路径，只有一条可通过全程固定误判单价获得。本次把选择落实到 [HIA](dual_cells.hepta)，明确规定平手保留先出现项。两台机器各自编译的 ELF 摘要都是 796a8bddb361439e2d1ef7e63d16e503d03e655c226f8136cbe2b8bcbcda376c。[固定编译结果](dual_kernel.json)和[年度复算](dual_replay.json)两边逐字节相同。

对每个程序取原成本 L，命中 h，入账小时 n。不该读却读、该读却不读都算一次误判。读入五个无符号整数，比对 256L+g(n−h)，相等时不替换。有效域为 L≤3×10¹⁰，n−h≤10⁶，g≤65535，故最大和 7,745,535,000,000 远小于 2⁶⁴。越界响应为全 1，调用者拒绝把它当真值。在有效域内与有理数单价 β=g/256 完全等价。5,000 个笛卡尔边界组合和 12,000 个近乎平手的随机用例全部一致，其中 4,514 次正确拒绝。含路径检查合计 17,330 次调用。

固定一条路径后，它各年度的候选集随即固定。第 i 项要胜出，面对 j<i 时须严格满足 Lᵢ−Lⱼ < β(hᵢ−hⱼ)，其余为非严格。取全部半直线交集即给出必要条件。从共同起点逐年归纳，每一步都满足同一破平规则，因而条件也充分。五步 3→1→5→1→2 的交集严格为 **[2,62/7)**，在 HIA 对应闭整数区间 [512,2267]。用左右端点、紧邻值、零、4 和最大允许值实测一致。这个区间解释了旧五站上为何多个单价给出相同结果，只能用来设计后续试验。

~~~bash
set -euo pipefail
export PYTHONHASHSEED=0 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
bash dual_build.sh "$COMPILER" "$DUAL"
cmp "$DUAL/manifest.json" dual_kernel.json
python3 -B dual_replay.py "$DUAL" "$METRO_C" "$TRIAL" | cmp - dual_replay.json
~~~
