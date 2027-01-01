# NDU u512 Core 独立整数源码审查

## 结论和边界

整数算法、独立有理参考和固定病例构造的静态设计通过。本审查不是 SDK owner、执行环境、Root admission 或科学执行许可。所有对象的完整 bytes、SHA-256 和 immutable blob 见 SOURCE_IDENTITIES.json。核心对象为 292299 B Core、16122 B 作者源码、9036 B Fraction 参考、5021 B 固定病例源码及 11027 B 修订证明 b9276fa76c6c2bc31f9603504f59b89776dfc3c7a1b60448436c0ea62c6fefad。旧证明原字身份保留。

审查只读文本和 JSON 结构，没有运行作者程序、病例构造器、Fraction 参考、官方 parser/verifier、编译器、VM、native、SDK、模型或收益计算。结构检查不替代官方 Core 类型、效果、借用和 lowering 资格。

## 有理公式与符号

wire 符号位 s∈{0,1}，数学符号 σ=(-1)^s，增益为 σa/gden。不能将 wire 0/1 直接乘 a。修订证明的增益和 N 公式已修正，Core 与参考原字未变。s=1 且 a=0 被拒绝；输出零分子规范为非负。

全局比较 L=k²c²e、R=ell²(c²e+b²d)。局部令 A=dw+ve，比较 L=k²c²A、R=ell²(c²A+b²vd)。各分母和 k 为正，平方交叉乘与非负平方根上界判断等价。局部公式确为 1+β²V/(1+V/Δ)。真实父/子、代理父/子四个 law 的共同方差范围仍是外部前提。

D=gden·ell·f0·f1·u0·u1。N 是报告增益减 κ 上界乘两误差、再减两评价误差的未约分整数分子。MD=D·mden，MN=N·mden−mD。strict_margin 当且仅当 MN>0；等号是算术完成但不接受。Core 与 Fraction 参考一致。

## 幅值界与整数乘法

取 U=2^64。局部比较右侧小于 3U^6；每项增益或误差小于 U^6，四误差和小于 4U^6。负增益加入误差后小于 5U^6，最终 abs(MN)<6U^7<2^451。逐个相乘的非零前缀按因子数独立有界，不用未来零因子掩盖先前溢出。8 个 u64 幅值 limb 足够；符号独立，不借用 signed i512 范围。

mul_u64 取 B=2^32、k=lo+B·hi。每步两个 checked 乘积 x·lo 和 x·hi 都小于 B²。low<2B、middle<3B，局部加法安全。必要 carry 不变量是：k>0 时初始 carry=0<k，若 carry<k，则 xk+carry<Bk，故下一 carry<k<2^64，从而 high<B。仅凭 middle 的粗界不能证明最后这一步；修订证明已给完整归纳。k=0 时 carry 恒为 0。

get32/put32 只移位 0 或 32，保留另一半字；逐低位覆写不破坏未来高 digit。16 步末 carry 非零返回溢出。声明输入域的全域界保证正常算术不会触发该防线。

add512 的两个 carry 不能同时为 1：第一次溢出时 wrap 结果至多 2^64−2，再加至多 1 不会第二次溢出，OR 正确。sub512 同理，第一次借位的 wrap 结果至少为 1，不会再小于至多 1 的入站 borrow。正常减法均先比较，以较大幅值减较小幅值。cmp512 从最高 limb 向下比较。

## 写集、状态和完整输出

输入必须恰为 200 B，输出恰为 704 B。格式门在第一条输出写之前完成。最后输入 u64 起点 192，最后输出起点 696；初始化写 88 个 u64。10 寄存器从偏移 64 开始，各占 64 B；辅助函数用一个 mutbuf 加精确偏移，不增加两个重叠 exclusive loan 参数。

有效性依赖正式 ABI 的独立、存活、合法缓冲和受控入口；不证明任意裸指针安全。格式拒绝保持调用者输出原字。参考的状态 1 期望 bytes 另以约定 0xA5 哨兵为初值；不能将它误读为 Core 自行填哨兵。

正增益时 P 为增益幅值、E 为四误差和；负增益时 P=0、E 加原增益幅值。比较后相减形成 abs(N) 和 Nnegative。N<0 再减非负 margin 必为负；N>=0 按比较形成 MN。零均为非负。

完整确定输出已对照参考：R0/R1 为 κ 的 L/R，R4=D，R7=abs(N)，R8=MD，R9=abs(MN)，R5/R6=P/E；成功 R3=0。成功 R2 在 N>=0、MN<0 时为 abs(MN)，其他为 mD。κ 拒绝 R2 为 b²d 或 b²vd，R3 为全局 0 或局部 A，其余增益寄存器零。残留也是版本化完整字节合同，不能只比较接受位。参考按 Fraction 和闭式公式组装 704 B，不模拟 limb loop。

状态 0 只说明 κ 合格且算术完成，strict_margin 可 false；1 是格式/域拒绝；2 是 κ 不足；3 是溢出防线。trap、超时、异常、未知终态均不等价于这些成功。失败中间缓冲不得被继续当作已核算术结果。

## 静态 Core 映射与有限资格范围

实际 JSON 为 10 函数、52 块、805 静态 op。静态结构检查未见块内未定义参数、重复 SSA、分支或调用参数数目不匹配。各函数 op 数为 10/3/12/14/21/26/26/17/42/634。主入口格式、全局/局部比较、增益和 margin 符号、finish 及拒绝路径与作者源码对应。没有 u128 指令，也没有 Python 数值函数被称为 native。

活动计划仅原 16 请求，SHA f68bbd965c5b46f27f1e6c426e1f1d0aef309dc0be58557570722053f5db1979。预计 encoder 16 次尝试、9 返回、7 宿主拒绝；9 packet 中状态 0 为 7、状态 2 为 2、状态 1 为 0。宿主拒绝不是 native 格式拒绝。负零、畸形 wire 和全输入域动态覆盖不在本轮有限计划；源码证明不能写成已执行测试。旧额外 29-case 构想为未执行历史。

同 artifact 作 baseline/candidate，9 cases×2 roles 预计 18 VM case、18 native call，warmup=0、repetitions=1。emit 一次、encoding check 真实重编译/链接一次，预计 2 编译；无 adopt/acquire/invoke_lease/release。以上是计划，本审查对应执行数全零。

标准 borrowed workload 比较完整输出的长度/SHA，保存完整独立期望 bytes，但 evaluate 路线不回收实际 native 缓冲原字。不能将期望 bytes 称作实际 native bytes custody。

Core 大于 inline 65536 字符，应沿正式 path artifact+预期 SHA+授权 root，不能扩大原 profile 或削减源码绕门。完整 driver、owner、环境、freeze、原16输入与 Root admission 尚须另审。本审查不估计 epsilon/eta，不证明真实 law 或候选收益，不放宽 stage/CAS/AlwaysRestore，不授生产权限。
