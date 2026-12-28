# HIA 原生十端动态路由

[程序](utf8_switch.hepta) · [构建收据](utf8_native_switch_build.json) · [独立参考](utf8_native_switch.py) · [边界测试](utf8_native_switch_tests.py) · [边界结果](utf8_native_switch_tests.json) · [全量重算](utf8_native_switch_trial.py) · [数值](utf8_native_switch_trial.json) · [离线核验](utf8_native_switch_check.py)

在 [固定方案](UTF8_SWITCH_PLAN.md) 的两个工作点，HIA 现在独立维护活跃集合、前缀投票、分支概率、后缀切换和序列保护。2026-12-28 10:47:01 至 10:47:02 UTC 在 Linux x86-64 用自举编译器独立构建两次，得到相同的 58,216 字节动态库，无 Python 代码生成或回退。10:49:16 至 10:50:14 UTC 重算 6,940 个公开请求，每个配置 277,154 个事件。每一条输出记录与独立逐步 binary64 实现的 64 字节完全相同。相比先前基于累计对数的整串计算，每串最大绝对差 1.14×10⁻¹³ bit。

|配置|逻辑访问|其中额外后缀|全量占比|基础单步最大误差 bit|11 次原生调用总秒数|相对全量切换超限组|
|---|---:|---:|---:|---:|---:|---:|
|主|838984|13645|30.27%|6.76×10⁻¹⁴ 以内|16.147|6 / 50|
|质量优先|1071398|18369|38.66%|5.69×10⁻¹⁴ 以内|16.454|0 / 50|

访问数含休眠端的额外后缀，不重复计算已活跃端。原 [同模型全量切换对照](UTF8_SWITCH_CONTROLS.md) 的失败继续保留。输入由既有宿主记录提供全部概率，数组大小和调用时间尚未随逻辑访问量同比下降。这里没有测到跨机端到端提速，也没有在原生端完成图训练或完整生成模型训练。

## 推导和限制

设第 i 端的前缀似然为 Lᵢ。每步用 uᵢ=Lᵢ/ΣLⱼ 和当前事件的条件概率 hᵢ 算 B=Σuᵢhᵢ，再令 uᵢ←uᵢhᵢ/B。初始均匀时所有 B 的乘积等于十个序列似然的均值，归一化因子逐步相消。停止后该端改用共享概率 F，保留停止时已有的相对质量。比较未归一化的正项 uᵢhᵢ 和存活端最优项的 2⁻⁸ 或 2⁻³² 倍，与累计负对数相差 8 或 32 bit 的严格判据等价。当前最优一定保留，平手取最小序号。

状态 p 从零开始。上一事件后的后验给出下一步权重 w=7p/8+1/16。用先前字节选出一个后缀分布 S，票数不足时取 S=B。算 R=(1−w)B+wS，再令 p←wS/R。最后对三条序列 B、F、R 使用初始权重 1/2、1/8、3/8，逐步更新并记录 Q。因此整串 Q 的损失至多比 B 多 1 bit、比 F 多 3 bit。旧基础模型另有 B 相对 F 的保护。实测逐串同时核对更紧的 F+2 bit，理由为 B≥F/4 且 Q≥B/2+F/8≥F/4，式中均指整串概率。此性质需要有效的基础分布，单个观测概率不能证明其余符号的归一性。

## 数据格式

小端输入前 12 个 u64 为事件数、配置序号、十个 10 位邻接掩码。接着为 257×256 字节投票表，值 0 至 9 表示端，10 表示弃权，行 256 用于首字节。仅检查访问过的表项。每个事件 184 字节，前两个 u64 为复位和字节，随后 21 个 binary64 依次为 F、十个 H、十个 S。范围为 [2⁻⁴⁸,1]。首条必须复位，每串至多 1024 条，调用至多 65536 条。当前事件先决策再计票。

输出每条依次为 Q、B、R、更新后的 p 四个 binary64 和旧掩码、所选端、新掩码、访问数四个 u64。工作区至少 384+64n 字节，目标至少 64n 字节。状态 1 为长度不合，2 为域错误，3 为正质量乘积下溢到零。失败不会公开部分结果，调用方不得把工作区当成有效输出。边界测试在两处运行结果逐字节相同，覆盖阈值相等和低一个浮点间距、平票、窗口过期、跨串隔离、1024 步以及 144 组拒绝输入。公开汇总不含逐请求轨迹。

## 重现

使用 [原生后端](UTF8_PROTECTED.md) 同一工具及 [切换对照](UTF8_SWITCH_CONTROLS.md) 的三个本地数组档案。语料和署名见 [MASSIVE](MASSIVE_DATA.md) 与 [CLINC](FEEDBACK_DATA.md)。核验程序仅依赖 Python 标准库，无参数时只检查归档，带重算结果时除新耗时外逐字段比较。

~~~sh
python3 -B utf8_native_switch_check.py
python3 -B signed_build.py "$compiler" "$bootstrap" "$probe" "$binary64" out utf8_switch.hepta
python3 -B utf8_native_switch_tests.py out/kernel.so | cmp - utf8_native_switch_tests.json
python3 -B utf8_native_switch_trial.py out/kernel.so "$traces" "$old" "$archive" utf8_parallel.json >local-switch.json
python3 -B utf8_native_switch_check.py local-switch.json
~~~
