# HIA 合成整数核：v2 唯一正式资格通过

预先发布的 v2 wrapper 完成一次新执行：外层 **exit 0 / passed=true**，真实 driver **exit 0**，未超时；最终内核 waitid 返回 **ECHILD**，complete=true、observed=[]、live_polls=0、output_complete=true。旧 v1 的整体 failed 1/内层 passed 0 保持原样，不用这次结果覆盖历史。[公开结果投影](PUBLIC_RESULT.json) 绑定完整原件的 SHA。

## 功能与收尾结果

| 项目 | 实际结果 |
| --- | --- |
| 两次预定 build | object 与 shared 均完成 |
| 合法 96×3 signed i64 输入、相邻借用范围 | 399 次逐字节匹配任意精度参照 |
| 长度、extent、null、重叠、合成域拒绝 | 26 次预定状态，原字节保持 |
| 标量正常/边界乘加 | 8 个 worker exit 0 |
| 预定乘法/加法溢出 | 4 个 worker exit −6（SIGABRT），符合协议 |
| 新旧冻结源、实际 driver、Hepta/linker 身份 | 前后相同 |
| leader 实际终态与回收 | 先 WNOWAIT 观察 exit 0，随后真实 reap 得 0 |
| 最终自有 child 状态 | ECHILD，无意外回收 child，无 live poll |

本次为 **437 次 native 调用、13 个 worker**；与旧 v1 合计实际 874 次，各自保留身份。完整 425 行 byte 案例在 [cases.jsonl.gz](cases.jsonl.gz)，解压 SHA256 为 `b1c1303f17e10738098c60db705aa01b297c103cf960fe84a8957dce2845a8e2`，与 v1 的同一组输入/输出记录完全一致。

原始 9 条事件保留在完整原件；[事件公开投影](EVENTS_PUBLIC.jsonl) 移除了临时 PID、namespace 标识和 UID。实际顺序包括初始 ECHILD/subreaper 确认、创建 leader、未回收终态观察、本 group/session 核对、一次 SIGKILL group syscall 成功、真实 reap 0、最终 ECHILD。信号成功不表示杀死了某个存活进程；发出时 leader 已被观察为终态且尚未回收。

## 固定来源与产物

v2 发布 `3c89a7732d48ff3cddaa5acc22326671c682b5bd`，freeze SHA256 `7ec495cde184ad780081a952d6acb239c0a89ea68770824868ab71c805631f41`。科学五源仍为原 `a9ac8b913047d48c5afb22139da99b7266684400`，固定 Hepta `a2bc7dd6d479ca667098b83bc4c9fcce87e92580`、CPython 3.12.16、GNU ld 2.44。

| 原生产物 | 字节数 | SHA256 |
| --- | ---: | --- |
| actor.o | 49,352 | `96c5fdc17b41408ef789809f8a22e1e3d6532b67050f2802653c5332da28c8a9` |
| actor.so | 58,856 | `aff65d434b02b380fe1dd37dc4164e3bb5ecd9ccf6bc2edf56aa04c681909247` |

两产物均与 v1 字节相同。v2 外层 elapsed 2.187490830 秒、内层 2.055145831 秒，是包含构建和验证的记录，不是 actor 性能基准。

## 适用范围

本结果闭合固定合成域 `[-32768,32767]^96` 和已声明输入集合的有限功能资格，并确认本次正常完成后没有本进程可等待的 child。它不保证所有超时情形下都能终止脱组后代，也不覆盖真实量化 profile、F64 到定点转换、96 字段整条 actor/ledger、F64 softmax 动作保持或性能收益。此处为 hosted direct backend，不是自举编译，不提升为全语言或后端普遍正确性证明。
