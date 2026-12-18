# Colab cache-miss 的整批刷新：时限补充

这是 DELIVERY `8bf9d7def9ab9cfa2d4ee2098adc747cde824bce` 的补充，不改任何已冻结原件，也不是新的运行方案或第三次科学执行。

## 从实际安装源确认的调用关系

来源为完整原 adapter `hepta_colab.py`，Git `cecd2673c5976f816f334afce68f6f603a80bd19`，SHA256 `df65c50a3e34100c4b24225c2687c656a953ff2752da5a1cf4de3508e93d2a2e`。本次针对 fetch、read、_refresh、_verified_bytes 再次逐段静读。

| 普通入口 | 正常缓存命中 | 缓存缺失 |
|---|---|---|
| fetch 一个 artifact | 核本地完整 size/SHA，发布 destination，直接返回 | 建立固定 Provider，先调用 _refresh，再取目标 artifact |
| read 一段 stdout/stderr | 核整份本地日志 size/SHA，返回指定片段 | 建立固定 Provider，先调用 _refresh，再读取指定日志 |
| _refresh | 读取并核原 status/manifest | 在提交 terminal 后逐件尝试缓存整个 manifest，而非仅当前目标名 |

所以一次“fetch 一个文件”的 miss 分支可能先承担完整 manifest 的自动缓存。一次“read 一小段日志”在本地未命中时，也不保证只传这一小段。这些是实际源码调用关系，不是运行时耗时测量。

## 对预算的直接影响

base 的单次 fetch timeout=150 s 不能理解为只处理一个 ZIP 的独立窗口：该调用可能在 _refresh 内先尝试其余所有声明项。
base 的 run timeout=intent.timeout+120、status/read 的普通调用窗口，以及外层 collect deadline 都可能包含这一整批缓存路径。
因此按 19 个目标文件各 150 s 相加，仅是在描述外层调用限额；它不能给出传输完成时间的保证，也不能将 cache-miss 嵌套的整批缓存成本忽略。
正常 contents 请求有 connect/read timeout=(10,30) 和响应字节门，但整个 manifest 的缓存循环没有独立 aggregate wall deadline。每件失败只保留 artifact_cache_failed 事件，不撤销已提交 terminal。
先前协议要求把自动缓存尾部纳入 whole budget；本补充明确这要求也适用于 collect 的 cache-miss 再次进入 _refresh 的路径，不仅适用于 execute 返回前的缓存。

## 当前原作业的解释边界

ROOT 已观察到的两件日志在 CAS 中有匹配身份，因此同源 normal read 的 cache-first 分支可以不接触云 Provider；ROOT 后续已正常读回449B正文，本审独立核全SHA吻合；其 complete 等字段描述云端本地工作，不代替19件科学产物接收。
19 个 science hash 没有出现在 ROOT 那次目录列表，delivery 路径明确缺失。缺件的 normal fetch 必须建立原固定 Provider；该 Provider 在原 endpoint 已不在 assignment 时会拒绝，而不会新分配 runtime。
当前 collect 的实际错误是 COLAB_FIXED_CLOUD_RUNTIME_NO_LONGER_EXISTS。这证明该原固定 Provider 路线不能继续取回，并不证明上一次自动缓存究竟因网络、时限、SDK错误或其他哪一种原因未完成。没有读取原 cache-failure 事件，不以静态成本分析冒称实际根因。
这项时限发现不撤销原 terminal/manifest，也不产生缺失的 17 ZIP＋2 JSON。

## 处理边界

后续独立科学工作采用同 owner 普通 execute→原身份观察→立即 collect，可减少外部交接延迟，但仍须按这条嵌套调用关系审查产物总量和完整传输窗口。
不能为提高成功率修改安装 adapter、profile、DB/locks 或扩大现有门，也不能删减科学证据、拆受限权重或重跑旧 18 cells。
需要正式修改 provider 生命周期或缓存策略时，应另立可审 source change 与独立工程验收；本补充只报告源事实，没有实施修改。
H、runtime 分配、科学/模型/验收执行、测试/fmt、Git tree/ref 均为 0。
