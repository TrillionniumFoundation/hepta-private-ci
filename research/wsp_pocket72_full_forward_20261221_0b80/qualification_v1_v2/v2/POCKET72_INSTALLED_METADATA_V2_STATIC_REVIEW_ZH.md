# Pocket72 v2 五个安装包 METADATA 合同静态复核

审阅范围为 v1→v2 的两份 Python 差分、协议差分和 METADATA_SCOPE_AMENDMENT_ZH.md；仅只读文件与 AST，不导入目标模块、不访问 Pocket4、不调用模型或资源评估。

结论：未发现本次最小修订的执行前阻断。新读函数只接受源码固定的五个绝对 METADATA 路径，同时要求协议中的完整已观测 stat 身份、regular、UID/GID=1000、nlink=1、mode 恰为 0664、canonical 路径、长度不超过 65536、完整原 SHA，以及读前/读后 fd/path 身份一致。fd 在 finally 关闭。五个例外不能通过参数扩大到任意模型、源码或配置文件；原 read_bound 的私有文件门保持不变。

controller 逻辑变化限于 package_metadata 调用该专用函数，以及独立事件 v2 标识。原 capture、admission、科学输入、六次模型调用上限和资源预算未因本修订放宽。该结论只说明这五个已 pin 的安装元数据文件可在指定合同内读取，不证明整个 wheel 的字节身份，也不把元数据等同于实际浮点后端身份。

原 v1 的失败和 0 模型调用应继续保留；v2 是独立事件。新运行前若 inode、时间戳、权限、字节或 SHA 任一改变，当前函数会拒绝，不能静默更新 pin。源码固定异常仅用于安装元数据，不修改生产权限。

本次读取的版本：

- event_io.DRAFT.py：7229 B，SHA256 673a9c84956857cc2f870e338255d995f6d8718b9f6024d0043462b95ceb3b99。
- full_forward_controller.DRAFT.py：19495 B，SHA256 e33ffabe3507ac66e030efd2074d6aae769fbf7cd5d3cfe65e5bd7a2260474f1。
- PROTOCOL_DRAFT.json：13426 B，SHA256 6ed44fe815caf58b4d81c7f6a1ae926503bf72318f75d861291d86f7e8149e1f。
- METADATA_SCOPE_AMENDMENT_ZH.md：1916 B，SHA256 9f9ae075e27a9502084ff995b8284e461cae24f027b201574969c7d56056826b。

只作同行静态审阅；不代替根代理对唯一执行封套的授权。
