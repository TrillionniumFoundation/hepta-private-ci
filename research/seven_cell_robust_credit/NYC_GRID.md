# 如何不存距离矩阵又保持每个中心的选择

[原始成本超限](NYC_RESULTS.md) · [第一次筛选](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9d3fecf4e3dba433e008048b2d8c6b4daf9da7ee) · [Rust 宿主](nyc_grid.rs) · [调用及状态](nyc_stream.py) · [全枚举对照](nyc_stream_test.py) · [结果](nyc_stream_test.json)

**原始 48 次选择共有 10245312 对权重与中心。第一步剩下 8169084 对，加入第二步只需要精确评价 47206 对。** 每次选择都对全部 462 个中心产生结果，没有改变许可集合、时间窗口或评分规则。只统计加惩罚后的候选比较，未含生成候选区域、计算原始损失、输入解析及加载。减少 217 倍的是这项计数。

## 对全部中心都不可能取胜的权重

令 T(w) 为固定训练块的整数损失，w 和 v 均为六维非负整数、和为 6。对每个中心 v 取使 T(w)+S²‖w−v‖² 最小的 w，平分用字典序较早的权重，S=1024。令 a 是 T 的最早最小值点。相对 a，候选 w 最多可以从惩罚项收回

~~~math
S^2\max_v (\|a-v\|^2-\|w-v\|^2)
=S^2(\|a\|^2-\|w\|^2+12\max_i(w_i-a_i)).
~~~

等号来自线性函数在单纯形顶点取到极值，顶点属于网格。因此损失差超过右边、或等于右边但 w 排在 a 后面的候选都可以排除。两个 CPU 分别对所有有序权重对枚举所有中心核对上式。此界在训练损失接近平坦时效果有限。

## 对一个候选，只遍历仍有机会的中心

设 Q(w)=T(w)+S²‖w‖²。对 w 的每个正坐标 i，取任意 j≠i 及 z=w−eᵢ+eⱼ。候选能赢就必须打败 z。由于评分全为整数，这要求

~~~math
v_i-v_j \ge c_{ij}=\left\lceil\frac{Q(w)-Q(z)+\mathbf{1}_{z<w}}{2S^2}\right\rceil.
~~~

这里的比较用字典序。较早的邻居平分也会击败 w，所以分子必须加一。令 cᵢᵢ=0。利用 vⱼ 非负，再对六条不等式求和得到

~~~math
v_i\ge L_i=\max\left(0,\max_j c_{ij},
\left\lceil(6+\sum_j c_{ij})/6\right\rceil\right).
~~~

w 的零坐标直接取 Lᵢ=0。若 ΣLᵢ>6 就不用检查候选，否则只遍历 v=L+u，其中 u 非负，和为 r=6−ΣLᵢ。这样的 u 有 C(r+5,5) 种。约束只给出必要条件，最后仍用 HIA 的 linloss 对每一对真实计分。按 w 升序扫描，每个中心仅在严格改善时覆盖。任意全局最优的首选权重不会被上述两步丢弃，因此输出与全枚举相同。这个推理没有假设局部最优就是全局最优。

前五个坐标用七进制编码，第六个由和确定。下界和剩余量相加时每维至多为 6，所以不发生进位。小表列出各残余总量允许的编码，另用 16807 个短整数映射回中心索引。每轮只保留按权重或中心索引的一维工作区。对于全部 T 相等的情形，转移给更晚坐标产生字典序更早的邻居，代入求和项得到 Lᵢ=wᵢ，精确访问只剩 462 次。Rust 测试单列该退化例。

## 正确性和下一轮成本判据

[原试验](NYC_LOCK.md)冻结的两个 V8 HIA 内核仍负责概率和损失。Rust 负责把整数统计量送入数值核、生成索引、筛选及选择。Python 负责组块、持久化摘要与许可集合。算法只在本研究库试验。Rust 1.100.0 与 1.95.0 两机源文件经 rustfmt 输出相同。各通过三项 Rust 测试，含边界分差的正负一个整数单位和 128 组未限定凸性的损失表。两机各两次对照原 NumPy 实现，逐项重算 80 组合成输入及纽约 24 个站代，覆盖七种不合法输入或接口长度。对 16 个可训练站代，检查了全部权重的原始得分、两次短窗结果、最终部署、重置、查询和完整学习状态。未训练站代另检保持父本。统计量经数值范围检查，未尝试把校验失败的结果当作协商后的值。

复测保留原来的 E、N、R 三臂。E 直接调用原版，N 与 R 各装入同一个本地构建的动态库和两个原 HIA 数值核，R 只需单个重置中心。仍在两台机器按相同顺序合计启动 72 个进程。每一臂都要复现前次对应输出、查询和状态摘要。CPU、墙钟、峰值的配对中位比不得超过 1。通过只改变本实现的成本判断，不能补齐原来的空块、独立样本或连续继承证据。

~~~bash
set -eo pipefail
rustc --edition 2021 --test -O -C overflow-checks=yes -Dwarnings nyc_grid.rs -o "$BUILD/unit"
"$BUILD/unit"
rustc --edition 2021 --crate-type cdylib -C panic=abort -C overflow-checks=yes -O -Dwarnings nyc_grid.rs -o "$BUILD/nyc_grid.so"
LIB="$BUILD/nyc_grid.so"
HASH=$(sha256sum "$LIB" | cut -d' ' -f1)
python3 -B nyc_stream_test.py "$AB" "$NATIVE" . "$LIB" "$HASH" | cmp - nyc_stream_test.json
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 -B nyc_timer.py --stream "$AB" "$C" "$WHEEL" "$NATIVE" "$LIB" "$HASH" > "$TIMES"
~~~
