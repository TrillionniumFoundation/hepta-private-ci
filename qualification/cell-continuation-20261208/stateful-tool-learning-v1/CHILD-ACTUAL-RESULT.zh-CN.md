# 公开工具正文学习与冷恢复：真实三进程结果

唯一执行结果为 **BOUNDARY_PASS**，九项预声明检查全通过。源码固定 `640679c171badf5cfd2e954b8e066004e30f39de`，child 代码来自 `6c4dbee63537d23680f9775c0cc8895199f52a5e` 的六文件闭包。执行前完整 bundle 已存 ROG，执行后 GitHub code refs 仍 404，两个普通 push 的 90 秒超时仍记 UNKNOWN；没有用 ref 发布状态冒充执行事实，也没有重发原 push。

| 实际新进程 | 操作 | 当前公开正文条目 | prior 内正文副本 | 有效 probe 事实 | 兼容双射 | 本次实际函数求值 | DFS 节点 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| PID 5 | fit | 2 | 0 | 2 | 720 | 16 | 1959 |
| PID 6 | continue | 20 | 2 | 4 | 24 | 48 | 2028 |
| PID 7 | restore | 20 | 20 | 4 | 24 | 32 | 69 |

只有原先二十条已执行工具曝光；当前正文读入条目 42、prior 携带的副本 22 都是重复取数和恢复成本，不能增加科学 N。函数求值合计 96、DFS 节点 4056，已包含重算 prior。没有新的工具 API 调用、模型 forward、确认样本、自动重试或 unresolved worker。

第一份 artifact SHA 为 `0e36f2def5f67b3fe4db172887d0122a83910af61c6a574583acc8103ca973a2`（6404 bytes）。第二与第三份均为 `0b5dd19a5f2d3ab27fc83444064da3ec9517d0ee0e0ec15143cb9023b31a2e46`（24202 bytes），逐字节相同。前两条 probe 对 k0/k1 的约束保持，后加入 k2/k3 的原 probe 后集合缩小；旧冲突与全部二十条曝光仍保留。这个确定性集合更新是实际跨进程可恢复机制，不是新的未见工具任务收益。

child 只收到规范 public exposure、明确实现身份与完整 public prior。运行副本只有六份已冻结源码；owner 准入代码、测试、原 PLAN、SQLite 与私有 audit 都没有复制。所有真实 stdin 逐一通过 101 个原件摘要和私有字段检查。父进程保存完整 stdin 后才启动对应进程，不在返回后补造输入。标准库身份只覆盖声明模块/解释器，不声称 OS 隔离或完整系统依赖证明。

| 成本 | 实测秒 |
| --- | --- |
| 父进程 CPU（取数、复制、输入落盘、join 等） | 0.127466305 |
| 三 child 完整 CPU（包含导入/标准库身份读取） | 0.483007000 |
| 实际合计 CPU | 0.610473305 |
| 全段 wall（终末 RESULT 序列化前） | 0.629284531 |
| child 内部 CPU 小计，已经包含于完整 child CPU | 0.354910944 |

三个 child 的完整 CPU 分别为 0.189985、0.185637、0.107385 秒；完整 wall 为 0.190235751、0.185886293、0.107597591 秒。stdin 字节分别为 4455、29580、47377。共享原二十次工具执行成本没有再次发生，历史取得成本在原 `stateful-tool-backend-v1` 结果中；不能以这里的纯恢复成本替代未来任务端到端预算。

`child-execution-v1-full.tar.gz` 封存完整 26 份原件、242734 原始 bytes，包括三份 pre-outcome stdin/attempt、完整 stdout/stderr/process/Artifact、PLAN、RESULT 和实际运行的六源码文件。`CHILD-READONLY-INDEX.json` 逐项绑定 SHA/bytes，独立只读回查完成进程/输入/输出/Artifact join；解包前与解包后全 26 份原 bytes 已核对。该回查 CPU 0.010634408 秒、wall 0.017760078 秒，0 新进程/工具/模型推导。索引和压缩封存成本没有混入原执行时刻的计时。

原 RESULT SHA 为 `c7448ca3703cd09b916c9b0393d384e31a05ce33dc287e337d8bd24a1475f544`，PLAN SHA 为 `359f0504ec830fc9f668cdf92ab4409206cb4e1a61f1c87054e7ea0e7820dd58`。child 项目闭包 canonical manifest SHA 为 `c56cc000647c48bfdd2da3c377f17dbf1fb8f765ae7947a43923c18720942472`，声明 runtime canonical SHA 为 `8384645171bfcb77eb198483f8a4bc3dd91bb3052e45d16c7158e6f5deac983e`。

当前仍是 `content-bound-external-unanchored / native_authority=false / qualified_risk=null / NO_ADOPTION / science N=0`。固定映射已公开，不能包装为隐藏 API 发现、七 Cell 特有收益或 RSI。剩余接缝是原生 ToolObservation source owner、实际 Memory CURRENT 与 Dataset、受权 ModelUpdate/Artifact 采用和在后续真实任务中的正常入口；独立强普通基线仍可使用完全相同的学习机制。
