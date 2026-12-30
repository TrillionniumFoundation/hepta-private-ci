# b05 实际发布 setup 超时诊断

固定提交 `b05b25b1fd5481637bcc5d2122c0f88c82228bd7`，tree `07a27b662c6b43e68dc807b2ea6dc5eeb610bada`。本检查点只封存六阶段队列已完成的前两阶段；其余阶段结果不在本检查点内，不代表整个队列通过。

完整原 Cargo workspace 在用户 Mac 的既有独立工作树执行，保留 Cargo.lock、justfile、原 docs/modules/MODULES.json include。正常 Git cone sparse checkout 没有物化无关 research/experiments/tools 资产。89 个物化变化文件（82 个 codex 文件、7 个既有 cone 中的脚本/CI 文件）与固定 Git blob 一致；SOURCE.json 记录范围及完整身份。Git 提示 sparse index 可能因旧的未跟踪报告而展开，这不改变所验证的源树或 Cargo workspace。

## 真实结果

- registry 筛选：12/12 通过，200 filtered。匹配包含两个 sensor_core_registry 回归。深链 4094 个注册、总 4096 事件的回归通过，0.551 秒；整阶段 11.384 秒。
- learning-artifacts 完整 crate：210 执行，209 通过，1 超时，2 skipped。阶段 124.522 秒，nextest 122.988 秒，exit 100。新增同次快照复用、注册索引及 registry 状态等价性回归通过；完整 crate 尚未通过。
- 原 edge-bound case 通过，36.357 秒。
- 原 node-bound case 在原 nextest 两次 60 秒规则下分别于 60.019 / 60.026 秒超时。

## 超时所处阶段

失败测试：

`owner_service::tests::dependency_view::real_owner_dag_enforces_node_bound_at_256_without_recursive_stack_growth`

原 257 次真实 publication、256 节点容量边界及超时配置均未改变。新增的测试私有计时把准备请求与 owner.publish 分开：

| 尝试 | 已完成发布数 | 累计 prepare | 累计 publish | 累计 elapsed |
|---|---:|---:|---:|---:|
| 1 | 64 | 0.124939 s | 21.735429 s | 22.018986 s |
| 1 | 128 | 0.319016 s | 50.619200 s | 51.097507 s |
| 2 | 64 | 0.142096 s | 13.014347 s | 13.191094 s |
| 2 | 128 | 0.351434 s | 47.187950 s | 47.586090 s |

两次均没有打印 view_256_begin，说明超时发生在真实发布 setup，而非最终 256/257 view 校验。这里尚未区分 publish 内部的同步、存储、验证或恢复子阶段，不能由这些总计时直接断言某一个系统调用就是原因。

同次 cold-load registry 复用不经过此 setup 路径；Register/registry 索引优化也没有关闭该原生超时。保留原失败，继续定位真实 publish 成本，不增大时限来把失败改成通过。

## 原始证据

`02-learning-artifacts.log` 为完整 118,815 字节原输出，SHA256：

`389083a437b179d7d4d1ffe8ba62531ce62c68e7079b32f031a58d6d1ca0e5f4`

两个版本绑定的二进制块完整取回后，重新编码长度、SHA256 和 Git blob 均已独立校验。每阶段 JSON 保留原 argv、时钟、退出码与 tracked clean 状态；CHECKPOINT_SCOPE.json 给出六个原文件身份。没有删除或覆盖 1348 的旧超时证据，也没有执行本轮 final fix/fmt。
