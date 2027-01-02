# 五 u64 MM 门的严格比较等价改写

原末项是 compare.gt(old_total, new_with_deduction)，新末项是 compare.lt(new_with_deduction, old_total)。仅改这一项的 opcode 与两个输入次序；函数名、签名、返回类型、trap effect、全部 17 项 checked addition 和工作表原字不变。

对任意五个 u64 输入，前 17 项运算完全同字、同序。若其中发生溢出，两程序在同一项终止；到达比较时，两个已定义 u64 总量满足 unsigned A>B 当且仅当 unsigned B<A，二者返回同一 bool。比较本身不增加副作用。因此两 Core 对全部输入具有相同的返回/溢出语义；不要求输入只来自某一实验。

固定 Hepta 5685e385 的 hia_program_native.py 第 400 段对无符号 compare.gt 使用 condition a（SETA），compare.lt 使用 condition b（SETB）。SETA 取决于 CF=0 且 ZF=0，SETB 使用 CF=1。交换 CMP 操作数后，unsigned 大于与 unsigned 小于严格等价。此事实解释了为什么新表示可能避免旧查询中的相等式组合；它不是已完成的机器映像证明。

原实际 run 53252498090 的前四项独立义务通过，第五项在原总 45 秒限内 timeout，0 native runner 入口。原 Core、ELF、查询与失败已在 009085ec 留存。新改写仍须经过原 verify_program、原 producer/linker、同一独立 validator 的五项义务和同一 12 个案例；不删除义务、不扩大 solver/owner 预算、不改变原 UNKNOWN 状态。

当前状态：SOURCE_ONLY。新的 Core 与绑定散列将随精确 diff 和独立审阅保存；只有新 CI 的实际完整结果才能提升其状态。数学上的两 Core 等价不等于此前生成的旧 ELF 已获得第五项机器证明。

新 Core SHA256：ef33119f890c0e8f8d28df09780fcb72eda4546bc945996854cf2039b9047e3c。新 owner SHA256：100a44da2a4f3bab8d181623086b7ba7b452733f02dd24844e189e789e1d1eb4。WORKLOAD 原 SHA256 77f48d05dfe5877f6d4a6bedfcc711ef5191ef851104605b199b120781d475ce 不变。源码解析及精确 Core diff 实际 a45f02 exit 0，没有导入编译器或调用求解器。

独立静态复审已确认：无符号 lt 使用 condition b=2，cmp(B,A) 的 cf=ULT(B,A)，SETB 只取 cf；清空 bool 返回寄存器的 mov_imm 不改 flags。独立 Core 模型亦为 ULT(B,A)。此处删除了末比较对 ZF 等式的依赖，未改验证器或义务；实际是否通过仍由新的原始运行决定。
