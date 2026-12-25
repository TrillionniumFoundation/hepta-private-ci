# 真实 147 投影 V1：模型调用前的依赖加载失败

原唯一 H job `1a29c97be3e-d253-88de` 已明确进入 durable `failed`、exit1，非 UNKNOWN、非超时、无自动重试。完整 stdout 为 169 字节，stderr 为 1,473 字节，两个流均 EOF、无截断且与 status 的 seen/stored 长度一致。原 request key 是 `wsp0b80-real147-projection-once-v1`，request digest `4efeb5945971515dc6e4cf8388e9699c374415fe1613b0ba82b102452623a8b5`；原请求、start、status、全部日志已保留。

冻结协议仍为 `67f2a080950a0721126877de8fa8dc9705dc2082f3cd9fcc94775b068b38d3d7`，源和限额没有修改。实际环境 profile 为 1,547 字节、SHA256 `184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8`，与原 producer 完全相同。

## 原失败位置

`run_real_once.py` 在安装封闭 open hook 后构造 `CachedProgram`。其构造函数验证原 AST 时首次调用 `ast.unparse`。ROG Python 3.14 的 `ast.py` 将 Unparser 放在独立模块并延迟导入；读取 `/usr/lib/python3.14/__pycache__/_ast_unparse.cpython-314.pyc` 时，原 hook 正确拒绝了不在白名单中的路径。

已独立只读核对 ROG 实际 `/usr/lib/python3.14/ast.py`：25,479 字节，SHA256 `5ea9a796353544bea0d706153516f04ef3d92be305d15a73238403837d77e34c`。`unparse()` 在 `_Unparser` 未定义时执行 `from _ast_unparse import Unparser as _Unparser`。该标准库版本差异没有出现在 primary Python 3.12 的原合成资格中；不能把合成通过解释为真实启动器所有依赖已经预热。

## 严格的未启动边界

原 STOPPED 保存 `stage=input_binding`、`head_calls_started=0`、`head_calls_completed=0`、`current_case=null`、`current_state=null`。异常位于 CachedProgram 构造的第一次 AST 文本验证，早于 `real_pipeline.run` 调用；因此原 baseline `forward_all`、sparse oracle、projection、候选物化/精确资格及 occupancy 全部未开始。

这项结论依赖固定原源码控制流、原异常栈和 durable 回执，不仅依赖某些文件缺席。ExportInputs 构造已读取已 pin 的导出清单、RESULT、CASE_INDEX、参数绑定及两个小 body，但尚未调用 `.case()`，没有读取 H48、OWN_SAFE_INPUTS 或执行原 head 算术。profile 中的环境代表性运算仍计入真实 CPU，不能把整个进程称为完全没有执行浮点运算。

原输出三个文件共 5,422 字节，已完整读回：

| 文件 | 字节 | SHA256 |
|---|---:|---|
| START.json | 2,490 | `c39f7b451f3230b28d5c55494c795271fc3e296072090fb7649830089512661a` |
| NUMERIC_PROFILE.json | 1,547 | `184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8` |
| STOPPED.json | 1,385 | `90505fe2707faa75b8fb5c25c41b74c3674f32b1b3ee9a53ff7a25027aaeb359` |

CPU after-fsync 为 0.105008421 秒、wall after-fsync 为 0.180722852936 秒。模型质量尚未获得任何新结果。

## 后续修订边界

原 V1 源、锁、输出和 key 均不重放或覆盖。若另立 V2，允许评审的最小方向是在 hook 安装之前显式预加载 Python 3.14 的 `_ast_unparse` 标准库依赖；不扩大 scientific read 白名单，不变更原数据、投影方向、alpha、数学算子或预算。

原合成结果 pin 的 source map 包含旧 `run_real_once.py`。因此新的 launcher 必须有明确、冻结且经审阅的 launcher-only 来源修订，保留旧/新身份与完整差异；不能静默跳过现有来源一致检查。原合成和真实 V1 均不得为了消除记录而重跑。当前尚未实施或执行任何 V2。
