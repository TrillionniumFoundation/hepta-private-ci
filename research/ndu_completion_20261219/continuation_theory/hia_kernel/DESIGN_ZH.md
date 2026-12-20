# HIA 终端核：unit-u16/65535 的质量、下限与预算

本核对四个已给定质量值计算终端联合效用，返回四个质量下限失败位与一个预算失败位。它不生成媒体、估计语义质量、执行矩阵求解或计算指数对数。当前 direct backend 的 integer/bool 标量 ABI 与 Linux x86-64 SysV 目标由 discovery_records.json 中的实际合同支持；源码直接使用 Core JSON v1。

唯一入口为 `ndu_terminal_gate(qualities:u64, floors:u64, cost:u64, budget:u64)->u64`。前两个参数各包含四个16-bit unsigned lane，从低到高为文字、图像、音频、视频。明确采用尺度 S=65535，称为 unit-u16/65535，不与分母65536的通常Q0.16混淆。成本和预算须使用同一整数单位，本用例不将合成整数解释成真实GPU时间。

解包 q_i,f_i 后，K=sum_i q_i+4 min_i q_i，联合质量为 K/(8S)。低五位依次记录 q_i<f_i（i=0..3）以及 cost>budget；返回值为32K+sum_i 2^i b_i。相等时通过。失败样本仍保留质量分子，便于逐项审计，不把失败改写为零分。

全部 q_i,f_i 在[0,S]，故0<=K<=8S=524280，返回值至多16776991<2^24。checked u64加法不溢出，移位计数2、5、16、32、48均合法，所用左移不丢高位，cost/budget只比较。源码为单函数、单直线块、51操作，无循环、分配或内部/外部函数调用。

连续质量p_i必须向下编码q_i=floor(S p_i)，连续下限tau_i必须向上编码f_i=ceil(S tau_i)。这样q_i>=f_i蕴含p_i>=tau_i；两者都向下并不保守。可能误拒绝的已达标区间长度小于1/S。联合质量G=sum/8+min/2单调且对无穷范数1-Lipschitz，因此0<=G(p)-G(q/S)<1/S。

对固定终端法则和相同成本，逐终端回报向下误差不到1/S，可由entropic CE的单调性与加常数平移性质推出CE下降不到1/S。它不覆盖门控改变策略分布后的比较，也不能证明输入质量是可信或校准过的语义概率。

独立Python整数oracle用除法/余数解包，再直接sum/min/比较得到expected。一个本地有限操作解释器与其512行一致；本地解释器不是HIA权威admission，更不是原生执行。512行包含509组不同参数，三行重复来自各lane共用的全体相等基准。固定组别为324质量/成本网格、32全部失败位模式、16 lane边界、8成本边界、132固定种子补充输入，未读取EPIC目标或据输出调阈值。

原workload147762B超过inline65536字符限制，首次拒绝完整保留。无损紧缩仍84254B。在原生执行前显式改为两个256行的独立artifact/context，不删expected、不换源码。PARTITION_MANIFEST.json核对互斥行范围、SHA与逐字重建原workload；不声称原超限单context成功。两个上下文的编译/评测成本分别记录并累计。

同一个native artifact作为baseline/candidate，目标允许unchanged，以冻结expected检验功能，不声明性能提升或adoption。协议必需metric选artifact_bytes，没有据此挑选候选。未测外部成本为null，未来部署调用量为0。

本核使用的shift不在已披露Safe Core独立机器验证器操作表内。required_claims初始即为Core admission与encoding_check；后者是同源重发射的编码一致性，不是独立语义证明。实际512行结果另记RESULTS_ZH.md。所有UNKNOWN仅保留原身份观察，未借新核重启或代替旧任务。
