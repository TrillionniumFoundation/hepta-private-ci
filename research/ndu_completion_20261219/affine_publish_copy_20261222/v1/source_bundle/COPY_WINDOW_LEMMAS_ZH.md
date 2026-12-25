# 同一 affine 镜像：bPublish 的 256 字节复制窗口

## 1. 局部范围和既存来源

本交付是两模块与证明候选，未运行解析器、SMT、Native、模型或资格。选定原机器镜像35798 B，SHA `01f1c51157ff814e95eca3cc13c80cd35fe8a9fdba7bb1e162924cb36b701742`；完整原来源、编译回执、原28例 provenance 仍由不变的六输入 binder 核对，没有重编或换镜像。
固定窗口为 `[7959,8160)`，201 B，SHA `d1c0a5f9fe4092859f6ad0ec9fbed9b6b59ea49be2e8b9cd25e322d5b8e244b0`，40条完整指令。7959开始借用视图和常数；8038开始容量检查；8157为CLD；8158为REP MOVSB；正常下一PC为8160。
对应原 f0/bPublish 前六项：borrow.read、0、32、256、buffer.copy_range、loan.end。后续 workspace offset24完成字、ret256和前序循环均不在窗口内。公共 lowering_refinement 与whole-affine不因本局部结论闭合。
固定 d3 的 hia_opcodes.py:192 将 copy_range 定为 checked_disjoint_offset_copy，并要求 write/read/distinct loans。hia_program_runtime.py:403–417 先检查可变目标、源view、不同底层owner及两端完整范围，再进行memoryview区间赋值。三份相关Core/参考消费者SHA与原实际build的1080文件表逐项相接；从不调用该解释器执行复制。
实际selfhost镜像使用REP MOVSB；另一 Python reference emitter中的memcpy路径不被当成这份实际image的生成轨迹。

## 2. 固定模板与入口对应

binding逐条匹配原40组字节、连续201 B、完整SHA，以及真实有符号跳转位移与完整目标边界；只接收该模板，不扩大通用x86 profile。
原 f0 的定义顺序为v0至v173；按已保存布局核v148=-2400、v149=-2416、v150=-2432、v151=-2448、v152=-2464、v153=-2480；view的len字在指针槽+8。原函数78处序言固定3376 B frame。
Core文法/类型仍由固定d3原接口核定。上述顺序及frame字节检查不证明前序控制流已建立这些活值。
显式入口条件：RBP与这些私有槽有效；v148的ptr/len为d/ld，v149为w/lw；它们对应当前Core借用。私有frame、两数据缓冲区、代码物理分离，frame读写无异常；代码执行期间不可变。
这些caller/loader条件尚未独立验证。文件SHA不证明实际内存映射、借用存活期或PC可达。

## 3. 前缀、拒绝和私有写

固定目标偏移0、源偏移32、计数256。令V=(ld>=256且lw>=288)，比较均为无符号64位。
实际先检查0<=ld，再检查256<=ld-0；又检查32<=lw，再检查256<=lw-32。减法只沿先前下界分支执行，故全部容量门恰等价V。四个UD2分支合为非V，在任何数据缓冲区写入前终止。
计数恒为256，TEST/JE的empty路径不可达；模型仍保留并检查它，不先删掉。
run_prefix分别复制每个分支的register/frame/CF/ZF/DF，保留互补分支与6终态。prefix_violation核完整覆盖、abort/normal条件、完整frame键和值、empty不可达，以及copy终态RSI=w+32、RDI=d、RCX=256、RAX=32、DF=0。
本模板只有CF/ZF参与分支。CLD只清DF，REP MOVSB不修改算术FLAGS。其他算术FLAGS不作为本Core接口的可观察输出；局部模型不宣称完整硬件FLAGS refinement。
前缀有5次私有frame写。下文M是这些写之后、REP之前的完整内存；分离前提保证它在两个数据缓冲区上与窗口入口相同，不能把私有frame也说成未改。

## 4. 完整u64范围

设M64=2^64，d,w,ld,lw均为u64。H保留非空指针非零，并要求d+ld<=M64-1、w+lw<=M64-1，以及完整半开缓冲区[d,d+ld)、[w,w+lw)不交。
构造使用ULE(d,max-ld)等BV式；因为长度均为u64，该式与上述整数非回绕相同。V下，两选区[d,d+256)、[w+32,w+288)属于各自完整缓冲区并不相交。
长度为0时H仍定义，但V为假而正常拒绝。末地址恰为2^64的区间不在这个原非回绕合同内。
实际可读/可写、无并发修改、无信号/中断/页错误及代码/栈分离仍为caller/loader前提，整数地址式不能独自证明这些硬件性质。

## 5. 全Array的256步归纳

令s=w+32，复制i字节后的内存P_i对任意u64地址a定义为：
若unsigned(a-d)<i，P_i(a)=M[s+(a-d)]；否则P_i(a)=M[a]，其中0<=i<=256。
H和V保证模差条件正好表示a在[d,d+i)，不会把d之前的地址当成已写前缀。
基步P_0=M。若i<256，s+i属于源缓冲区且不在目标前缀，因此P_i(s+i)=M(s+i)。
CLD已经建立DF=0；一次MOVSB局部语义读当前[s+i]、写当前[d+i]，RSI/RDI各加1，RCX减1。由源不变引理与Store/Select规则，结果对任意a恰为P_(i+1)(a)。
SMT单步只需在两个实际读取点使用全Array归纳假设的实例：current[a]=P_i(a)、current[s+i]=P_i(s+i)。任意a上的等式加数学归纳才推出完整Array结论；不是从几个测试地址猜测全内存。
寄存器不变量为RSI=s+i、RDI=d+i、RCX=256-i；i<256时余数为正，整数秩每步减1。i=256时RCX=0，正常下一PC=8160，恰256次字节动作。
P_256等于独立非模参考If(d<=a<d+256,M[s+a-d],M[a])。最终只改变目标256 B；源及复制前M的目标区外字节不变；RSI=w+288、RDI=d+256、RCX=0、DF=0。
这不是原子发布：并发观察可看到部分写入，本定理排除该情形。若fault/中断或未完整正常返回，不能用此结论补造完成计数。

## 6. 后继有限义务与费用

后继proof复用既有SafeCore拒绝/回执、固定Z3身份和QueryFiles，不建新owner。计划12次Solver.check，每脚本1MiB，每次最多20秒、总证明60秒；外层沿原180秒/512MiB/CPU100。任何超限、UNKNOWN或未完成均不通过。
主义务8项：合同非空SAT；完整prefix/容量/DF对应；选择区非回绕/分离；P0基步；源读取未被前缀改写；独立Store归纳步；最终全地址参考等式；每步读写边界与递减秩。后7项预期UNSAT，预期不等于实际结果。
4个SAT负对照分别破坏CLD、256计数、源偏移32、非别名条件；最后一项用相邻重叠，只反驳“可省略分离前提”，不是原合同内反例。
负对照只作用于独立公式，不改原机器字节/Core/旧结果。正常域是所有满足H的u64与任意8位Array，不收窄成原28条样本。

## 7. 后继组合边界

未证：bPublish可达时workspace已包含32个合格结果；f0两层循环与全部调用点；尾部完成字/返回；三个外部缓冲区的公共ABI入口、实际映射、存活期；公共flat-image准入与硬件ISA refinement。
本片只连接已保存Core的固定复制操作和同一image的局部窗口，条件化于入口、私有frame与ISA模型。原source/runtime/profile全部保持；不会给whole-affine或生产adoption授权。
ISA来源为Intel SDM Volume2的CLD、MOVS/MOVSB、REP、CMP/JBE、TEST/JZ条目，官方：https://cdrdv2-public.intel.com/782156/325383-sdm-vol-2abcd.pdf 。源码审查不是硬件验证。
