# 可变 Cell 索引门 V2：Root 完整静态审阅

全文审阅 33359 B Core、API、推导、准入义务、来源与冻结清单后，无必须修补的源码问题。状态仍为 SOURCE_ONLY：未调用安装版 verifier、VM、native 或模型。受审 Core blob f619eaf7537157478fdc7f97fe95be4dcb4eb3b9，SHA256 85f21fd7b72cf0617585d5d551ef32c2bf2026b4c56027f8e7b7c84c932785aa；去一个末尾 LF 后33358 B/SHA a3c8e04cf089c5278dfa853b4efb9dbf2726b2ee63ff2736ad920885972b9936。

## 源码与接口

新入口仅使用既有Core op及三个原样helper。两readbuf与两个u32期望代际的参数传递完整；三个helper规范片段与已运行旧fixed12源一致。Root另核全部冻结字节、4函数/27块/195源op、局部SSA输入和每条块边的参数类型。本作者级检查不是安装版whole-program verifier。

头部的8个u32读取都以至少32B长度为前提；N先限定1..64，再求32+520N并要求精确长度。代际低高两字分别比较，不构造不精确的JavaScript全u64。magic常量1196705360/3298889对应声明的8字节，版本2、维数128及零保留字均受检。

## 完整校验与数值界

record_index和coordinate分别受N、128界限控制。全部中心域及所有R校验完才到allocate；全部query校验/缓存完才到center_header。第一个球潜在命中不能掩盖最后一条非法body或最后query词。较早错误严格遵守API优先级，不能把数值query错误宣称总优先于body/generation错误。

中心word下标8+130i+j，经原loader按8B配对读取。N64末中心配对是33296..33304，末radius是33304..33312；query末端512，cache末端1024。N上界使usize布局计算不溢出。R由2^25左移30得到2^55，shift合法；中心≤2^25，距离差≤2^25，平方≤2^50，128项总和≤2^57，因此合法路径的u64 wrap算术等于数学算术。

合法负Q16先在u32中加bias，再扩到u64，次序正确。部分和只在严格大于R时排除闭球；完成128项则含等号命中。顺序固定，重叠时返回第一个index。这个确定性行为不代替外层分离、旧区域保持或更新协议。

## 资源与机器边界

正常有owner路径的query错误、hit和miss各drop一次；每次cache借用在跳转前loan.end。分配失败路径drop返回的空owner，沿用既有buffer.try_new合同；本轮未注入实际资源耗尽。入参只读借用不写、不drop。

混合借用/标量ABI和2buf+2u32的6个SysV词适用性由已保存wrapper源码支持；实际安装版仍须正常准入、emit和新的有限执行。外层uint64 ABI状态必须先检查，再解释下32位Core错误码。源码正确性论证不包含全ISA refinement、任意caller内存生命周期或owner发布事实。

## 后续执行范围

合法N64 body的hex单字段66624字符，确实超过当前65536 inline门。现有capture根仅有摘要，尚未获得实际路径。可以冻结小N字面资格并按其实际覆盖报告；不能把它升级为N64已经运行，也不改变profile来掩盖运输缺口。新的namespace、完整预期和实际调用数量必须在第一次运行前另行冻结。

完整原source准备tree为bf7262afb0b003f4ed349ec3377bb8bb923b0e00，旧fixed12与其194项实际检查均保持原样。
