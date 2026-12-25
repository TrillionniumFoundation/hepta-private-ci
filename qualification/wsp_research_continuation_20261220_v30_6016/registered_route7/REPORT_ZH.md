# 已注册原版本 stage-inspect：七项新增功能测试全部通过

本次只执行一次冻结的本地资格入口。七项新增测试全部通过；旧 15 / 7 / 6 项和先前 phase sink 的 11 项均未重复。没有初始化真实 SDK、网络、账户或科学代码，没有修改生产源或 registry。

## 实际结果与资源

| 项目 | 原始回执值 |
|---|---:|
| 唯一 child 启动数 | 1 |
| child / parent tool exit | 0 / 0 |
| 成功 case / 预定 case | 7 / 7 |
| error / failure / timeout | 0 / 0 / false |
| child CPU | 4.094165 秒 |
| Popen 至观察到退出 | 5.111562076 秒 |
| parent 独立 CPU | 0.179139622 秒 |
| parent 总墙钟 | 5.283978341 秒 |
| child 峰值 RSS | 33,181,696 bytes |
| CPU soft / hard | 5 / 6 秒 |
| AS / wall | 256 MiB / 15 秒 |

保留原 affinity 0–8 与 nice 0，没有为通过测试调整调度或预算。完整 stdout、stderr、实际 profile、ROOT_REVIEW、parent 工具终态和来源 pins 均保留。源码在执行前后逐件一致。

## 通过的七条新路径

1. 原 observer 仍拒绝错误的当前 runner；新的 resolver 找到完整已注册历史 release 后，原 observer 的四次只读对象检查成功，原业务状态不变。
2. 当前 runner 采用同一严格注册验证；提供给 observer 的视图没有 Engine 或可构造 Ledger。
3. 原 runner 未注册时拒绝，不回退到 current。
4. 历史 release 中非 runner 源码变化也在 provider 前被拒绝。
5. 账户身份不符时拒绝。
6. 完整注册但未审阅的 adapter ABI 仍被拒绝。
7. 验证期间 registry 字节改变时拒绝，不重试。

全部测试运行真实 pinned native 路由、完整 release/source/解释器验证与原 observer。账户、profile、账本、解释器文件和 provider 都是显式 synthetic fixture；代码 sentinel 从未执行，runner 仅被读取和 hash。

## 完整证据

固定准备目录是 `phase_sink_registered_route_functional_preparation_v1`，READY SHA 为 `df96673ef1ebb0373386bcd968a99782d305f1e744321941dd6793cdf756fd4f`，共 43 件 pinned 输入、731,157 bytes。Root 对完整方法、协议、两入口、新 resolver、diff 和七个测试逐字审核；审核 SHA 为 `8bbfbb97b91c5126f6e58407a60830d592c9d9a55501222315828b6dd33c8dd8`。

原 session 86090 已取得终态 exit 0。执行目录 `phase_sink_registered_route_functional_execution_v1` 保存 21 条 STARTED / FIXTURE_RETAINED / TERMINAL 记录，七个 fixture ZIP 合计 364 件原内容文件、5,721,091 bytes。每份 ZIP 都有完整逐文件 SHA manifest；独立只读数据复核已经检查全部原件、原工具输出与 receipt 逐字一致。该复核没有导入 target 或再次运行测试。

RESULT SHA 为 `1c3ce3bbb4c58b5ac5d911c158ad6a99e6fc8036a03b3aaef2f92a60fe48898e`。CASE_ACTIVITY SHA 为 `42651fc44cd4ca0442942ef7942703b12fa12f2a0fe7024225184f3d3e6023cc`。完整包包含所有 frozen source、完整原输出、fixture ZIP、原批准与只读验收器，便于独立复核。

## 结论范围

这证明固定源码在本地隔离 fixture 中的七条新增注册路由行为通过。它不证明真实 SDK / Colab private-input 阶段已经恢复，不安装新版本，不修改旧 unknown 请求，也不把 SAME50 的后续正常观察恢复解释为最初 SQLite 异常原因已知。

下一步是准备正常的新 job release 与 control 的完整注册/CAS方案。两者必须使用独立目录，并在同一个 schema-2 候选 registry 中绑定。所有历史 releases 保持原样，旧任务继续按原 runner 路由；新阶段 receipt 只为未来真实发生的新任务记录事件。
