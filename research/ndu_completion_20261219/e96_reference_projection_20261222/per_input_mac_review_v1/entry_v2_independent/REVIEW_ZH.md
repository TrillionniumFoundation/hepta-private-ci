# MAC 顶点薄入口 v2：F1 限定复核

绑定 SOURCE_MANIFEST.json 2264 B / 041f684435bfb88519bc95651de06f50886265ac6d6e86045d44d909d6546cc2。12件完整全文首末相同；未 import、解析AST、执行算法、读取NPZ/gzip数据、派发H或修改候选。

## 结论

已闭合 v1 独审 F1；未发现这次最小修订的新确定阻断。原 v1 及其独审保持不变，核心数值审阅仍按既有报告的范围。

- run_mac_vertices.py 236行起捕获末次 deadline 异常并追加 cleanup；只有原 primary 为空时才设为首错。原科学或IO错误不会被新 TimeoutError 替换。
- progress 仍包含原首错、两类算术账本、已返回输入/输出费用；失败 RESULT 使用原 Metadata 的8MiB累计预留与create-only写法。
- deadline_failure 分支写入失败RESULT后仅输出 passed=false/complete=false/final_inventory=null 并 return1；不继续算法、成功库存或任何新阶段。若失败证据本身写入失败或硬H截止先到，仍真实不完整，不声称保证全部内存可恢复。
- 成功分支未改：原16文件精确集合、192MiB/32件总库存、完整SHA回读、含RESULT/MANIFEST的最后扫描，以及stdout后880秒门仍在。
- 840/880/900秒、原33输入/66首末读、512MiB Book、原引用/输出所有帽、唯一未执行key与run根均未变化。

## 完整差异核验

主入口 15875 B / 8f87477da9879d24a8f6857bc97a2791d0db1f01fc87217f03ebf94570c88642。
V1_TO_V2.patch 2855 B / 24014381d2cc32e18b77b3efc2c0ad4537337abcf8cab7f015c1fda9aef64677。
字节重构确认：入口仅自身v2路径、原裸截止的锁存和失败RESULT后的非零出口三处变化，无其它运行差异。mac_vertex_output.py、DEPENDENCIES.json、AUTHORIZATION_TEMPLATE.json、RESOURCE_PLAN.json与v1逐字相同；请求仅入口路径变化，文稿/分组/清单相应更新。
这是只读静审，不是实际完整构造、运行时身份或900秒内完成的证明；实际唯一请求与H终态仍由Root独立派发和回收。
