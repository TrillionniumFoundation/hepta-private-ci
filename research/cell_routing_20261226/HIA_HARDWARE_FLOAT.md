# 自举 HIA 发出硬件浮点并完成表示与生成训练

**本轮在 x86-64 上直接发出了 51 个标量硬件浮点操作。** 三个后端的训练、评价与生成结果相同。原始循环改为定长展开后，训练调用之和由 296.080 秒降至 96.209 秒，约快 3.077 倍。严格 C 降低路径仍只需 4.431 秒。这里仅验证实验性自举编译器配置。模型、语料、训练目标及不如二元计数的[原有结果](HIA_SEQUENCE_PAIR.md)保持不变。

## 哪些部分已经原生执行

[编译器生成](fp_bootstrap.py)在固定版本工具的源生成阶段增加 fp64.add、sub、mul、div。输入输出由 u64 保存 binary64 位串，未改全局类型系统。先生成 HIA 源，再由上游原生编译器编译。新映像连续两次再编译相同 HIA 源。三代 675,920 字节映像摘要均为 56fd8c011dd5942efe86724ac35c0bec7978935f2799f7e5b4fb538b79fa3f8b。原配置 8,136 条中间指令，初版 8,202 条超过 8,192 的上限。合并固定指令模板后为 8,180 条，未提高上限。Python 负责源生成、构建检查与外层实验。浮点机器指令由 HIA 编译器本身发出。

[程序特化](fp_compile.py)只替换摘要固定的序列入口中的 27 次加、17 次乘、7 次除。单独探针包含减法。汇编对象中只定义 f0，无未解析符号。系统链接器生成共享映像。每份源码重复发射并核对构建和反汇编计数。未扩展的上游编译器拒绝两个新程序。新配置拒绝 5 个错误操作或操作数例子。此处保持基于字的实验接口，不能据此认定完整语言类型、浮点环境、平台移植均已完成。

[定长展开](fp_unroll.py)仅替换两个读取和一个写入辅助函数。每个字仍按小端访问八个字节，顺序为 0 到 7，每步保留边界检查。固定偏移 i 的左移或右移量为 8i，不超过 56。读取把互不相交的八个字节按位或，写入按序截取低八位。因原循环次数恒为八，逐步对应到每次原访问，保留地址回绕语义和最早失败位置。去掉循环条件和回边，并未放宽内存边界。

## 数值检验

[有理数参考](fp_vectors.py)覆盖 5,484 对输入的四则运算，共 21,936 个结果。两个自举硬件配置各自与参考位串一致，含 180 个负零和 436 个次正规结果。只覆盖最近舍入、有限输入与有限输出，除数非零。依赖正常的 IEEE 次正规数环境，未宣称 NaN、无穷、异常标志或任意舍入模式等价。两种配置都通过四个短任务和 28 个拒绝用例。

[完整比较](fp_trial.py)使用原 [严格参考](sequence_strict.json)。A 是严格 C，B 是自举硬件浮点，C 是 B 加定长展开。每档规模含六个配置，每个配置对三个后端各运行两次，六种排列分别接其逆序。每次从相同的初始状态重新训练三遍。每次比对剔除计时后的全部记录，包括阶段状态、表示、轨迹、开发评分和采样结果。共 108 次完整配置执行，逐次通过后才记录。每个后端每轮 990,522 次训练更新。保留的是数值记录摘要，不是每个中间寄存器。判定不依赖计时。

|训练 ID 数|更新方式|A 毫秒|B 毫秒|C 毫秒|
|---:|---|---:|---:|---:|
|16|冻结嵌入|29.703|1979.376|637.967|
|16|联合更新|30.912|2053.874|659.737|
|64|冻结嵌入|136.175|9005.771|2948.742|
|64|联合更新|135.369|9183.104|2994.953|
|256|冻结嵌入|552.558|37239.867|12169.286|
|256|联合更新|572.791|38689.824|12589.916|

每项是两次训练调用总耗时的平均，再取三个种子的中位数。总体倍率按每后端所有训练时间之和计算。原先两后端的首次试跑在完成 16 组后因 900 秒限制中断，不拼入统计。新三后端运行自 UTC 2026-12-29 09:02:38 至 09:23:56，写出逐配置中间记录。共享宿主没有隔离调度，另一训练任务在结束前 16 秒启动。若去掉最后一个配置，B/C 为 3.074，C/A 为 21.699。主结果保留全部配置，B/C 为 3.077，C/A 为 21.710。计时不含数据装载、验证、生成、源生成与编译，也没有将既有自举软件浮点的非配对时间当作本次对照。

## 重现

先按[序列训练](HIA_SEQUENCE.md)准备同一源版本、种子编译器、软件浮点辅助源、严格 C 映像与 MASSIVE 归档。工具版本、编译器和链接器摘要见[映像记录](fp_images.json)。不匹配时停止，不替换既有测量文件。

```bash
set -eu
python3 -B fp_verify.py fp_trial.json | cmp - fp_summary.json
python3 -B -m unittest test_fp_profile test_sequence_cell
mkdir -m700 baseline unrolled
python3 -B fp_bootstrap.py "$TOOL" "$COMPILER" boot
python3 -B fp_compile.py "$TOOL" "$COMPILER" "$BINARY64" boot baseline/build
python3 -B fp_vectors.py baseline/build baseline/probes.json
python3 -B fp_unroll.py "$TOOL" "$COMPILER" "$BINARY64" boot/compiler2 baseline/build/images.json unrolled/build
python3 -B fp_vectors.py unrolled/build unrolled/probes.json
python3 -B fp_trial.py "$ARCHIVE" matched_content.json sequence_qualify.json sequence_strict.json build baseline unrolled new_trial.json
python3 -B fp_verify.py new_trial.json
```

[浮点探针](fp_probes.json) · [展开构建](unroll_images.json) · [展开探针](unroll_probes.json) · [全部计时](fp_trial.json) · [统计](fp_summary.json) · [复算](fp_verify.py) · [测试](test_fp_profile.py)
