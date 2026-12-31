# Checked-mul 复用：失败语义与实际地址域

此说明绑定原Core 293523c2ad22ae8a197968c20dad76cc1d8829ad5cb52137ad6fa375f66a711f、新Core 2e8d026d9c01e6b6f9a2328ff1d5bd4a1960623b4fbc5498bab310cc4b4ef089、NODE_MAP 8bdca1d338cca719b40817227e175e821f0613db3745be8e7478dd10ea2c1832。它是源码证明，不标记为新增native trap实验。

## 任意同类型操作数的首trap等价

在一个基本块内，设保留的首次节点是v=mul.checked(a,b)，后续候选节点是w=mul.checked(a,b)，两个有序参数、输出类型和完整属性一致。a、b是先前定义的不可变SSA标量。

若首次乘法失败，原程序与候选都在该首次节点失败，后续节点和中间效果无法执行。若首次乘法成功，其结果已经证明落在同一类型范围，后次乘法不可能仅因相同算术输入而首次溢出，故以v替代w保持值与trap行为。中间资源操作顺序保持，任何中间或后续资源错误仍在原节点发生。

该论证不重新排序首次运算，也不复用buffer读取或资源token。恒值复用保留精确类型、数值与属性。它不宣称整个后端已获形式精化证明。

## 实际22个节点的域

四个复用位于unit53_shift_term的low_0..low_3。低段目标来自已检查where<8，where为usize；地址为(5779+where)*8。因此0≤where≤7，字节偏移≤46288，最后8B终点≤46296≤46656。所有首次地址乘法及随后的buffer边界检查都保留。

另外18个复用位于unit9_accumulate的add与subtract，每块9个。主入口按j=0..k−1、ell=j..k−1枚举紧密上三角，每row从t=0开始，每项t加1；k≤33使传入helper的t≤560。第q个limb索引为561+9*t+q，q=0..8，因此最大字节偏移44872，最后8B终点44880，等于规范前缀长度并小于46656工作区。

固定x86_64 backend的usize为64位；上述偏移远小于其上界。主入口合法路径不会以这些节点制造算术溢出。非法packed输入与ABI范围按现有门拒绝；不能通过导出或直接调用有前置条件的内部helper来制造“覆盖”。

## 新资格的覆盖标记

新候选继续完整24有效+42外部拒绝=66个主入口native案例，以及20个host拒绝。核值、packed高/低32状态、全input allocation、output宣告范围外所有字节，以及canonical/unused/zero/range/diagonal门。

checked-mul失败等价由首trap证明与逐节点SSA/见证检查覆盖。实际域界说明为何这些主入口有限cases不直接触发22个地址乘法溢出。协议显式区分证明与有限运行；不额外编译小见证模块，不增加native调用、不开放私有helper。

原qualified source、原SO、所有原成功/失败/成本记录保持。新Core必须通过自己的官方验证、build及新66项结果，旧66项不转借为新资格。
