# 重建请求分布检查

按[上游引导](HIA.md)与[原生区间程序](HIA_INTERVAL.md)设好 HEPTA、BOOT 和 PROBE，在本目录使用独立的 work 临时目录。运行前先按[语言实验](DESK_SEMANTIC_REPLAY.md)核对原始 SDK 摘要。以下使用已固定编译器、Python、NumPy、GNU ld 2.44 和 Linux x86-64。动态库只从自己构建的可信目录载入。

~~~sh
set -eu
umask 077
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
HIA_TOOLCHAIN_ROOT="$HEPTA" python3 -B "$BOOT/hia/tools/bootstrap.py" --output "$work/hia"
python3 -I -B desk_fosd_build.py "$HEPTA" "$work/hia/native-compiler" "$PROBE/hia_residual_probe.py" "$work/build"
python3 -B desk_fosd_small.py "$work/build" | cmp - desk_fosd_small.json
python3 -B desk_shift.py "$work/build" "$work/tables"
for key in primary s q m summary
do
  cmp "$work/tables/desk_shift_$key.json" "desk_shift_$key.json"
done
python3 -B -m unittest test_desk_fosd
~~~

原生测试与完整报告可以分开运行。更换编译器、架构或链接器时，二进制绑定可能不符。请先比较构建记录、输入和机器码，再解释可移植性。库只读校验，不通过时不执行。下列 C 对照使用 Debian GCC 14.2.0。计时只作观测，不逐字比对。

~~~sh
cc -O3 -std=c11 -Wall -Wextra -Werror -fPIC -shared desk_fosd_c.c -o "$work/build/desk_fosd_c.so"
python3 -B desk_fosd_bench.py "$work/build"
~~~

[原始计时](desk_fosd_time.json)为每个宽度预热 50 次，再轮换顺序进行九批，每批 1,500 次。表中为批均值的中位数，单位微秒。相同的预绑定缓冲和 ctypes 入口都包含在两个原生程序的时间里，每批结束才读回。Python 参考包含解析、逐阈值字典与排序和输出字节生成，使用不同算法。只有同接口 C 对照适合判断这版 HIA 代码生成的相对耗时。测量不含配对、统计材料的生成、装载和编译。没有测集群或线上延迟。

| 成对计数记录 | HIA | 优化 C | Python 参考 |
|---:|---:|---:|---:|
| 1 | 2.27 | 1.21 | 23.89 |
| 4 | 3.50 | 1.25 | 37.07 |
| 16 | 6.55 | 1.42 | 65.54 |
| 64 | 17.56 | 2.08 | 170.37 |

本机 HIA 比 Python 参考快，四个宽度都慢于优化 C。HIA 的实测用途是把计数合法性、最坏收益和阈值全部编译进一个有明确输入输出的检查程序，是否值得在节点上使用还要对照部署和维护成本。这里没有给 HIA 编译器做全面正确性证明。
