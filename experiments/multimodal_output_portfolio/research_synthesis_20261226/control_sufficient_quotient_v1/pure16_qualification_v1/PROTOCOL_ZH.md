# 商状态合同的有限Fraction资格：pure16 v1

状态：只冻结源码和计划，尚未运行任何一组。它不是先前endpoint pure16、LP18或native25/10的重放。所有夹具都是固定合成有理数，不读银行、模型、保存树、hard payload、target或eval。

## 1. 固定矩阵

CASE_TABLE.json和qualification_cases.py固定16组，21次有记录的受测API尝试。其中19次调用原字quotient_error_bounds.py，2次调用新floor_moment_certificate；正常返回16次、预期拒绝5次。另有6个闭式/vertex参考函数返回，全部进入16份CASE_EVIDENCE原文后才断言。

这些是指定API/证据层的计数，不是假称所有Python函数调用或Fraction加乘的总数。全部实际工作仍受同一个CPU、时间和内存上限约束。被测函数内的population等内部调用不重复记作顶层请求。

| 组 | 受测请求/返回/拒绝 | 独立关系 |
|---|---|---|
| K01 | 2/2/0 | 非等权两原子同P，不同C/a/Z；闭式pq d²、dy/dx参考 |
| K02 | 1/1/0 | 后继类合并不能删除物理方差 |
| H01 | 1/1/0 | 非零TV/a/C/费用缺陷，独立精确常数10139/14000 |
| H02 | 2/1/1 | 充分门恰等于0拒绝；另一解析界仍给正分子7/160，拒绝非不可行 |
| D01 | 1/1/0 | 根立即Emit误差1，不能缩成L² |
| D02 | 1/1/0 | 常子值的两次线性隐式根，差40/441 |
| C01 | 2/2/0 | 独立物理矩差1/8被13/100包围，CE有理上界13/250 |
| C02 | 1/1/0 | 风险E/2E余量、无余量比较策略可能排除 |
| W01 | 2/2/0 | 逐路径7/11的均值9不足以认证预算10 |
| W02 | 2/2/0 | 逐路径资源E/2E的安全与排除边界 |
| F01 | 1/1/0 | 有理指数矩(1,7,13)的独立floor顶点，反驳错误常数gap |
| F02 | 1/1/0 | (1,13,13)达到正确跨度界；e^4>5证明原Q反例 |
| R01–R04 | 4/0/4 | 零质量、零秩、bool误域、4097bit超限 |

D02等纯夹具检验声明的保守数学包络，不声称合成系数都由当前自然owner的psi产生。固定参考不调用被测solver。没有新exp/log近似器或调用：floor只用正moment比值和log单调性；e^4>1+4及e^4>1+4+8来自正Taylor余项。取Q_i=1−log(m_i)/4可将(1,7,13)/(1,13,13)嵌入(0,1]，公共exp(-4)因子在优化/比值中消掉。

## 2. 返回保全与成功条件

日志预期恰92条：RUN_START 1、CASE_REQUEST 16、REQUEST 21、RETURN 16、EXCEPTION 5、CASE_EVIDENCE 16、CASE_RESULT 16、RUN_RESULT 1。

每个请求先写原输入并fsync/readback，再尝试函数。实际正常返回或原异常先完整写入、fsync/readback，然后才交回案件比较；返回与保存之间不插deadline检查。参考及断言全部输入/结果进入CASE_EVIDENCE后才assert。Fraction保存带符号十六进制分子/正分母；tuple、dataclass及bool域保留，未转换成F64。

输入数学4096bit，运输8192bit，可完整保留4097bit拒绝请求。journal记录64KiB上限、128条/2MiB总上限。正常计划92条。原written bytes与retained记录分别保留；短写留下真实尾、pending原文与异常，不补造ACK或成功返回。

完整通过要求16组、21/16/5矩阵、92记录全链读回、source-after原字、归档全部成员SHA/CRC，以及最终normal实际exit0同时成立。PROCESS里的qualification_phase_status只说明该阶段；晚期封口/归档失败不能被它改判全局成功。硬杀或不可恢复I/O失败时保留可获得的前缀，未承诺任何故障都能写出完整归档。

## 3. 冻结资源与一次性运行

使用既有ROG /usr/bin/python3.14，-I -S -B；执行器完整SHA为52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。只用stdlib，不导入NumPy或模型。

- 科学/保全阶段协作wall 15秒（从入口开始，计入记录开销）；CPU soft/hard 10/12秒。
- RLIMIT_AS 256MiB，core dump 0；原始输出4MiB，单ZIP/FSIZE 8MiB。
- normal h拟定60秒、CPU quota100%、MemoryMax512MiB、nice15；线程环境全部1。
- 正常完整总预算是终止界，不是对OS I/O的硬实时完成保证。
- root发布后填实际commit/source MF和ROOT_ACTUAL_PUBLICATION。未绑定或布尔准入未通过则拒绝，不能先跑夹具。
- 输出固定first_qualification_q1、固定新key，均create-only；0自动重试、0阈值调宽、0矩阵扩展。

本次仅本机AST/compile/source SHA准备，不远端物化、不写实际publication、不调用h_process_start。根审阅发布后才能安排唯一资格。

## 4. 范围

通过也只认证这些有限合成输入上的Fraction合同和保全路径。不自动认证自然条件law、完整共同不变域、硬decoder质量、全部控制类最优性、生产可用性或Dense NDU接通。Dense的具体后续源码缺口单列在DENSE_NATIVE_C0_PATCH_MAP_ZH.md，不由这些纯组代替真实接线。
