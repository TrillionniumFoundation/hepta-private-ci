# binary64 邻数 HIA：最小实现与边界

## 实现

本包主动源码仅 source/next64.hepta：真实 primitive Core v6，next64(bits:u64,direction:u64)->u64，无 effects、内存参数、循环和内部调用。direction=0 向负无穷，1 向正无穷，其余返回 canonical quiet NaN 0x7ff8000000000000。32个完整边界输入与预期位模式已固定，尚未执行。

u64 是原始 binary64 位模式，不是数值转换。所读现役 hia_program_native.py::_Emitter.wrapper 的 SysV AMD64 入口依次用 RDI/RSI，RAX返回；不能经 JavaScript Number 重建高位整数。

## 位模式定义与证明

设 S=2^63、I=0x7ff0000000000000、m=bits&(S-1)。m>I 覆盖全部正负 NaN；它们和非法方向统一返回 Q=0x7ff8000000000000。m=0 时两种零都单独处理：向上返回0x1，向下返回0x8000000000000001。

其余输入令 up=(direction==1)、negative=(bits&S!=0)。up!=negative 时选择 bits+1，否则选 bits-1，均为 HIA 明确的 modulo 2^64 wrapping 运算。输入无穷且方向向外时保持原无穷。

正有限 binary64 按无符号位模式严格递增，从subnormal跨到normal、以及指数进位都保持该顺序。故正非零有限数上邻/下邻分别是加1/减1；负数值序相反，规则反转。负最小subnormal向上成为-0；最大有限数向外成为对应无穷。无穷向内成为对应最大有限数，向外不变。因此所有有限输入、合法方向上的返回数值位模式等于 nextafter(x,±infinity)。本证明不涵盖libm errno、浮点异常flags或NaN payload副作用；本核只做整数指令。

## G+关系

保全原C源SHA256：26fd922f3b45704b6f47775bdc19848e044693814478b3c61199e54e05808627。它在严格 beta*W<1 盒内计算 mean-beta*variance/(sqrt(1+variance/h)+1)，逐个原生算术结果向外扩边。

新核只落实扩边的位模式步骤，不计算 RN64 add/sub/mul/div/sqrt、不证明前序运算已正确舍入、不计算概率/方差/严格域门/G+值。最大有限数向外生成无穷时，原C emit拒绝的行为仍须保持。原C11实际成功不能替代任何HIA数值执行准入。

## 已读真实能力

现役 catalog e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9；
backend b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98；
worker 66cafa9be89f637b5cff3ac4d66430d2282c16830399542db4920a44426d7498；
helpers 7989f17fd12929886b3dc33c00a51efbc42fe886bffd9d5850e1fed090f7f9cc。
真实v8/v9完整catalog没有f64类型/opcode；v9仅增加四个u64内存操作。现役公开package三份完整源/版本已取回；native57791B/6af8724c…，program49522B/be01d89f…，opcodes25433B/89b65445…。完整SHA与原封套见readset和discovery；这里只语义审相关类型、操作lowering与ABI，未导入源码，也未把三件读集冒作整个worker闭包的独立重建。

固定Git commit809f3523b585a33f2229db941de052cce9b35be8另有r50-scalar-rne-canonical-v1：完全比对指定R50参考Core，仅产生add64/mul64两个SSE2 ADDSD/MULSD leaf；每次保存/恢复完整MXCSR，运算时0x1f80、RNE、FTZ=DAZ=0、NaN规范化。ABI仍是两u64输入/一u64输出。还有仅指定2×128×N、binary32-lifted GEMM图的闭集profile。它们是已读源码实现，本轮没有编译/运行/部署，也不接收任意G+图；所审default/R50入口没有div/sqrt。负向搜索只作线索，不声称已证明全仓任何位置都没有其它算法。

本包不发明f64.*，不把C-header库名声明算实现，不改变服务profile。实际checked-release.available=false，不能声称动态发布资格。安装aggregate pin由服务给出，本地三文件观察本身不等于独立重新计算aggregate。

## 机器计划与执行界限

使用实际canonical lowering。26 Core ops、1block、1function、2ABIwords，符合当前64/16/1/6有限标量形状。按所读槽规则：8B输出指针+(2+26)*8B值槽+16B边暂存+8B调用暂存+8B结果暂存+32B临时=296B，向16对齐304B；public wrapper32B。这是源码推计，build回执应独立核。当前emitter即使Core无trap也生成不可达abort stub，因此不能声称object无abort符号。

根已授权冻结后静态编译；本包计划只retain/context/admit/emit object，不加载、不VM/native数值调用、不evaluate、不adopt/rollback/lease。后续build记录与不可变source分开，numerical actual始终null。32fixtures是未来根执行集合；source proof、编译、SMT和有限测试各自范围不互相替代。
