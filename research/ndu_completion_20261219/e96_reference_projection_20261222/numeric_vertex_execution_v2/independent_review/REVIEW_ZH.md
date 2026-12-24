# 数值入口 v2：H 控制侧件元数据边界限定独审

## 结论与范围

完整静读 numeric_execution_review_v2 的 9 件，共 53,957 B，首末全文及 SHA 相同。按保存 v1 全文严格应用 V1_TO_V2.patch 的 9 个 hunk（105 行新增、22 行删除），结果逐字等于新 run_numeric_vertex.py。没有发现本次修订的确定阻断错误。

另完整回读 PARENT manifest、原三个业务模块、numeric core manifest 及原三个数值核，8 件均仍与既定 pin 相同。没有执行源码、import、AST、资格、数值 proposal、包含核、LP、模型、H 或 Git。没有 open/read/delete 任何 .hepta 控制侧件。名字及原显示 0B 来自作者 BINDINGS 引用的既有目录观察，本审不把它升级为新的现场 stat 证据。

## 1. 业务文件仍完整闭合

source_tree 从已 pin 的 manifest 推导业务文件及恰好必要的目录；相对名规范、非绝对且无 . / .. 分量。业务与控制名字不得交叠；每根合计最多 64 文件项、16 必要目录、1 MiB 业务字节，每目录最多 80 枚举项。

只有 manifest 中的业务普通文件进入 Book，仍要求 nlink=1，按原 Book 全文、SHA 和开读稳定性检查。未知文件、未知 .hepta 名字、symlink、非普通业务文件、漏项和未知目录（包括空目录）均拒绝。没有 blanket hidden-file 或 .hepta-* 例外。

scandir / lstat 的错误直接向外传播，没有继承 os.walk 默认忽略 onerror 的边界。PARENT 只有 16 个、NUMERIC 只有 5 个精确常量名字有控制待遇；其他三个源码根无控制例外。固定 Path 选择该列表，不接受任意根或调用方模式。

## 2. 元数据与内容身份不同

控制项只 lstat，要求普通文件、size=0；symlink、目录、socket 和非空文件不能被忽略。记录 dev / inode / mode / nlink / uid / gid / size / mtime_ns / ctime_ns。没有内容 read/hash、open、write、unlink、rename 或 import。

当前规则没有伪造未知历史 uid / mode / nlink 的常量。首个真实运行观察将记录这些值，SOURCE_BEFORE 与 SOURCE_AFTER 整体必须相等。普通业务内容仍由原 manifest / Book 保证，source 返回值明确分成 business_files 与 H_control_metadata。

每目录枚举前后比较相同九字段，扫描异常、可见的目录替换或元数据变化均拒绝。此实现是有界首末和逐读检查，仍不能排除恶意并发改写后恢复的 ABA，也不是跨全部文件的原子快照。REVISION 已明示该限制。本审不声称工具私有内容或当前 stat 值已认证。

## 3. 原数值及业务算法不变

新入口保留 bootstrap、Metadata、runtime/modules、API 失败分支、全局 deadline、输出关闭与 stdout 后检查。差异仅为 source namespace、v2 根/key、PARENT manifest/publication 与同源资格绑定。

qualify_numeric_vertex、numeric_saved_calls、numeric_matrix_study 从固定 PARENT 导入，三件完整字节不变。numeric_vertex_work、numeric_vertex_proposal、dyadic_vertex_check 三核也不变。没有通过改变浮点提案、160-bit 包含、原 2048 行、均匀目标、epsilon、盒半径或确界分类来避开原失败。

AUTH 精确增加 parent_entry 正常发布证明；PARENT manifest 为 88ef58c69abcb3c7d9385dabca834d3d19bd1ba9532575fe64b7fdd95611598c。INPUT_PLAN、DEPENDENCIES 和 RESOURCE_PLAN 继续来自固定父源。自身发布字段须由 Root 实际填写，模板 false 不代表通过。

actual 只接受同一 v2 source manifest、parent/core/numeric/legacy pins、完整 25 outcomes / 45 APIs、close 无错及真实 H0/完整持久/双 EOF 的新资格。旧 v1 预检 H1 不满足该门。

## 4. 预算与原失败

新增第五根的全文读取进入原 Book。原 512 MiB / 4000 metadata reads、输入 128 MiB / 32 次、每 API 32768 bit / 700m、数值 2e9 预约、192 MiB / 64 输出帽均未提高。控制和目录 lstat 是元数据观察，不冒充 payload 读取或数值 scalar；本审未虚构实际 CPU / IO。

资格 H300 / work240 / final280 秒、1 GiB / CPU100；实际 H900 / work840 / final880 秒、4 GiB / CPU100 均保持。资格/实际仍要求完整 56/19 输出与最终 H 收尾。

Root 已报告旧资格 H 1a2a8e02214-d253-1e28b exit1，首错 closed_published_source_tree，runtime reads / numeric APIs 均 0；RESULT 4614 B / e5eba7b3028099d9af372c6c68be93b2446154c4f2f133a37ebb94475a37a455。v2 使用新目录及 key；代码/文档保留旧失败，不删除侧件，不改旧结果，不重新认领旧 H。

## 5. 未声称的事实

本审不证明当前 21 控制项实际 stat 满足新门；不替代正式资格、runtime 全闭包或数值实测；不把资源中断当数学不可行。“原目录显示 0B”与将来运行的真实 lstat 是不同证据。

没有要求更多科学重跑或扩帽。Root 可按新资格 → 保存结果/H 全终态 → 独立 actual 授权的原流程推进。未知新文件仍应真实拒绝，不能临时加入 wildcard。

## 固定身份

新 manifest：65cc3d7f1a7ccf1280f6ac8a9426f86aaec8126927fe62db6afce824eff75805（1492 B）。
新入口：3dc65a8ea2439cf149e9b5b664fdfadbc2736c189f67f6bcd09cc14c119a81b1（23,768 B / 439 行）。
完整 diff：243283693392a6092bca5842011f42699f81076b6a6178402678073c2eca4293（12,710 B / 213 行）。
全部本轮首末身份与不变源身份见 READ_IDENTITIES.json。
