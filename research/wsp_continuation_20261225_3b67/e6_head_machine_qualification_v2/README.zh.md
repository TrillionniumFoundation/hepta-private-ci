# E6 机器包络：一次合成资格入口准备

当前未执行。`module/` 两文件与原冻结机器包络及12方法样例逐字相同；actual NumPy/BLAS 注册表仍为空。新增的 `QUALIFY.py` 只提供有界执行、准确计数、失败保留和 before/after 源身份检查。

执行前必须另有根代理批准，绑定本目录 REQUEST 与 FREEZE。运行目录 create-only，同 key 不能自动重试。外层命令使用 timeout30秒及3秒 TERM 宽限；子进程限制一个已有 CPU、nice19、AS256MiB、CPU10/12秒、alarm20秒、单文件4MiB。最终写盘在内 alarm 之外，仍受外 timeout 约束；只接受外层可信 exit0 且最终结果/清单完整的成功。

预声明12方法/61顶层 API调用、全部嵌套 API 计数与异常分类见 `EXPECTED_EXECUTION_COUNTS.json`。实际计数必须逐字段一致；首个失败保留，不回填 expected。原条件程序“三行291 RN”没有被加入实测计数。两个顺序参考共194次 RN；213个 round入口中另外17次数值尝试、2次合同拒绝分别记账。

新增宿主探针只含七个有限 Python 原字编解码、一次固定浮点差诊断；其提取误差与额外舍入项见 `PYTHON_WORD_EXTRACTION.zh.md`。它们不读取实际 NumPy、weights、TRAIN/TEST，不给 actual profile 资格。所有 model/Core/native/fit/PMF/参数写入计数必须为0。

产物包括原 unittest 文本、每个顶层调用及其嵌套计数、完整异常分类、词探针实际观测、源前后 hash、资源观测和结果清单。若硬超时/进程异常使最终清单缺失，保留外层 stdout/stderr/exit 与已有产物，不从耗时推断执行量或伪造成功。

`COMMAND_PREPARED.json` 只存命令，不代表执行；`ROOT_EXECUTION_APPROVAL.json` 当前不存在。准备期间仅 AST parse 和字节校验，0 探针、0 样例、0 参考函数。
