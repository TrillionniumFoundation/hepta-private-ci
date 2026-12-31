# Unit9 块内复用候选：独立静态审阅

全文读取 transform_local_cse.py（4308 B，SHA256 c347fa6fb780bf63a9ac4961381f11da990065d7e341ff89991a524ae501bccd）及 check_cse_candidate.py（8026 B，23f7453e7ef147f995fee941f204a21874a87537ff75aa071671c5803762b78d）。正常 H 完整读取返回的独立文件 SHA 与通知相同。本审查没有执行 transform、结构 checker、官方 HIA verifier、编译、native 或 Gram。

## 固定原 Core 的语义结论

原 Core 被硬绑定为293523c2ad22ae8a197968c20dad76cc1d8829ad5cb52137ad6fa375f66a711f。对已读模块声明的纯整数语义，未发现局部复用的阻断错误；不声称本审阅重新读取了全部 NODE_MAP 或核过官方后端。

每个块重新建立 seen/aliases/types，不跨块复用。const 键保留类型和完整 attrs，仅接收真实 int 且 abs≤2^53−1；checked mul 键保留同类型、有序 SSA 实参及完整 attrs。代表必须是同块更早保留的节点，首次 checked mul 不被前移或删除。

首次 checked mul 若成功，两个不可变 SSA 标量不变，则同类型、同实参顺序、同 attrs 的重复乘法不会新溢出；若首次溢出，两版本均在原位置停止。中间可以有其他副作用，只要它不改变 SSA 标量；这里不复用内存读取。所有 buffer/load/store 与其他资源操作保留原次序，只有实参改为已证明相等的代表。

终止器的 condition、边参数和返回值同步替换；块参数、函数/module 头和控制流保持原定义。

## 独立结构 checker 的界限

checker 不只信任 REUSE 标签：逐项要求原/候选 byte identity、每个原节点的一条对应、同块更早保留的代表、相同 opcode/attrs/类型/有序实参；其他节点必须逐字典等于原节点经别名替换的结果，不能插入节点或删除未批准的操作。它还检查候选 SSA 定义先于使用、局部名称唯一、checked mul 类型、branch bool、边目标/参数类型和返回类型。

这些是固定原 Core 上的结构对应检查，仍以原 Core 合法性为前提，不是任意输入 Core 的完整语言验证器。原作者的1227→985（220 const、22 checked mul）和四项恶意变更拒绝是已有结构结果，本审阅没有重新运行它们。

静态语义结论不包括运行时间、fuel/配额触发时刻、frame布局、代码大小或后端 refinement 等价，也不自动替代新 native/ABI/canary/成本资格。发布者另行报告的后续76 native/44 bigint执行及其负成本结果不在本审阅实测范围，本审查没有重算该实验。

审阅范围：两份固定源全文；没有重读323672 B NODE_MAP，没有新科学调用，没有给总体加速或生产采用结论。
