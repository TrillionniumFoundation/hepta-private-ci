# v5 typing 类别名来源修订

唯一新执行身份为 wsp-bd719729-same12-matched-execution-v5-typing-alias-r1。原 v5 冻结树 1e97266f79c916fe98deb12350082d943d7461f2、SOURCE_FREEZE SHA ead0324e186b065483a2e45dfcc550885414f4dc7853557ca50e5ae9a59f7e71 及实际失败均保持原样。

## 已观察的原因

原工具 chunk fdf00a 自身 exit 0；其原 stdout receipt 明确记录 metadata 子进程 exit 1、0.5973861230013426 秒。失败字段为 METADATA_OBSERVED_RUNTIME_QUALIFIABLE；未知来源仅 typing.io 和 typing.re，科学 worker 未启动。Root 已将三份原件与原始外层返回保全到 failure tree 07107c18e7707cf327a8602b79b6acd2020b0c1b。

实际解释器为 CPython 3.12.16。原 RUNTIME_BEFORE 将 typing.py 绑定到 118836 B / SHA256 be92d60fb8382bb29ead21c128825d7c96d0e8c915b44f840791e49f5a8d554c。只读源码明确用 _DeprecatedType 创建 io / re 类，设置类名后把同一类对象登记进 sys.modules。它们没有独立模块文件；其代码来源是已计入运行时文件表的 typing.py。

## 最小控制改动

source/runtime_probe.py 只为这两个全名增加严格来源分类：typing 必须是实际 ModuleType；owner 的 file/spec origin 必须一致且文件字节/hash 精确匹配上述实际版本；metaclass、注册对象与 owner 属性的 is 身份、class name/qualname/module/MRO、__all__ 和全部导出对象身份全部核对。用 type.__getattribute__ 读取类型描述符，避免 _DeprecatedType 的弃用警告路径。名称字符串本身不能获得豁免。

验证成功后，module_origins 为别名保留明确的 owner 文件身份及类别名记录，文件仍加入完整 runtime manifest。其他 unknown origin、未知动态科学库、任务源码排除规则以及 before/after 身份等值门全部原样保留。此处没有放宽为允许全部无 __file__ 对象，也不新增任意 ignore 列表。

另一 Python 改动仅是 source/control.py 的 KEY 换成新身份。source/entry.py、owner/worker、所有科学函数与27模块中的其余25个 Python 文件保持原字。新源、freeze、runtime expected、review、admission 与所有 once 路径必须重新绑定；这不是自动重试旧任务。

## 执行边界

此次只写源码、原件身份、确定性 ZIP 和 AST/compile-only 验证。没有导入或调用 task、runtime_probe、metadata entry、Fraction、图例、QP、RNE、BP、C.score 或模型。Root 的新 metadata exit 0 与独立增量源审仍是后续准入前提；当前科学许可为 false。文件 hash 与词法/AST 工作不等于运行实验。
