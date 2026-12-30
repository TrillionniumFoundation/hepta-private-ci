# 继承 bridge 的异常渲染边界（SOURCE_ONLY）

本项不改变本次 H0 与全部保存数值检查通过的事实。它没有在本次正常菜单中发生，同行没有执行 fault mock 或新入口。

固定源来自 owner blob `2fd432a1ed3f01e7ae482a8fa8269ab369dd0636`，其实际 Stage2 部署前后原字相同。

1. `source/ndu_bridge/native.py::NativeLeaves._failure` 先 append error object，再构造含 `str(error)` 的字典，之后才写 `self.first_error` 和调用 `self.e.fail`。同文件 `call` 的 catch 在 `_failure` 前也构造 `row['error']`，直接调用 `str(error)`。
2. `source/ndu_bridge/node.py::_error` 直接 `str(error)`。`NodeOwner._stage` catch 先调用它写 row/owner 字段，之后才 `meter.reject(error)`；`shared-work-reject` 和 `failure-journal` 的 later error 也经过 `_error`。

确定的条件失败路径：NodeOwner 接收的 work port 是显式可调用接口。若它的 `checkpoint` 或 `charge` 抛出自定义异常 E，而 `E.__str__` 又抛出 S，`_stage` catch 在提交 E 给共享工作/Failure 前可抛出 S。NativeLeaves 内部 analogous 路径同理。普通内置异常、本次固定 Work 和完整成功菜单没有触发这个条件；不把它改说为本次实际首错丢失。

最小后继方向（本包未实施）：每一内部 catch 的第一步向现有同一 Failure/first-object owner 提交原 E 与 traceback，再以受保护渲染填诊断；渲染 S 作为 later error，cleanup 各自继续；最终重抛原对象，不解除 poisoned/no-retry 围栏。只需要有限非数值 mock 回归验证 failing-__str__ + cleanup 双错与下一 cleanup 是否继续，不需 native/NDU/模型重放。是否实施由 Root 决定。

因此，本同行结论只接受原 65 次有限调用的观察结果，不补上“所有可插拔端口、所有异常对象与所有操作系统故障均完整保首因”的未经执行声明。
