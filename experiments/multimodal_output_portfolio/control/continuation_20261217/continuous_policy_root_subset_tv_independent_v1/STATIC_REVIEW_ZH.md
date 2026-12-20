# 静态审阅范围

主件 check_root_subset_tv.py 只用 Python 标准库，未执行、未 AST/compile/import。源采用892行内容加文件末尾保留空行，总893行。不可变 Git create/fetch 与本地全文相等。所有实际输入已存在后才固定26针，没有把 PENDING 当作正常科学结果。

## 关键点

- strict ROOT_NORMAL 的 files 条目只有 name/bytes/SHA/Git，没有 path；代码按 bytes/SHA 绑定 RESULT，未错误读取不存在的 path。旧 upper/transport ROOT_NORMAL 的 artifacts 则有原 path，三字段完整绑定。
- producer 的 RESULT、RECEIPT、stdout checks 快照先后不同，源码只核完整固定菜单相等和 checks 单调有序，不把合法封装计数差当失败。
- F32 state 的拆位直接得到精确 dyadic，不运行模型；数值系数的 binary64 ties-even 和 hex解析只用整数。
- 质量恢复符号为 y_flow += κ*z/scale；424列和目标在数值变换体系与原体系完全相等后才修复。
- unit upper 固定在旧 F[3200+j]，不能误把新增560行之后的位置当修复行。完整旧3624 F 与候选前3624 F 必须逐行相等。
- zero-support 不是只检查布尔字段；对全部实际 repaired z[3624:4184]要求精确零，截掉后重算完整旧424列、3624非负z和目标。
- 17/221184 只核身份和范围；不把它当旧/新 LP 对偶误差，也不在 bound 中加减。
- 三profile/九角色gap和C−A全部精确比较，Droot仅一次，Dinner不再扣。新lower从旧strict正常原件继承；不重新评价任何策略。
- 大型 public history 只原字节核验，不写到输出，避免旧 sibling320 v1 的1MiB封装失败模式。
- 单文件1MiB、总4MiB、stdin32KiB、原工作25CPU/40wall等上限都保留。源不使用 __future__。
- 通过接收器不等于 ROOT 完整正常接收；仍必须验收真实终态与全部8个输出字节。

## 代码复用与独立性

物理 catalogue、bounded rational、纯整数 binary64 工具来自之前已实际接受的独立 tangent checker；只作文字复用，不 import 其源。新的 rebuilt-system / dual / zero-support / gap 完整逻辑由本接收器独立编写。producer 与其他候选源全部仅作为 pinned raw bytes读取；源码没有求解器、模型、R或非线性函数调用。

这是作者静态审阅记录。没有把同伴之前的 subset Lipschitz 代数意见扩张为893行代码审阅，也没有预填任何本包运行计数、通过状态或输出SHA。ROOT需全文审阅后唯一执行。
