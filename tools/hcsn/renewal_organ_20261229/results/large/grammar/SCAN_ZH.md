# SCAN 的 5 位状态、4 位事件和 16 位控制器

## 范围和来源

实验从 [Brenden Lake 的官方 SCAN 仓库](https://github.com/brendenlake/SCAN/tree/c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f) 取固定版本。研究来源见 Lake 与 Baroni 的 [ICML 2018 论文](https://proceedings.mlr.press/v80/lake18a.html)。树中的 LICENSE 是写明适用于 CommAI-env 软件的 BSD 条文，GitHub 的 SPDX 字段为 NOASSERTION。未据此推定所有任务文本可任意再许可。原始文件和投影只在私有实验目录使用，包内不带原句、参照动作、逐条预测、编译器实现或任何真人数据。如另行再分发上游材料应独立复查条款。

tasks.txt 长 4080388 字节，Git blob 为 5f178d8e94db30befd00c1d55a1c39c295987d0d，SHA256 为 d824c7d9e9149ba497e25f701981dac79954e04bf670d22e5c209f076ac6c89f。scan_blobs.json 固定版本和 11 个对象。按原始顺序提取 IN 左侧词串，严格按小写词典转事件，末尾添加 0。投影是每行一个整数列表的无空格 UTF-8 JSONL，含终止换行，合计 435636 字节，SHA256 为 b5ee66d33e3da19d9c981b5045ac2feed9a0bf15a6b33517710bd073004219fc。下载和校验原始文件时已搬运全部字节，开发及预测阶段不把 OUT 列解释为动作、不用其选参数。预测前冻结接口、权重和执行器，先写各臂预测并保存哈希，再由独立评分模块解析参考列。

## 模型接口

scan_machine.weights() 返回 C 序 little-endian float32 矩阵，形状 [512,16]，元素严格为 ±1。scan_rows.json 单独保留全量矩阵，可由 np.asarray(value,dtype='<f4') 重建。裸矩阵 32768 字节，SHA256 为 71b4a46eef7d30ebefe04292434a4ebd63a2a79f003bec12aa5de8f3fbe3d584。初态 0。每步地址为 16×state+event。没有位置、任务类型或标签输入。

| 编号 | 事件 |
|---|---|
| 0 | EOS |
| 1 到 4 | walk、look、run、jump |
| 5 到 7 | turn、left、right |
| 8 到 11 | opposite、around、twice、thrice |
| 12、13 | and、after |
| 14、15 | 保留、未知 |

每个字段最高位在前，按 >0 取 1，负数取 0，非有限或精确零拒绝。相对于基础表，逐项绝对误差严格小于 1 时，所有符号都不改变。归纳于输入长度，则下一状态、地址、控制包、输出或拒绝全部保持。

| 列号，从 0 开始 | 位宽 | 用途 |
|---|---:|---|
|0–4|5|下一状态|
|5–7|3|0 空，1–4 为基本动作，5、6 为左右转|
|8–9|2|追加到当前片段之前的单动作份数|
|10–12|3|整个新片段的倍率|
|13–14|2|0 继续，1 暂存到前部，2 暂存到后部，3 提交|
|15|1|有效位，负值拒绝|

第一分句状态 0 到 6 依次是入口、可独立完成的基本词、待定转向、待 opposite 方位、待 around 方位、已定方向和已完成重复。第二分句加 8，不再允许连词。30 终态，31 陷阱。54 行可用，其他 458 行显式拒绝。状态和输出完全由行权重选择，宿主只按事件地址传递并进行通用完整性检查。分词器只负责空白划分和词典编码。外部有界执行器保存动作寄存器，模型的五位控制状态本身没有储存全部输出信息。不能声称五位状态无辅助存储即可生成任意长序列。

~~~python
import scan_machine as m
import scan_port
from scan_hia import Engine

table = m.weights()
# rows 是按词编码且每行含 EOS 的列表。也可以逐条调用 m.encode(text)。
direct = m.batch(rows, table)
streamed = m.streams(rows, lambda addresses: table[addresses])
vm = Engine(DEPS)
by_packet = scan_port.batch(vm, rows, table)
assert direct == streamed == by_packet
~~~

对更大模型，替换表或回调的 16 列实值输出，保持同一位序。scan_port.infer(vm, events, controller) 每次仅传整数地址，由控制器返 16 个非零有限分数。scan_port.run 接收打包后的整数端口。scan_machine.streams 每个时刻将活跃行地址组成一维 int64 向量并接 [batch,16] 浮点输出。三个接口返回动作号元组或 None，动作号依次映射到 I_WALK、I_LOOK、I_RUN、I_JUMP、I_TURN_LEFT、I_TURN_RIGHT。拒绝必须留空。

## HIA 与边界

执行端使用公开的 [Hepta 固定提交](https://github.com/TrillionniumFoundation/Hepta/tree/632c7a928a762b2de842fed56f4d658ad07ff675)。compiler.json 将 32 个所需模块逐一绑定到 Git 对象号。scan_executor.hepta 是 v9 标量汇编，scan_hia_gen.py 生成同一文本，程序集标识 c994cf6d85af67c16f4c9a307edfd2e47b267d909c5a9c9785880710aac5f9c9。运行后端是固定官方 Python 解释器，未声称原生机器码。使用有步数限额的 _Machine 复用环境，以 4 次公开 execute_program 交叉核对。缓存以函数名和无语义的数值操作数为键，不以原句、任务号或参考答案作键。Engine(DEPS,cache=False) 可禁用。

HIA step 只收累计寄存器和 16 位包，校验合法位、符号与份数、总长度、重复上限、片段状态和终态一致性；finish 只在成功提交时选择先后顺序；item 在每个结果片段中按序索引，返回数字动作或 0 表示结束。宿主只根据最高五位继续取样，将固定两段回读至上限并拼接。每段编码一个 1–3 动作的基础模式和最多 12 重复，展开长度不超过 24，全句最多 48 个动作。1 到 10 个事件含终止信号。累积寄存器的低 16 位为当前片段，另 16 位为暂存片段，再用两位布局、一位完成和一位错误状态。校验处理从零开始、只由上一步合法输出续接的流水，不提供认证式快照恢复。

对任意地址位翻转，结构检查不能保证动作语义不变。独立接口在每个活跃地址选择最短、再按事件字典序最早的一条路径，对该地址的 16 位分别单独翻转，合计 864 次。720 次被拒绝，70 次动作串不变，74 次返回了结构合法但错误的动作。该压力有意每地址等权，不能解释为真实故障概率。另核对 3 个非法浮点输入、12 组非法包、17 组非法输入、7500 次事件增删替换，后者 6134 次应拒绝、1366 次仍在语言内，均与独立构造一致。稳定版本、来源绑定、意图核对和授权仍须在任务系统另行处理。

## 有限语言覆盖与结果

可单独完成的基本词有 4 个，五种动词各有两种单一方向、两种 opposite 和两种 around，共 34 个不带显式重复的片段。加上单次、双次、三次共 102 种。一次最多两个片段，中间连接词有两种，故唯一指令数为 \(102+2\cdot102^2=20910\)。独立枚举与官方无答案输入集合相等，全部路径被控制器接受；从入口对每种事件做动态计数，到终态的路径总量也为 20910。不存在额外接受的事件串。长度含 EOS，从 1 至 10 的计数依次是 0、4、18、72、328、1288、3520、6080、6400、3200。权重仅对应这套封闭英语语法，递归嵌套、任意长度和一般用户意图均未验证。

预测封存 scan_predictions.json 的 SHA256 为 015663edabed02336f58f8ca681ac3e44a3ca4d7a231e53929e4ca7252e377c6。scan_eval.py 按整串精确匹配，再按作者原始动作词字节核对两个主臂。全量共 172598 个输入事件，299388 项输出动作，9228 种不同动作串。相同动作串可以由不同指令产生。

| 全量臂 | 完全正确 / 20910 |
|---|---:|
| 直接表、只接输出的 HIA 执行器、独立端口 |20910|
| 两连词都按正序 |11064|
| 去显式重复 |2346|
| 去 around 四倍 |10440|
| 仅逐词动作 |64|
| 每步回初态 |0|

八个官方测试子表上的两个主臂全部正确。simple 4182 条，length 3920 条，addprim jump 与 turn left 分别 7706、1208 条，template around right、jump around right、opposite right、right 分别 4476、1173、4476、4476 条。它们均与全量同源，交集很多，未作独立加总。手工给出了所有组合规则，结果验证的是编译、路由与执行一致性，不能当作从训练数据归纳新规则、跨任务保持或通用行为的证据。

## 离线复算

需 Python、NumPy 和固定公开仓源码。运行目录中保存本包文本，DEPS 指向上述 Hepta 版本根目录，包含 hepta/ 模块。若使用其他编译后端，需另行记录来源和资格。获取阶段仅运行本包的下载器，固定 URL 的任务文本作为数据处理，运行时不执行任务仓的任何代码。

~~~sh
umask 077
sha256sum -c SHA256SUMS
export OPENBLAS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=''
/usr/bin/python3 -I -B scan_fetch.py
/usr/bin/python3 -I -B scan_verify.py "$DEPS"
~~~

已有固定 corpus/ 时可直接跳过下载。scan_verify.py 在当前目录中新建临时子目录，以符号链接只读复用语料，重新生成私有投影和预测，逐字节核对三个正式回执，最后移除临时子目录。scan_project.py 可单独在私有工作区产生无标签 scan_events.jsonl。不要将投影、语料目录或 private_outputs 纳入分发。scan_replay.json 保留本次独立复算用时，仅供参考。
