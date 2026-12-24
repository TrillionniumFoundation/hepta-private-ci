# V3：真实解析链的最小修订
V2 源与请求保留，根确认未执行该物化器。V3 不改变生产 helper、两个 production patch、31 个测试方法、六份原 fixture 或既有预算。
独立静读指出，词法 normpath 不能证明实际 symlink 链仍在根内。例如 dir/x 指向 '.'，a 指向 'dir/x/../../outside'，每条文本的词法检查可以通过，而最终解析可越界。尚未读取固定父树，不能断言 17a779bd 实际含此结构。
byte_inputs.tree_identities 现在逐个 symlink 调用 resolve(strict=True)，要求实际目标是 TREE 或其后代，再核原 symlink stat 未变。循环、目标缺失和范围逃逸均拒绝。原词法门、完整路径库存、Git blob/文件 SHA、普通文件单链接门与全部 deadline 均保持。
该同一函数在全部 blob 已经物化后、任何 patch 前核 parent tree；patch 后再核；资格开始前和结束后也核，因此不只保护单个入口时刻。
代码差分只有该四行检查与三个固定 ROOT 从 V2 改为独立 V3。owned_command 和 core 16 件逐字相同；共17个执行输入原字节不变，3个准备模块改变。新 20 项 bindings、请求、路径与唯一 key 均绑定 V3。
不新增算法/模型或通用测试框架。当前仍 0 Git、物化、候选 import、AST、测试、HIA/Core/Native 调用。严格拒绝缺目标是明确的新 source-admission 限制，不能将被拒树裁剪后称完整父树。
