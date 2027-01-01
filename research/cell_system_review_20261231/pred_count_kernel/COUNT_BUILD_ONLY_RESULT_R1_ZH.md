# Core v9 观察计数核：R1 真实编译资格

## 已完成的范围

R1 的唯一冻结请求已取得外层 **exit 0**，原服务的 Core 准入检查与 encoding rederivation 均返回 `proved`。新产物是 **38,720 字节的 x86_64 小端 ELF 共享映像**，SHA-256 为 `7871056c5f0d6e5b8fac35232dd7e160582c04daa6348b47328d16473c9deb20`。

实际完成官方解析一次、Core 检查一次、显式发射一次和编码检查中的重发射一次。**Core VM、native 调用、evaluate、adopt、代码 owner 和模型调用均为 0。** 此处的通过只属于已冻结 Core v9 源及安装的构建准入，不是计数递推数值正确性、完整输出帧或 PRED/Agentd 资格。

对应机器可读结果为 `COUNT_BUILD_ONLY_RESULT_R1.json`，不可变 Git blob `a43e8dc151937fa47a9694a3ce228264f2ba8482`。其中保存了公开原件摘要和完整私密归档的哈希。

## 冻结身份与真实检查

| 对象 | 字节数 | SHA-256 |
|---|---:|---|
| Core v9 assembly | 22,122 | b3da15970b67cb2f9ca1ef05503cfc59a2e2fb9768e0c1bd39a5a92f9a9c83a4 |
| 官方 canonical Core | 55,568 | bcd4d1fddae6153427e2e1a615d929a1faa089f091f714f376c8247234c38974 |
| ELF 共享映像 | 38,720 | 7871056c5f0d6e5b8fac35232dd7e160582c04daa6348b47328d16473c9deb20 |
| R1 runner | 32,989 | 1d6d37126a0351b719ecd28b052fa769cefd2ea7b1d5fbf4451311a2a71c8cd3 |
| R1 私密 manifest | 26,129 | 47a643446462dd1fe2086019fada4aa14dd31c996d7271e5d057e3c37c3583f4 |
| R1 执行 envelope | 1,870 | 0eae21a347452d456513636d20a811d27964cbcca53cf15f06c682356c21d83c |

源 blob 是 `52dc8f809d41212661585834121233205d527056`；runner blob 是 `e349e7261246dfb17718ac174f77e03db00568e2`；公开协议 blob 是 `1a38a0d7d9cd08abb85592315c81d6f3715f445d`。原 Hepta 安装固定为 commit `4959d90065628ef211531e7272e74d4f980d11b3`，CPython 3.14.4。

原封套在构建前后核对 6,341 件编译器文件和 1,072 项声明依赖记录。后者包含 1,025 件实际文件及 47 个应不存在的 cache 路径。这是声明的 JSONSchema 依赖闭包和启动已加载对象范围，不能表述为所有操作系统、标准库或可选 Hepta 功能都已审计。

17 次实际工具方法调用为 describe 1、read 7、artifact 4、context 1、candidate 1、verify 2、emit 1。没有 evaluate/adopt 隐式扩展。原官方验证收据的 SHA-256 分别为：

- Core：`7c153cbe3f6947293f5e54fd2a19612b6fdaa661f176c0141d271f7edb6f4916`。
- Encoding：`39b1738bb5b260cb34164acd24a1a70c49f06d85091c7574ade0bf8536c52acd`。
- Build：`8bc14d6be94b400858f33675bc8cfa21e2160447f0bdf6d0a9fd31fcaea9dade`。

这些收据明确保留原安装的限制：Core admission 是具体检查器对这些 canonical bytes 的接受谓词；encoding check 是同一实现重新发射和链接所得字节一致。二者都没有赋予执行权限，没有证明检查器或后端的全语言语义正确性，也没有观察此次新映像的真实计算行为。

## R0 失败与 R1 的存储改变

R0 的原失败继续保留：在新建持久 SQLite 库登记默认 profile 时，原 150 秒监测期限触发，观察到 155.891706 秒后报告 BudgetStop。服务构造尚未返回，candidate parse、compiler emission、VM/native 均为 0。失败不是新 HIA 源被解析器或编译器拒绝。

只读复核发现已登记 8 个 profile、14 个 artifact，尚无 context/request/cost/slot/lease 等执行事实；事后 I/O 压力较高，不能由此伪造原每次 fsync 的延迟轨迹。原服务构造异常路径自身有 store close 清理，不能因为 wrapper 没拿到服务引用就说“完全没有清理”。

经单独审阅的 R1 保持同一源、编译器、官方初始化、SQLite 配置以及 150 秒触发/180 秒外层上限。改变是把这次隔离服务的临时状态、导入文件和编译中间件放到独立 tmpfs；INTENT、逐次工具日志、stdout/stderr 继续直接写持久目录。没有改服务、关闭 SQLite 同步、扩大预算或重投 R0。

R1 在结果写入前观察到 2.002504694 秒；原 job 创建到终态发布时间差为 2.885 秒。后者包含调度/终态发布开销，前者不包括完整结果出版尾段；均不应另标为精确的进程纯运行时长。进程 user/system CPU 为 1.425834/0.216670 秒，已回收子进程为约 0.301588/0.067043 秒。单次结果不足以建立稳定性能比较。

## 关闭和持久保管

原 R1 成功路径先完成 service.close 和 journal.close，保存关闭记录，再把已关闭的原始目录打包到持久盘，逐成员读回、核 CRC、核原 namespace 未变。计时和资源监测保持到 RESULT 及 stdout/stderr 的 fsync 后，最后一次显式检查通过才允许外层成功。

原 `CLOSED_CAPTURE.zip` 为 510,345 字节，SHA-256 `b43751b77ce4028a013223aa37fe2e38a17d4cf7a68c61f254100a14282dae84`，80 成员、79 个文件摘要。完整后续只读保管包为 1,530,461 字节，SHA-256 `5fa801bb8c4e988e8d295fd0c8e9209d7bfa4c202cd18ffd456d4dc1e7c321cd`，117 成员、116 个文件摘要；它包含原 request/start/terminal 观察、准备原件、原封包和解出的完整原成员。该 collector 外层 exit 0，新增 HIA import/编译/VM/native 均为 0。

公开结果只保留摘要。原完整主机路径、进程身份、context/artifact 引用和 SQLite 数据只在私密归档中保管。tmpfs 构建成功及事后持久复制没有证明临时状态具备断电、重启或 owner 冷恢复资格。

## 下一门的具体边界

下一独立数值封套将使用固定的 8 组正例，包含 t0 genesis、一般更新、真实 t63→64，以及有明确 return code 的拒绝面板。拒绝输入须保留全部原缓冲区，尤其是初始输出 marker 已为 1 时不能把旧 marker 误作新提交。非法历史位、非活动计数槽、质量不足/超预算、终点 t64 继续更新和长度不符分别属于必要边界。

原 `hia_evaluate` 保留完整缓冲区摘要；其摘要匹配不是逐字节回读。若要取得全部原生返回帧，必须走另一个明确冻结的原有 bounded owned capture profile，完整记录额外 adopt、lease 和逐例 native 调用，并在真实关闭后保管全部字节。此 HIA 代码/缓冲区 owner 不等于观察历史的业务 owner。计数核本身仍不解决 Beta 积分、后验归一、业务授权或 RSI 的多代接受判据。

实际源码合同可对照固定安装的 [service](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_agent_service.py)、[buffer observation](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_agent_buffers.py) 和 [runner](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_agent_runner.py)。本报告没有追加执行数值面板。
