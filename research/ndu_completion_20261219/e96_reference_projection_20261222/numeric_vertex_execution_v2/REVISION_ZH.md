# 数值顶点入口 v2：业务源码与 H 控制侧件的明确边界

## 原始失败与唯一修订目的
v1 的真实资格 H 1a2a8e02214-d253-1e28b 以 exit 1 结束，失败标签为 closed_published_source_tree；当时还未读取 runtime、导入 NumPy 或执行任何数值 API。Root 已收齐三件原始输出，RESULT 4614 B / e5eba7b3028099d9af372c6c68be93b2446154c4f2f133a37ebb94475a37a455。原失败、原目录和原 key 保留，本修订不将其重写为成功。
只读原生目录枚举显示：v1 入口的 17 件业务文件均在，另有 16 个 H 自动保护侧件；numeric core 的 10 件业务文件均在，另有 5 个。BINDINGS 和入口常量逐字列出全部名字，不使用 .hepta-* 或隐藏文件通配放行。枚举未读取侧件内容，没有删除、移动或关闭工具持有的锁。

## 精确业务闭合与元数据边界
新的 source_tree 从 manifest 推导全部允许业务文件及必要目录。业务文件仍逐个由原 Book 执行完整字节、SHA、单链接普通文件和稳定读取校验。原 manifests、三个 numeric 核心及三个 v1 业务模块全部不改。
只有两个固定旧根中的 21 个精确侧件名被归入工具控制命名空间。这里只调用 lstat，要求普通文件、非 symlink、size=0；不 open、read、hash 内容、写入、删除或 import。记录实际 device/inode/mode/nlink/uid/gid/size/mtime_ns/ctime_ns，并纳入 SOURCE_BEFORE / SOURCE_AFTER 的整体相等门。
现有只读目录工具只提供名字及 0B 展示，未提供 uid/mode/nlink 等完整 stat；因此不编造这些值的历史 pin。运行时首末元数据必须相等，但不把未观察到的值写成已经验证。
未知额外业务文件、未知控制名字、未知子目录（包括空目录）、漏项、symlink、非普通业务文件及任何扫描/lstat错误均立即拒绝。新 v2 根和另外两个旧根没有控制名字例外。
目录遍历使用有界 scandir；错误向外传播，未继承 os.walk 默认忽略 onerror 的行为。每目录扫描前后核同一元数据字段，所有目录都必须是普通目录，业务允许目录集必须完整遍历。
以上是有边界的首末及逐读稳定性检查，不是跨全部文件的原子快照，也不能排除恶意并发改写后恢复的 ABA。实际科学期间这些来源必须保持只读；不声称工具私有状态的内容身份已被证明。

## 最小接线
本目录仅新增修订入口和说明；qualify_numeric_vertex / numeric_saved_calls / numeric_matrix_study 继续从固定 PARENT=v1 直接导入，PARENT 完整 manifest 也首末读取。DEPENDENCIES、INPUT_PLAN 和旧预算原文均从 PARENT 按原 pin 读取。
AUTH 使用真实 GitHub connector 发布字段，新增已发表 parent_entry 的正常 ref 绑定；自身发布身份仍由 Root 实际填写，未伪造子进程 exit 0。
qualification 与 actual 都换成独立 v2 输出根和 key。actual 只接受同一 v2 来源、原 25 outcomes / 45 APIs 全部完成的实际资格 H0 / 完整持久 / 双 EOF；v1 的预检失败不满足此门，也不能自动触发实际阶段。
原 bootstrap、Metadata、runtime/modules、期望负例、全局 deadline、输出关闭与实际 H 收尾责任保持。数值问题、原 2048 行、均匀目标、epsilon=1/512、eta=5、无穷盒、r=1/16、未来八步和原三核心不变。

## 原预算与新增元数据开销
每源码根仍最多 64 个业务文件加声明控制项合计、16 个必要目录、1 MiB 业务字节；每目录最多 80 条枚举。五个固定根、两遍快照，每遍最多 21 个控制 lstat，记录于原元数据容量中。目录和侧件元数据不是 payload byte reads，不冒充已计为数值 scalar。
新增第 5 个源码根为本小修订包；其完整业务读取以及 PARENT manifest 的显式读取都进入原 Book 512 MiB / 4000 次帽。没有提高输入 128 MiB / 32 次、算术 32768 bit / 每 API 700m、数值 2e9 预约、输出 192 MiB / 64 件或时间/RAM/CPU帽。
资格仍 H300 / work240 / final280 秒、1 GiB / CPU100；实际仍 H900 / work840 / final880 秒、4 GiB / CPU100。相同 25 outcomes / 45 APIs，完整资格仍 56 件，实际完整仍 19 件。
本源只作文本差异与身份审阅，未执行 import、AST、资格、数值 proposal、包含核、LP、解压、模型、AD、F64 候选、Native、SMT 或 H 进程。Root 审阅、发布并明确授权后才能执行。
