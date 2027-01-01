# 当前 catchup v2：资源与当前身份差分独审

审阅者：`/root/weight_space_literature`。结论：已读最终两份源码差分、资源说明、完整协议、输入打开/流读/稳定性门和 main 收尾；本次最小修订未见新增静态阻断。此结论仅为源和资源合同审阅，不是现场资格或执行批准。

最终源为 32,994 B，SHA256 `eace95d6f03c46c6a0155c140fc82dbe2655758030ccf801cae65ac38e69133c`。原 v1 为 30,765 B，SHA256 `5d90042d0eefa05955d3777faeaa3c50e5406fec1d70557d0ad75c0c1d483589`。只对源码作 AST 解析与逐函数结构比较；变化函数恰为 `check_time`、`open_input`、`source_chunks`、`main`，没有新增或删除函数。原 `journal_events`、`classify` 及业务计算函数结构不变；本审阅不据此额外声称 Python 镜像与全部原生解析输入等价。

四个路径仍固定；小文件读完后的整体 SHA 与原身份比较发生在其内容交给下一层解析之前。journal 原来没有正文 SHA，所以本次完整流读产生的 SHA 只绑定本次内容。它必须仍为已知 53,092,563 B；64 MiB 物理帽没有允许增长后的文件进入。旧 dev/ino/mtime/ctime 等九字段仅输出比较，不再把旧 ctime 当作内容一致或准入证据。当前每个 descriptor 与当前路径指向的完整 stat 前后相等仍是成功条件；这不是跨文件原子快照或历史 exit 6 输入复现。

`O_NOATIME` 无回退、逐目录 no-follow、regular/uid/mode/nlink、打开后立即登记 fd、既有 checkpoint 消失拒绝等门保持。三个既有 SHA 不匹配会停止；环境 SHA 失败不会进一步派生读路径。旧 journal 未读正文的事实和原 durable exit 1 均继续保留。

资源变化只把物理上限与 CPU/wall 改为新的独立固定合同。40/41 秒 CPU、成功验收 <39 秒、25% quota、<180 秒成功验收、190 秒 alarm、210 秒 H 外层口径相容，但不保证实际解析必能在限额内完成。384 MiB AS、512 MiB H 内存、64 MiB decoded、65,536 记录/member、单记录 256 KiB、8,192 选中项、16 MiB 选中字符串和 64 KiB 输出帽未增加。最终 RESULT 与 TERMINAL flush 后仍检查预算，正常关闭 alarm 后才返回；成功仍须原 H durable exit 0。

未导入或执行目标源，未读取 Pocket4 配置/正文/OMS/journal，未调用 H、服务、broker、模型或资格。只读本地已保存源码、脱敏元数据与协议；没有新增权限、策略修复或生产采用结论。
