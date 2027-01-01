# 真实 147 投影 V2：仅启动器依赖与资格来源修订

本目录准备了独立 V2 封套，尚未复制到远端，尚未派发任何 V2 head、projection、DP 或模型事件。原 V1 已明确 durable failed1，head started/completed 均为 0；原 stdout、stderr、STOPPED 与固定源码共同证明错误发生在首次 `ast.unparse` 的导入，早于 `real_pipeline.run`。原 key、锁、源与失败输出均保留。

## 供父审的完整文件

- `frozen_review_v2/REVIEW_INDEX.json`：19 原源文件的旧、新身份与 18 件原字不变清单。
- `frozen_review_v2/RUNNER_V1_TO_V2.diff`：完整启动器差异。
- `frozen_review_v2/PROTOCOL_V1_TO_V2.diff`：完整封套差异。
- `frozen_review_v2/REAL_PROTOCOL_FROZEN.json`：独立事件与原失败证据的精确绑定。
- `frozen_review_v2/PROPOSED_ORIGINAL_REQUEST.json`：尚未派发的唯一启动请求。

新启动器只有三类变化：在封闭 open hook 前显式导入 Python 3.14 的 `_ast_unparse`；严格限定到这一个原源文件的资格身份修订；独立 V2 的事件和审批状态名称。Python 3.12 不执行该导入，避免引用它没有的模块。数学、decoder、数据、alpha、预算、原源、最终质量门与 `event_io.install_scope` 均逐字不变。

## 原合成资格的严格复用范围

原合成 RESULT 的 19 源文件轴和字节身份先完整核对；新协议逐字列出旧 `run_real_once.py` 与新 runner 的身份。运行时要求资格与新协议的名称集合完全相等，旧 runner 必须等于明确的 original pin，新 runner 必须等于明确的 amended pin，二者必须不同，另 18 件必须逐字等于原资格。不存在任意文件名、任意新 hash 或缺失条目的通用跳过。

这保留原合成对不变科学核心的证据；它不声称原合成执行过新启动器。新启动器依靠独立完整源码审阅及后续唯一真实事件自身的日志，不重跑原合成来覆盖先前失败。

## 已观察的依赖与有限审阅范围

实际 Python 3.14 `ast.py`（25,479 字节、SHA256 `5ea9a796353544bea0d706153516f04ef3d92be305d15a73238403837d77e34c`）在 `unparse()` 首次使用时导入 `_ast_unparse`。已完整只读取得后者原字（40,422 字节、SHA256 `2c477f40fe644f8e8454e8af97aaf3de90579bdce5ddfe597f29d3012d10443f`），逐 AST 检查仅有五项顶层 import：`sys`、`_ast`、`ast.NodeVisitor`、`contextlib.contextmanager/nullcontext` 和 `enum.IntEnum/auto/_simple_enum`，没有函数体内的新导入。预加载会在 hook 前完成这些依赖。

原 runner 已显式 `import numpy` 与 `import numpy.linalg`；实际 NumPy `linalg/__init__.py` 直接导入 `_linalg`，原 core 初始化也导入 fromnumeric、numeric、shape_base 与 _methods。读取了这些已使用入口的固定小源码，没有为启动修订调用任何 NumPy 分解或新增模型运算。部分较大源码读取受 SSH 关闭影响，保留原读取失败与已收到片段，不把片段当全文件审阅，也不扩张到无关目录。此修订只解决已经实证的 `_ast_unparse` 依赖；没有宣称证明所有 C 扩展或任意未来错误分支均不触发延迟依赖。若另有访问，原封闭 hook 仍会拒绝并保留失败。

接续摘要提到一项 source-only 查询，但本地未找到原请求，且临时 store 已清空，无法确认是否提交。没有重建或重放该查询；一次只读分页恢复返回 source-time-budget exceeded，原错误保留。新修订的模块身份来自独立完整只读文件返回，与该未知查询无依赖。

## 资源与后续边界

保留原 180/181 CPU 秒、768 MiB AS、220 秒 alarm、240 秒外层 KILL、H 270 秒及 1 GiB、单核 nice15、64 MiB 总输出／1 MiB 终末预留。V2 root 与 key 完全独立，但没有新数据或扩大任何科学资源帽。准备脚本仅复制原字、SHA、AST parse/compile，不导入目标模块，不打开世界数据。

必须先取得父节点对这份精确协议与完整 diff 的批准，才可 byte-stage 并启动唯一 V2。原 V1 失败已另行 Git 保存；它不被 V2 覆盖。
