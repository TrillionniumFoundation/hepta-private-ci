# 同一进程装载 31 库并区分两个同名入口

[构建](uniform_image.py) · [固定清单](uniform_lock.json) · [复核](uniform_check.py) · [双构建共同结果](uniform_check.json)

**两次构建的 31 个动态库和清单逐字节相同。** 一份目录从本次刚重建的[旧 21 库](CANDIDATE.md)继续装配，另一份在空目录从头重建。每个数值进程同时封存并加载 31 个不同映像。合计 508,800 字节，代码 140,910 字节，52 个标量入口和两个借用缓冲区入口。装配清单 SHA-256 为 `ab2e75dddbf67d4f4f064fe6d5546473b9fdc2ad4a491622bb58d14eebfc9a16`。

1. 旧 21 库保留 20 个标量库和持久寄存器。新增 9 个标量库，包含直接滞后、改进器、外部读出、日频粗粒度和细粒度、季度、月度、签收费率与对话信用。主机按导出参数个数绑定，实际映射的机器字节同原清单核对。
2. 新增的[时间信用](../../hia/neuron_temporal_credit.hepta)与[寄存器](register_live.hepta)都导出 `f0`。前者使用 1 MiB 借用缓冲区上限和空工作区，后者输入、输出、命令为 68、88、68 字节。时间信用模块的目标文件还包含 16 个辅助函数。[链接规则](temporal_image.py)只公开 `f0`。加载按模块取函数指针，禁止按裸名字跨模块找。实际入口地址不同。不能将结构不同的参数传给另一个入口试错。
3. 同一进程先用寄存器逐条调用，再用时间信用处理六种运算，最后回到寄存器与合并时间更新。两条事件路径的状态、写入和逐帧摘要一致，共有 58 次寄存器操作。[独立的任意精度整数及有理数计算](temporal_recheck.py)覆盖 768 次分支信用更新、768 次约束投影和各 2,048 次实时衰减、奖励折现、混合、时点判定。另有 12 次短输出及无效输入检查，未写出结果。这里验证数值与返回值，不表示新的发布能力。
4. 此外重跑了 100,842 组事件边界与 13 次拒绝、全部月度与对话数值测试、账本定点解码与冷恢复测试。把两种缓冲区映像互换、缺文件、改字节、错清单、用软链接替代、增加额外文件均拒绝装载。首次适配把总字节字段与旧接口命名错开，运行时立即停止。对齐字段名后用两个独立进程完整重做，两份输出相同。

这是一套研究程序。没有宣称在本轮对 54 个入口全部做了应用级重测，没有将 31 库全量装入普通 Agentd，也没有给任何细胞开放安装或发布权。签收实验使用三个库的子集。仓库内既有时间信用契约中的历史调用关系，不能推断为当前分支的默认运行时接线。

## 复现

同[早期复现说明](CANDIDATE.md)。本仓 `repo` 的 Git 对象库需要包含 `cbae9bf26407225452148539dc1cacf6b4ceea1c` 的公开寄存器程序。Hepta `HIA` 为固定的干净 `62649f3b05e84ef1309837de52958ca6df8fb923`。用 Linux x86-64 和 GNU ld，指定新目录 `W`。不向仓库提交本地动态库。

```bash
set -eu
python3 -B uniform_image.py manifest > "$W/predicted.json"
cmp "$W/predicted.json" uniform_lock.json
python3 -B candidate_image.py "$HIA" "$repo" "$W/legacy"
python3 -B uniform_image.py "$HIA" "$repo" "$W/one" "$W/legacy"
python3 -B uniform_image.py "$HIA" "$repo" "$W/two"
diff -qr "$W/one" "$W/two"
python3 -B -S temporal_recheck.py "$W/one/temporal_credit.so" > "$W/temporal.json"
cmp "$W/temporal.json" temporal_recheck.json
for k in one two
do
    python3 -B uniform_check.py "$W/$k" > "$W/$k.json"
    cmp "$W/$k.json" uniform_check.json
done
```
