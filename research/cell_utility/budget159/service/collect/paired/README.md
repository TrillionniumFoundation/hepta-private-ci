# 配对对照的 HIA 整数判定

[Chain 证明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/cc06c5b26095a8497d78a484ed2e0d68910cc0f8)给出同步对照和差分偏差的条件。这里取参考成功率 99%、差分偏差至多 0.0005 的一档。用[预先固定的模拟轨迹](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/5b3541100e470c77201c4cfa8cb4db3eed30ebc8)中每种环境的前 32 轮，逐检查点核验所有留存版本。共 144,576 次转移。重复两次独立构建，Python 整数重算、[C](paired.c)、[HIA](paired.hia) 与公开期望逐条相同。[核验记录](parity.json)包含本机工具链和产物摘要。

## 判定边界

输入为小端五个 u32。前三项是当前留存集在此检查点差分值 −1、0、1 的累计个数，总量须为 1 至 229,035，后两项是原向和反向的上次状态。输出为小端两个 u32 新状态。0 代表不启用且已关闭，1 代表未决，2 代表启用。冻结状态不可逆转，两条路径各自独立。形状错误码 100，内容错误码 101，均不写出。输入输出不得重叠。HIA 采用三个八字节读取，最后一个偏移为 12，末字节恰为第 20 字节。实测平台为 x86-64 Linux。

四个判据分别是带符号整数点积是否达到 10,373,491,182。HIA 将每项加 810,000,000，同时给右侧加总量乘相同常数。所有加权项都非负，加法与乘法结果小于 2⁴⁹。形状检查与范围检查在算术之前。另有 325 个边界有效输入、五个内容错误及五个形状错误。上游仍须负责时序、许可、分组身份、按实际留存成员聚合、计数递增和对照校准。该核独立执行单个版本的一次转移。

## 速度

逐条对照后，以同一个本机 C 循环驱动两者，交替正反次序，共十轮，每轮八遍完整记录并逐条核对输出。以下原生时间含输出比较。单次 FFI 项是每条单独跨语言调用的总墙钟，Python 项包含参考重算、验证与打包。两次运行有其他任务并发，不能外推硬件收益。

|运行|C 每条 ns|HIA 每条 ns|C 逐次调用秒|HIA 逐次调用秒|Python 核验打包秒|
|---|---:|---:|---:|---:|---:|
|[第一轮](clocks.json)|10.14|82.19|0.198|0.421|1.485|
|[重复](repeat.json)|7.41|56.12|0.177|0.212|1.313|

HIA 在此提供独立可复验实现，未胜过 C。未测网络、终态采集或用户服务。若共同偏差无法校准，三套实现都会按同一错误证据行动。

## 复现

在上述 Chain 提交的 qualification/trajectory-useful-learning 按 paired_replay.md 用未占用路径生成 TRACE，再在本仓 research/cell_utility 使用[固定工具链](../../../../hia_online/rn64/ldl/check.py)运行。

~~~sh
out=$(mktemp -d)
M=budget159.service.collect.paired
python -B -m "$M.bench" "$TRACE" "$out"
cmp "$out/parity.json" budget159/service/collect/paired/parity.json
python -B -m unittest "$M.test_paired"
~~~
