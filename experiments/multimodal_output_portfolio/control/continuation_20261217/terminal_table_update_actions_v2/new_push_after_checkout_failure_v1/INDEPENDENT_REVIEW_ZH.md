# Private V2 新 push：RUN 数据增量独审

结论：在本次限定的纯数据与固定 gate 接口范围内，未发现静态阻断；没有启动新 run。
旧 RUN：1c585622367e103bdf8d948a1ebd194a09355ae3。
新 RUN：fcdf2914f90d26b4e27acfc85ff5007f0d79ffc8，23719 B，SHA256 e74c3ef64d24e8292aca3485d0643975c25f1d3cc1a16c5f2ed1bb7d4a112e94。
实际差分：19b6b5ff92b3963b00107446414321953b912b29；作者说明：14bd3865ebade48747876cfd4f532676b1e47809。

## 本次实际核对

完整取得两 RUN 原字；用纯 JS 对两份完整解析对象逐值比较。
删除新增 execution_campaign 后，全部旧字段相等；截去新增对象及其前置逗号可逐字恢复旧 21941 B 原文。
68 个 pins、1087588 B 总数、source/tree/base、两工程源、工具、测试选择、全部资源字段均未改变。
source 仍 8c4bc467385f24206fce64d2c05f9e4b4758f16b，tree 14ce29df470d5c07352d0cdb875ffe1744d0fd5b，base 2bc2d45fb1d138c76a51160e2e8d8b911242f66b。
预算仍 90 min job、79 min gate、4500 s 命令窗，build/test/fix/fmt 分别 1800/1800/600/120 s；未把其他小 gate 的预算混入。

重新取得 helper 4465495754912bb02e97d955691465f0600c58b6，30625 B / SHA256 5d8b8d4f040f6438005b1cc7d27d00989e6897a392b3e992e4b1dede3ca5fa33。
本轮复核其 RUN 读取/字段检查、GITHUB_RUN_ATTEMPT==1、固定实际 source/tree/ancestor、engineering HEAD==GITHUB_SHA、保存 RUN 原字及真实 tree pin 检查段；不冒称本轮重审全部 421 行资源函数。
workflow effe7f0f4e00f0afb3732b0f427280df1867e559 的 114 行全文已读，4741 B / SHA256 55008e1f2e96c7497fcbdaea06e1fb52d7b8fcc9624b4660000c799c91a60be9。
其 push 路径仍为同一 RUN，按实际事件 SHA checkout；新增对象不被当成代码、权限或旧 attempt 覆盖字段。
新 push 的 attempt 1 与旧事件 rerun 的 attempt 2 有明确区别；后者仍被原 helper 拒绝。
实际新事件 SHA、run ID、工具可用性及工程结果须来自 ROOT 后续正常发布/执行，本文不填预计值。

## 旧失败原件

完整读取并重算 joblog ae4440c8b2fa8f6236a90e56d84393d15453ee15：21166 B，SHA256 6bc36c9ab78de68d8471c1e689ee5f3049347b8457ce30b807ce6442385f7a37，与新 RUN 原针一致。
日志显示 engineering checkout 的三次 action 内部 fetch 均连接 github.com:443 失败、exit128；后续 source/tools/rust/gate 均 skipped。
另全文读 jobs 原件 e51ee20997b6d8d35677b55028698bcf066d7691、steps f4becfbeb715d20ebca5b5c1de45b73e37dded68、context 70a66288e9e96f682124879e42984aef0c0b62f0：
run50367523849 / job155385454837 / attempt1 / event b8ed08e6391c7ab893523d3fba9639a4af8be088 对应一致。
全文读失败 DELIVERY a78915379eda6538869ec1c4fda775d71ed25eef。
880 B ZIP 的 Git/上传 SHA 与该 DELIVERY 和完整 joblog 对齐；本轮未重新解 ZIP 或复做其 CRC 验收。
没有 Rust 编译、测试、fix 或 fmt 成功可从旧失败推得；不对新网络结果作保证。

本轮只有 Git 读取/create_blob、JSON/原字比较与哈希；无 AST/import、候选运行、H、workflow trigger、取消/重跑或 ref 写入。
