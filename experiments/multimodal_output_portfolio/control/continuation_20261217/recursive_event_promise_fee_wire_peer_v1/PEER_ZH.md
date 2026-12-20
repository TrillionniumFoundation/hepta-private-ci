# Promise fee-wire 独立静态审阅

本审阅绑定 compiler `d497427a7212ad777859c058e8edf7d24b91065d`、不变 driver `fabc2652645e64eb0e4a186f75703db0047f0b28` 和 INPUT `b81e1bc57236d0abba6074d3c6d81de1c6cc71ff`。只读原始源码、请求、输入元数据及两件实际小结果；未导入或执行 compiler/replay/R/模型，未做 AST、远程进程或 ref 操作。

## 结论与边界

两处 fee 修正未发现本范围接口或数值阻断。原 T `a9c4e497b6122a04097b6d2d5dee30fe85f50ab9` 实际生产 STOP `["0","1"]`、首次生成 `["5","64"]`、第二次生成 `["4","64"]`。原通用有理解析要求约分形式，因此 `["4","64"]` 的生产 wire 与通用解析约定不同。新代码只在这一个 wire 字段比对三种固定原词，仍按原 remaining/action 选择；通用 canonical-rational 门没有放宽。数值费用、physical law、品质、末端净 Q32 reward 及两种信息结构不变；净 reward 不再重复扣费。

原 compiler 的两处唯一字面替换已完整正向、逆向恢复；driver 全 524 行原字不变，INPUT 仅换 compiler 的字节身份，五个其它依赖原字不变。对 column_00 的完整 bytes/SHA/Git 身份复核后，实际 81 条 physical edge 分别为 9 条 STOP、8 条首次费、64 条第二次费，全部符合生产 wire。本检查不冒称又重验全部 22 图。

完整 driver 静读涵盖六模块注册、25 原件身份、四 catalogue/88 replay 菜单、public_view 白名单、未知错误率的区间而非点值、全部原输入前后身份、gzip 单 member 完整反解回读、20 件成功 namespace 及 partial 出口。工作预算仍 35 CPU/45 wall，出版累计 39/54，CPU RLIMIT 40/41、AS 1 GiB、FSIZE 4 MiB、NOFILE 48、CORE 0、alarm 58。28 MiB 是联合物理出版 cap；每 bulk 解码 cap 12 MiB。单进程自限不称外部 watchdog 或 cgroup。

成功必须同时有正常 exit 0、stdout namespace_verified、完整 manifest 和科学 complete。receipt 的 complete 字段写在最后 namespace 检查前，单独该字段不能授权成功。

## 已发生的新失败不是静态成功

ROOT 已正常执行这次 fee-wire 版本。本审阅仅读实际 RESULT/RECEIPT 小件：complete=false、UNKNOWN_PARTIAL、Limited/shared_work_or_publication_budget、exit 2；3 catalogue entered/2 returned、44 replay returned、5,588 events、768 aggregate entered/returned、4 个 bulk。它没有完成四 catalogue/88 replay。本范围不重做完整 16 件失败前缀验收，也不将原 canonical-rational 失败或本次预算失败改称成功。

随附 CHECKS.json 是本次恢复后的 145 项独立文字/字节/JSON核，全部通过；这是 preparation/保存数据检查数，不是科学工作计数。此前会话内未能恢复的临时 peer 存储不作为已封交付证据。该报告不证明未来缓存版本性能，也不证明真实随机源、终端 target truth、部署或模型接受。
