# 审计事件语义的独立最小诊断

本目录仅运行了一次纯标准库诊断，Python 为本地 CPython 3.12.16；0 Model import、0 模型调用、0 数据 RNG、0 optimizer。它未在 Colab 3.13.18 上执行，不能替代该环境的验证。原 HMM 冻结源、原 FAIL、门限和全部预算均未修改。

Python 官方 [`sys.settrace` 文档](https://docs.python.org/3.13/library/sys.html#sys.settrace) 区分异常发生事件与返回事件；异常返回的参数可能为 `None`，正常函数也可以返回 `None`。该接口属于 CPython 实现细节，因此这里记录实际解释器版本和每个已观察到的 opcode。

## 本次实际观测

| 案例 | 原始事件 | 旧计数语义 | 有界分类 |
| --- | --- | --- | --- |
| 正常返回 42 | 1 call、1 return、0 exception | returned=1 | normal_return |
| 正常返回 None | 1 call、1 return、0 exception | returned=1 | normal_return |
| 函数内处理 StopIteration 后返回 42 | 1 call、1 exception、1 return | returned=0 | normal_return |
| 未处理 ValueError，由外层接住 | 1 call、1 exception、1 return | returned=0 | exception_unwind |
| generator yield 一次后 close | 2 call/resume、2 return/yield、1 exception | returned=1 | 不计入普通函数验收 |
| 同一 generator 两次 yield 后耗尽 | 3 call/resume、3 return/yield | returned=3 | 不计入普通函数验收 |

后一例还包括一次正常 `yield None`。因此，既不能以 `return` 参数是否为 None 判断异常，也不能把 generator 的每个恢复/挂起事件算作完成了一个函数调用。

## 修正设计及证据边界

受预算约束的 primary 和 auxiliary 函数应显式限制为非 generator/coroutine。保留每条 exception event，然后在函数退出时按该版本实际 opcode 判断：已确认的 RETURN_VALUE/RETURN_CONST 表示正常返回；本次实际观察到的 RAISE_VARARGS 及异常记录表示展开。其它形态返回 UNKNOWN_FAIL_CLOSED，不能无条件吞掉异常。

all-source 的 generator frame 另留 call/resume、yield、close、exhaust 原始事件及独立生命周期统计。不要把它们混进普通函数次数，也不要删除原事件来制造零异常结果。这是一个最小设计，不是覆盖任意 CPython 版本、异常处理器或生成器语义的完整实现。

该诊断严格证实旧计数定义存在一般性反例。本目录建立时，HMM 大包仍在回收，尚未看到其具体异常条目，所以此结果当时**没有被当作 HMM 失败原因的实证**。后续应独立读取原 audit、实际版本及所有原始数组，再给出具体原因；原 campaign 的冻结 FAIL 不会被这份诊断改写。

所有源、冻结 PLAN、原 stdout/stderr、解释器版本和原事件均在本目录保留。`RUN.json` 记录一次实际执行退出 0、wall 0.064475687 秒；这是诊断成本，不是神经模型预算。
