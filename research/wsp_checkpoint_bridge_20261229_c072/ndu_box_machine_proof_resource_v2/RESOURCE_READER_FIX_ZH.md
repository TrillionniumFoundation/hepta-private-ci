# v2：仅补包资源读取接口，仍待执行前复审

v1 已按协议 `3a2eb5533c10c5dd716cbe5a829e25a725e109fa0d6935e02e10635cd6351faa` 唯一执行，工具会话 89003 以 exit 1 结束。原 RESULT SHA `41fd96190f1b39be0cd651d6751748dc04e5dbfc8764306e4bd4fa835dde8da8` 记录 `FileNotFoundError: Can't open orphan path`。当时全部 82 项预核完成，但 solver 库未打开、query 为 0、被审 ABI 调用为 0。原文件、协议、源码与失败回执留在原目录，不覆盖。

固定 Z3 的 z3core.py 在动态库载入前，通过 Python `importlib.resources.files('z3').joinpath('lib')` 与 `as_file` 获取包资源路径。v1 的自定义源码 loader 只实现 create/exec module，缺少包资源接口。只读查阅实际 Python 标准库 `FileReader` 确认它需要 `loader.path`，并返回该文件父目录。

本版本只在 `proof_custody.py` 的 PinnedLoader 保存已声明的 `entry['path']`，对已声明包入口提供 `get_resource_reader`，返回标准库 FileReader；非包文件仍返回 None。资源直接位于已校验的原 Z3 包路径，既不下载、提取、复制库，也不改变库搜索环境。`RESOURCE_READER_ONLY.diff` 是该唯一可执行源码差异。

其余四份源码（Core 模型、机器模型、五义务编排、runner）逐字节与 v1 相同。原 Core/object/ELF、Z3 库与 Python 绑定、五个完整原始 u64 输入域、全部五义务、时间/地址空间/CPU/输出约束均保持原契约。改变的是新版本目录、输入声明中的该 helper 身份和出处记录，没有调整数学 family、样本、solver 参数或证明分区。

新协议显式引用 v1 原协议、实际失败结果及 82 项执行后输入末查。该版本的 `maximum_attempts=1` 指本版本至多一次；全任务此前已有一次导入失败尝试，绝不把它抹成“任务首次尝试”。runner 中 `retry_count=0` 也仅指本次运行不内部重试。

本文件写入时仅完成源文件复制、差异和 AST/摘要检查。没有导入新 loader、Z3 或 checker，没有新 SMT query，也没有调用原 ELF。必须由 root 读新协议及该差异后明确授权，才可执行新命令一次。若新阶段仍失败，保留原状态，不自动改环境、扩资源或重试。

DESIGN_ZH.md 保留原五义务与信任边界说明。上述新阶段不能把 v1 失败变成已完成证明；只有未来实际五项通过、期限及身份检查也通过，才能补上这个固定组件的独立模型精化。部署真实性、NDU 收益与模型质量仍另有边界。
