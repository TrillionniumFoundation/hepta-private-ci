# 只修正五个安装包METADATA的前置文件合同

原v1事件 `1a29c8938a8-d253-8765` 保持 failed/exit1、0 Torch/模型/lease/资源assessment。它的组合文件门在package_metadata处失败，不能重新分类成内存不足或模型质量失败。

经根授权的独立一次身份观察 `1a29c8d5ddf-d253-87d2` durable0，五个既定METADATA均为regular、UID/GID1000、nlink1、mode0664，且size与完整SHA全部匹配原冻结版本。唯一不满足原通用读函数的条件是group-write位。该调查没有读取资源、加载包、修改权限或执行模型。

新 `read_installed_metadata` 只接受源码中列出的五个精确绝对路径，并要求本次协议中保存的完整stat身份（dev/inode/mode/uid/gid/nlink/size/mtime/ctime）与当前fd一致。它另核UID/GID1000、nlink1、mode严格0664、regular、canonical路径、64KiB帽、读前/后fd与path同身份、完整原SHA。不存在允许任意文件group-write的参数。

通用 `read_bound` 原函数AST未改；source、guard、模型child、输入和配置仍使用原私有文件要求。没有chmod、chown、移动安装包、改site-packages或变更生产配置。METADATA证明仍仅版本身份，不能当作整个wheel或实际浮点实现的全字证明。

controller唯一逻辑替换是package_metadata调用这个专用函数；另两处事件常量、协议/输出路径改为独立v2，避免覆盖v1原失败。原capture、原admission及三行输入计划逐字相同，model max6、2CPU/6GiB、原8GiB守卫、180/210秒、全部输出和no-op规则不变。没有新样本、参数或阈值，也没有读取任何模型结果选择此修正。

本目录仅准备新事件，尚未执行。完整diff、原冻结协议、原终态和身份调查原结果随目录保存；正式freeze只在本修订获审后进行。v2若继续失败仍保留，不能重写任何旧结果。
