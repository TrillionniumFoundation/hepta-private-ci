# v3：独立任务绑定 qiqian

本版直接继承已冻结 v2，父 MF 为 e78cd8f6dd1d26515eec92431f6307603628fb452034e81f53e3341fb85298b6。新任务唯一为 `ndu-q4-joint-policy-parameter-29c21622-v3`，固定 provider=colab、account=qiqian、账户身份 SHA256=`ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01`。

root 依据最新官方评估另行选择本账户，并串行安排任务；本作者没有执行 H、查询账户或分配 runtime。账户空闲是运行时观察，本源不保证未来仍空闲，不自动轮换账户或复用未知请求。

除新 TASK、本地备用 namespace、固定账户和其身份绑定外，执行逻辑保持 v2。jp_platform 在任何数学子进程前要求官方 input attestation 的 account_identity_sha256 等于上述固定值；READ_COLLECTED 对完整 router 再独立要求同一身份，并保留原 attestation/router 相等门。root plan 结构不变，其 source/entry pins 同时绑定这些新常量。

v2 的 sys.dont_write_bytecode=True 原字保留，严格 source_snapshot 不变。BOOTSTRAP_IMPORT_FIX_ZH.md 是完整保留的 v2 修复说明，其中旧任务名与旧失败记录是历史事实，不能改写为 v3。v2 已获准执行的两个无数值 import 回归保留在父交付；本版不追加 import 或数学运行。

数学来源仍唯一为 MF27e7e98c 的完整原 ZIP，三个科学输入、13点/27表/16负例/119逻辑原件和全部资源、时钟及失败保全规则不变。root 审批默认 false，新的数学/cloud/owner actual 全部 null。只有后续真实来源和原件闭合后才可能产生 v3 actual。
