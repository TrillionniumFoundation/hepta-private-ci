# ROOT：传输环境恢复与 Cell 消费者审查

## 实际恢复

正常 H 恢复 job 1a28bf97aa8-774e-6d61 已 succeeded / exit 0；4958 B stdout 完整、无 stderr、terminal_publication_confirmed=true。START、STATUS、READ 与 stdout 分别按原字符串保存，未将 stat 纳秒或 request_fingerprint 经 JSON 数值重编码。

恢复只创建原传输路径的标准库 venv。八个 regular 文件合计 24,056,747 B，三个 8,014,048 B Python 副本均与系统解释器 SHA256 665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a 一致；本次报告 elapsed 为 0.15627004858106375 秒。site-packages 为空，没有安装第三方依赖。

ROOT 已全文审阅 96 行源码、PROCESS、协议，以及新增的五件固定传输源 import 闭包观察和独立 peer。后两者都将结论限定在 stdlib 依赖和静态控制流；真实传输仍需其自身终态。

science_environment_restored、previous_environment_restored、interpreter_spawn_verified、group_absent_verified 在本次原报告中均为 false，原值保留。这里恢复的是下载程序所需的标准库环境，并未证明 V6 的 39 个科学依赖已经恢复。

此前 18 successor 的 failed127 / 缺失解释器状态及完整双空日志独立保留，不改写为科学程序失败或成功。本次目录缺失的原因未查明。

另一次模型目录观察只看到了 14 个非隐藏资产名，include_hidden=false 未列 .gitattributes；因此只确认目录及权重文件名仍在，不能据此声称本轮已逐一重验全部 15 个资产的完整哈希。

## 继续 e302

按原已全文审阅并完整 H 读回的 PROCESS c4e0c2c31deb0573f47c027adb71233b5a34fd3a、源码 fca4537ea6214f268c4fdffde77121d6cd301b2c，正常启动了 e302 单项 8 MiB 恢复。

新 job 为 1a28bfef56b-774e-6dac，request_digest 为 7f014bc5f4f9a2734eafeaf75bf74753f43c1cde5e9cd70de32c9f60cff35d56；该 key 此前未启动。900 秒、1 GiB、CPU100、nice5 与原请求一致。此时只记录 launched，未宣称取得八段或 canonical 成功。

## Cell API 审查

本次独立审查固定产品 3a8ad6dff4b1f2c38da2d84dd6f7c46475c26183。ROOT 完整阅读 75 行结论及对应 ledger 的范围说明；425 Rust / 5,779,895 B 是审查者取得的字节和词法覆盖，不等于 ROOT 或审查者完成全仓每行语义证明。

三个直接反向依赖没有引用 CellExecutionError；Neuron 的实际相关匹配未找到缺失 OwnerAfterControl arm。Box/Arc 的字段与依赖审查未发现静态缺口。没有因假设的仓外消费者追加补丁。

Display 和 Error impl 原字未变，Error::source() 仍为 None；没有新增稳定 wire、serde 或耐久费用编码。原返回保全不授予 commit/重新派发权限，不能把未验证 receipts 当成已结算费用。

仓外穷尽匹配兼容性与真实工程通过仍未由本静态审查证明。统一门 50426317393 固定源和限额保持不变；旧 Prompt/V3 的失败在此阶段只有步骤及 artifact 元数据，失败子阶段尚未归因。

## 证据边界

恢复原件与静态审查原件在同一提交中可追溯，但各自结论独立。没有把收件、静态审查、launched 或工程 queued 改写为多模态训练、全局 NDU 最优或全部 blocker 闭合。
