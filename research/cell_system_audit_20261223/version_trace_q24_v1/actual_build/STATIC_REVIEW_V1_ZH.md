# 八槽版本迹实际产物：独立栈与 ABI 静态复核 V1

## 1. 结论与实际范围

结论为 **GO_STATIC_FRAME_ABI_WITH_LIMITS**：在 Linux x86-64 System V ABI、有效且不重叠的宿主缓冲及正常返回的前提下，未发现本实际产物的栈帧、直接调用图、callee-saved 保存、16 字节调用对齐或六参数包装错误。最大本库增量栈为 **29,232 B**。本结论不是 220 原生 + 6 宿主案例的运行结果，也不是批准执行；应用资格仍由 root 单独授权。

独立工作仅仅读取已封存对象、动态库和反汇编，使用内存中的字节/ELF/指令文本解析交叉比较；没有 dlopen、编译、重新运行 objdump、f0、Reader、模型、数据或 Git ref 操作。反汇编语义来自已保留的原 objdump 输出，本复核不是另一个独立反汇编器或完整机器语义证明。

实际原件根：
/home/qian-qi/hepta-cell-fcf2-version-trace-q24-20261223-v1/cloud-build-retained-v1/

| 原件 | bytes | SHA256 |
|---|---:|---|
| raw/build/trace.o | 79,656 | 98f5fb74931f65c830df6246c29200ed5cdd2fa183788c23f18f0d4328875485 |
| raw/build/libversion_trace.so | 90,984 | 160c7044eadcf84925ee2488e5bfd1042c8e76558ddfb5d340e07f60ce1a9668 |
| raw/OBJECT_DISASSEMBLY.stdout | 818,241 | 50bdf5a2953b2fc53447dd3db44f0887562d2bb9f472c17f816cac32d2370ef0 |

三个文件均按工具实际 version 连续取回，最后 file_info 的 size/version/SHA 与各分片一致。对象是 ELF64 ET_REL / EM_X86_64，库是 ELF64 ET_DYN / EM_X86_64。对象 .text 在文件偏移64，库 .text 在偏移4096；两段均为79,073 B，独立逐字节比较完全相等。15,498条反汇编指令的全部原始 machine bytes 连续覆盖这段 .text，0 缺口、0 重叠、0 字节差异。

对象唯一外部函数符号 f0 的 size=78；它是包装入口的大小，不是整个核或栈大小。对象没有 relocation section；库动态表没有 DT_NEEDED。库 GNU_STACK program header flags=6（读写，无执行位），.eh_frame 为空。没有由此声称支持跨该裸机器码的异常展开。

## 2. 实际栈帧与调用图

函数内部没有额外 ELF 名称；以下名字按冻结生成器函数顺序及实际调用关系对应，地址以 .text 起点为0。

| 入口偏移 | 对应函数 | 本地 frame B | 直接 call sites | 正常 return sites |
|---:|---|---:|---:|---:|
| 0x00000 | ABI wrapper | 64 | 1 | 1 |
| 0x0004e | f0 Core body | 15,456 | 19 | 4 |
| 0x07a0e | scalar_ok | 12,720 | 0 | 1 |
| 0x0cce7 | state_ok | 9,072 | 8 | 2 |
| 0x108c8 | slot_ok | 4,576 | 0 | 4 |
| 0x12518 | transition_status | 2,480 | 0 | 3 |
| 0x13236 | rne | 928 | 0 | 1 |

28个 call 全是直接相对调用，目标都是上述入口，调用图无递归。wrapper只调用Core；Core调用scalar、state、transition及16次rne；state按8个槽调用slot。没有间接call或外部call。全部1,343条显式跳转落在所属函数内的指令边界，且不跳入prologue或裸ret；各函数末尾是ret，没有跨函数fallthrough。

最大路径是 wrapper→Core→state→slot。按每帧8 B返回地址和8 B保存RBP计：

64 + 15,456 + 9,072 + 4,576 + 4×16 = **29,232 B**。

该数字相对宿主执行外层CALL之前的RSP；若相对f0入口已经压入返回地址后的RSP，则为29,224 B。它只是本库静态增量上界，不含Python、ctypes/libffi调用者已有栈、信号帧、加载器或整个进程峰值；不能直接当成整进程RLIMIT_STACK最低需求。scalar路径为28,288 B，比上述路径小。

7个prologue都是push rbp、mov rsp→rbp、固定减栈。六个内部函数分段减栈，每段至多4096 B，随后实际读取(%rsp)作探测；无动态alloca。每个frame为16的倍数。全部显式RBP栈槽在本frame的负偏移范围，最靠近顶端均为−8；没有读写保存RBP/返回地址位置的普通槽指令，也没有利用frame以下red-zone存储。所有16个正常ret均紧邻leave。

## 3. callee-saved 与对齐

整段反汇编使用的通用寄存器只出现RAX/RCX/RDX/RDI/RSI/R8/R9、RBP/RSP及相应AL/EAX窄别名。**RBX、R12、R13、R14、R15及其窄别名没有出现**，故不存在使用后未保存的问题。RBP唯一显式赋值为prologue的mov rsp→rbp，原值由push保存并在每个正常leave恢复。RSP除prologue固定减栈、call/return和leave外没有其他修改；(%rsp)仅为栈探测读取。未见修改方向标志、MXCSR或x87状态的指令。

System V入口条件为RSP+8按16字节对齐。push rbp后RSP按16对齐，减去16倍数frame保持对齐；所以全部28个内部call前仍按16对齐，正常返回恢复调用者栈。这依赖合法System V调用者，不覆盖Windows x64 ABI、32位ctypes或不遵守入口对齐的裸跳转。

规范定位：x86-64 psABI维护仓库的 [low-level-sys-info.tex](https://gitlab.com/x86-psABIs/x86-64-ABI/-/blob/master/x86-64-ABI/low-level-sys-info.tex)，Function Calling Sequence / Register Usage / Stack Frame。已检索其原始规范条目；这里没有把二手ABI教程作为依据。

## 4. 78 B包装、内部参数区与缓冲边界

入口按顺序将六个64位寄存器保存至：
RDI→[rbp−64]、RSI→[rbp−56]、RDX→[rbp−48]、RCX→[rbp−40]、R8→[rbp−32]、R9→[rbp−24]。

它们对应(input_ptr,input_len,output_ptr,output_len,workspace_ptr,workspace_len)。入口没有将指针或size_t截成32位。随后RDI指向该六字参数数组，RSI指向[rbp−8]的8字节结果槽，call到0x4e；返回后读该槽到RAX、leave、ret。结果区与参数区不重叠。实际native.py声明[c_void_p,c_size_t]×3，restype=c_uint32，与应用ABI相容；不能套用编译器完整uint64/高低32位返回合同。

独立对全部28个调用点向前检查：都先以两条lea传入当前frame内的参数/结果地址。根据冻结签名，Core读6字、scalar/state/transition/rne各读2字、slot读3字，结果各1字；这些区间都位于调用者frame内且互不重叠。Core复用的参数区起点为rbp−15,456，结果为rbp−14,944；state调用slot的参数区为rbp−9,072，结果为rbp−8,560。不是只因“指针落在frame内”就忽略后续整段宽度。

实际Core最前面的指令检查input_len==0x340及workspace_len==0，失败分支到0x799e；随后检查output_len>=0x340，失败分支到0x79d6。两门通过后才在0x3a0调用scalar并读取应用输入字段。两个ABI失败出口都只写包装的结果槽，不写调用者output。编译后的错误和成功返回路径均用EAX窄化后存8字节内部结果槽，符合u32应用返回。

冻结生成器的应用输入最大索引为word103；输出固定104个8字节字，覆盖[0,832)。实际机器码可辨识104个“mov rdx,(rax)”输出word-store站点，位于0x58a3至0x793c；每站点含长度/剩余8字节门，末项字节偏移0x338。其余15个非本frame的写站点是内部返回槽写入。此处把源码字面范围、实际包装、call参数区和输出序列相互核对，**没有宣称完成所有机器数据流/算术路径的形式验证**。

裸核仍要求input/output是宿主实际拥有、足够长、有效且不重叠的存活内存。长度检查不能证明任意数值指针有效，裸核也不负责地址空间所有权。checked host负责非空区域重叠/地址端点溢出拒绝；零长度workspace不访问其数据指针。Native资格wrapper实际构造带前后哨兵的缓冲，但该220+6应用资格在本次复核中未执行，不能把计划哨兵检查记成已通过。

## 5. 明确未闭合的命题

- 全段有1,305个ud2检查失败终点。它们不会增加静态栈上界；本审阅不证明全部合法输入永不触发trap，也不将trap/信号误称正常错误返回。
- 正常拒绝零输出、全帧数值正确、真实前驱链、164成功/56 Core拒绝/6 host拒绝以及实际资源成本，要由固定资格的真实原件证明；本文没有增加这些分母。
- 源级整数范围和状态结构已另有静态审阅。本次栈/ABI交叉检查不替代它们，不宣称端到端compiler正确性或任意输入内存安全。
- 29,232 B与frame计数是已构建这一对象/库的事实；不能用到其他源、其他编译器、不同优化或后续修改的产物。
- 净学习收益、多cell闭环、版本owner、时间信用真实性、RSI仍不由本核ABI合格性推出。

此次复核使用独立的完整字节读取与解析；不是重复执行architecture的checker。其原投影8880a908…用于定位，最终数字由原818,241 B反汇编与两个ELF重新计算。结论与其静态29,232 B上界一致。新应用、编译、Reader、模型、正式数据及Git ref操作均为0。
