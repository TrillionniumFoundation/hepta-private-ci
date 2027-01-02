# 固定七例工作量、完整输出与物理上限

状态：SOURCE_ONLY。以下是针对最终固定七例的源码/形状上界；不是运行计量，不保证在给定 CPU/AS 内完成。没有执行候选、参考数值菜单或新增资格。

## A. 科学工作量

五成功网格51+165+51+51+4=322；晚拒绝第一点完整、第二点已进入，故完整323、进入324。候选 solve7、返回5、精确拒绝2。每成功solve仅一次整数根；两次独立root另计，合7/4unique。

Arithmetic.operations只数 checked 调用，不是 Python 总指令/全部CPU操作。由 V3 每个源码位置相加，成功树有 T 终端、E 边、n_eta 个 eta 坐标、P 网格，选中可达 E_s 边、K 原子时：
45+T+2E+2n_eta+P(6T+2E+10)+2E_s+6K；
非精确根上端再加1。本包静态值依次2775、8735、2249、1830、301，早拒绝0，晚拒绝45，总15935。它们只是审计用预测；报告保存实际 checked 计数，不把预测冒充 actual。
候选原250000 checked/256bits门保持。晚例在算后保存267位返回再拒绝；该位宽门不声称临时算术零分配。参考 Fraction 运算另有1024bits门，固定正常数字远小于它。

独立参考322网格，每点两整策略计算；5例各两份原子矩；固定rho4份；两独立roots；所有实际中间值保留。最大固定候选树7节点、6边。无 Torch/NumPy/模型/训练/provider/HIA。

## B. JSON wire

RUN_OWNER先 plain 转换再用 ASCII compact/sorted JSON。Fraction保既约 numerator_hex/denominator_hex；超过2^53-1的整数用integer_hex；binary用bytes_hex+完整pin；整数key map显式pairs；dataclass带完整类型名与字段，不在解码时重建候选对象。所有元组/列表是有序数组。DECODE_RESULT.py仅做这个数据编码的逆，无候选导入/调用。

STAT/根整数不经过浮点。浮点秒只用于物理计时器，科学数值均Fraction/int。
完整输入30707B；最大读取帽64KiB，实际源码每件<=262144B，解释器<=32MiB；每次完整EOF与稳定身份核。以前纸面紧凑输入的16KiB建议未用作本次物理合同；此冻结完整原输入没有删字段以塞旧建议。

## C. 固定报告形状的16MiB上界

静态形状见 STATIC_SHAPE_WITNESS.json：只序列化符号占位形状，没有调用任何科学函数。
单个267-bit有理数最宽ASCII对象180B。最大7节点完整点包含21个Fraction出现、3动作及全部partial_sums/choices/node_values/current字段；以267位全占位的完整JSON为4353B，向上取8192B。
独立参考点两策略共23个Fraction出现；实际正常网格参数eta分母整除16、lambda=q/32(q<=36)，payoff整数、概率分母整除10，所有此处聚合中间分数可用32bits包住。完整32bit占位形状为1788B，向上取4096B。平方根后的64bit包围不在这些网格点内。

必须计入实际别名被JSON重复展开：
1. row.result.grid_points、journal.grid_points、journal.returned_result.grid_points 三份。晚拒绝只有journal一份，也按三份323计，偏宽。
2. 成功每例还有 result.selected、journal.selected、journal.returned_result.selected，5x3=15份最大点。
3. independent_reference.grid为322份；reference.selected的五个重复点放入下述非网格余项。
4. report.current_case只存ID，owner返回小摘要，不额外再重复整个report。

固定源码逐项checks计数1781，按最多2000条、每条192B计。固定label最大长度远小于160，值仅id+bool。运行自身16000总检查门保持；它是异常保护上限，不等于固定菜单正常输出条数。意外扩菜单不在这份完成上界内并须拒收。

非网格余项统一给4MiB，上界依据：
- 7个case各给256KiB。去掉上述网格/selected重复后，每case至多512个有理数出现，按每个180B；原spec<=32KiB；dataclass问题两份、moments/atoms/root/bounds/current及JSON标签结构余项<=128KiB。因此每case<256KiB。
- 其余不超过1MiB：顶层完整输入<=64KiB；三个闭式值/四个rho/两root/reference.selected和费用反例<=128KiB；四源码+input+freeze+解释器的before/use/after共18读取行及资源/终态元数据<=256KiB；固定错误记录/计数/总摘要和转义余项<=128KiB。当前固定私有路径和解释器描述均由准备回执另核。
7x256KiB+1MiB=2.75MiB<4MiB。
此界只覆盖预声明固定输入、相同源码与预期两拒绝，不能据此宣称任意操作系统错误字符串或遭改写的源字节都完整可存。未预期错误受实际写帽保护，可能留下带pin的完整前缀和失败收据。

总计：
3x323x8192 + 322x4096 + 15x8192 + 2000x192 + 4x1048576
=13,958,144B <16,777,216B，余2,819,072B。
这里已经保留全部原始返回/journal、失败当前操作数和完整原输入；没有靠裁剪科学记录满足上界。

## D. 物理合同

CPU soft10s/hard15s；AS512MiB；一核心（当前allowed集合中最小核）；nice至少15；NOFILE64；RLIMIT_FSIZE16MiB。
从owner起始wall计，WORKING报警40s，随后RETAINING只用原45s总墙钟剩余量。不存在每finally重置一个无限保全期；超时/硬杀可使保留不完整，不能接受。

create-only目录：/home/agent/ndu-terminal-precommitment7-282018-r399-v1。磁盘最低128MiB。输出名称为 START.json、RESULT.json、可选FAILURE.json、FINISH.json、可选EXIT_FAILURE.json；每件16MiB，所有写入的实际prefix之和强制<=64MiB。第五个尾错误文件并未放宽总界，不能用5x16声称64自动满足。
正常期望只有START/RESULT/FINISH，后两种错误文件仅失败路径。

每个输出只尝试一次、保真实short-write前缀SHA、file+parent fsync和close次错。完整错误消息保于RESULT/FAILURE/EXIT_FAILURE之一；若介质或剩余时间不允许，不伪称已全保。stdout <=8192B，若失败另尽力stderr <=8192B并有完整文档长度/SHA及显式preview_complete。
这些双流是正常exec工具原会话的原输出，不是再次运行数值菜单来“收齐”。

准备阶段仅读固定六Python/一JSON、当前解释器和元数据，最多3个<=64KiB准备输出，create-only；执行根尚不创建。它可以AST但不调用科学。解释器/source/manifest完整针脚和精确 EXECUTION_REQUEST 必须从这一准备实际取得，不从本源包推断“已执行”。

## E. 状态解释

SOURCE_ONLY => PREPARE绑定/AST成功 => root审精确freeze/request => 唯一actual。
任何失败保首错、次错及当前prefix；不换key自动再跑。真实exit0+完整双流+durable RESULT/FINISH+完整source/input前后+全部科学检查是合取。单个PASS字符串、stdout预览或计划计数不能代替actual。
