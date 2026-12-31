# 从源重建稠密干细胞和两种读出

## 输入

这里的 0.1B、0.5B、1B 是实际赋值的标量总数约数。每个尺寸有一个直接构造的父本、一套共同的末层地址选择器、可替换的任务读出。NPZ 只装读出和复核参数。完整主干由已锁定的程序逐块写入内存，最大一档需要约 4 GB 纯权重空间，另加状态、偏移副本和数值运算暂存。不要把 1B 个标量理解为 1B 条独立知识。

1. 创建独立的私有工作目录和外部工具目录。按 [源清单](../clock/clock_sources.json) 的提交，从本仓恢复列出的 13 个文件到 TOOLS/hcsn 下对应相对路径，补入 [SCAN 方案](SCAN_PLAN_ZH.md) 指定的 upstream/model.py。工具目录仅承载这些通过核验的依赖。原运行使用 Linux 小端 x86_64、Python 3.14.4、NumPy 2.3.5、单线程 CPU、F32 权重与 F64 前向。浮点核心和版本不同时，严格文件摘要可能发生变化。
2. 取 [SCAN 固定版本](https://github.com/brendenlake/SCAN/tree/c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f) 的 tasks.txt 作为 RAW。按 [HIA 源清单](grammar/compiler.json) 恢复 DEPS 下的 hepta 依赖。原始数据、投影、逐条预测和控制包只放 WORK。每个阶段使用专有目录，已存在则拒绝覆盖。
3. 订单试验在另一个私有副本按 [说明](pizza/PIZZA_INTERFACE_ZH.md) 还原数据。PIZZA 指向含 corpus、冻结源码、pizza_lock.json 和 pizza_test_seal.json 的私有目录，许可证限非商业研究。只重放已封存的预测时无需重新拟合开发别名。

## 命令

在本目录执行。先验证三份已发布的读出、输入投影及负例。

~~~sh
umask 077
python3 -I -B reproduce.py contracts "$TOOLS" "$WORK"
python3 -I -B reproduce.py project "$TOOLS" "$WORK" --raw "$RAW"
python3 -I -B reproduce.py pilot "$TOOLS" "$WORK"
python3 -I -B reproduce.py grade "$TOOLS" "$WORK" --raw "$RAW" --deps "$DEPS"
~~~

按 01、05、1 分别选三档。只对分支已有对应文件的尺寸做严格对照。full 以版本化读出执行所有实际前缀，confirm 复放封存控制包才检查动作，二者按顺序执行。drift 检查父本保护，pizza 以相同选择器执行不同语义任务。时间及峰值内存不纳入跨机摘要。

~~~sh
python3 -I -B reproduce.py full "$TOOLS" "$WORK" --size 01
python3 -I -B reproduce.py confirm "$TOOLS" "$WORK" --size 01 --raw "$RAW" --deps "$DEPS"
python3 -I -B reproduce.py drift "$TOOLS" "$WORK" --size 01
python3 -I -B reproduce.py pizza "$TOOLS" "$WORK" --size 01 --pizza "$PIZZA"
~~~

原实验各阶段直接调用这里封装的函数，输出目录相互独立。新增命令入口另在干净副本运行了 contracts 和 project，未把已有的远程函数运行声称为再次通过所有命令。子表编译的通用入口为 large_exact.compile_checked。它先复制并检查实数 ±1，拒绝十类错误，包括复数、布尔、极小偏差和掩码。原冻结的 large_lanes.specialize 对复数绝对值为 1 不充分，仅在已锁定的实数表内使用。

## 首次对照

[预注册](SCAN_PLAN_ZH.md)之后，三个尺寸的重置路径各得到 20,910 条完整正确、299,388 个动作逐位置正确。每档先独立完整执行 512 个冷地址，后续共索引 172,598 次，仅使用其中 54 个地址。连续 128 条固定抽样各得 128 条正确。详见 [评分](grades.json)。

0.1B 全部命令有 44,279 个不同非空前缀，分批重放因跨批共享受限实算 44,619 次，最小绝对读出约 0.19618。先[锁定摘要](full01.json)，后由 HIA v9 栈解释与原始动作[独立比对](full_grade01.json)，全部正确。执行器缓存复用相同的指令操作数。它验证控制包到动作的映射，未解释整个 F64 稠密前向。

同一个 0.1B 干细胞从 SCAN 切到订单时只替换 16 个权重行、16,384 个标量。对 1,357 条语句内部连续处理 19,422 个事件，实算 6,745 次。重置读出与连续读出的全部预测摘要均和预先登记的数值主臂相同，包括同样的 124 条错误。连续最小有符号值约 0.19079。回写第一种读出和原父本后各自重算全模型摘要相同。详见[切换记录](pizza_dense01.json)与[独立评分](pizza/PIZZA_RESULT_ZH.md)。模型外还有词法和有界栈，不能据此声称读出矩阵独自产生了自然语言语义。