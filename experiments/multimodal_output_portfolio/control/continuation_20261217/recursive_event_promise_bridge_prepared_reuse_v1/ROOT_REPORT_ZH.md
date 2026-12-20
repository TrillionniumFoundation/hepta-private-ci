# Prepared-reuse 的首次实际结果

冻结 source、INPUT 与 PROCESS 经 ROOT 18 件字节身份和 9／9／2 组正逆差分核对后，唯一启动正常调用 `2170cb`，session `37175`，终态 `8beef1`、exit 2。运行在本地 CPython 3.12.16，单 CPU affinity、nice 15，未声称 Colab、GPU 或 cgroup 资源保障。

## 已完成与停止位置

实际完成一次 dataset preparation、两套 hidden-J catalogue、768 次递归 aggregate、43 次完整 replay（第 44 次已进入），合 5,461 个事件。三个大文件已完整发布；15 个实际文件共 2,160,523 B，namespace 验证通过。CPU 35.006148256 秒、wall 35.463607672 秒，触及原工作预算，状态 `UNKNOWN_PARTIAL`。

两份 hidden-J catalogue 和 declared-exact replay 的物理 bytes、Git blob 与 decoded SHA 均与 fee-wire 原运行对应文件相同。第四份 hidden-J replay 及 visible-J 部分尚未完成，不能替其声明等价。原三次运行分别保留：canonical fee 输入失败、fee-wire 的 44 次回放 partial、本次 prepared-reuse 的 43 次回放 partial。

## 解释

新准备阶段同时准备两种 visibility 的公共路径，因此仅比较第一个 visibility 的完成数，不能判定全流程总耗时优劣；本次没有测得完整流程的加速。私有流复用保持了已经写出部分的原字结果，但预算 blocker 仍未闭合。

源码追踪发现 `replay_saved_column` 每次重新构造 adapter，继而重复解析并验证同一份 1,576,511 B controller plan。下一项改进针对同 catalog／domain／概率知识模式的准备复用；每个 replay 仍从新的 BEGIN、states 和 records 开始，保留全部事件验证。不会把未执行的工作或已有 partial 作为新科学输入。

## 原件

`actual_saved_one/RECEIPT.json`、`RESULT.json`、`ARTIFACT_MANIFEST.json` 与所有实际文件保留完整；`ROOT_NORMAL.json` 保存实际 invocation、start 与 terminal。冻结预算及原输入没有改写，后续改进使用独立身份。

