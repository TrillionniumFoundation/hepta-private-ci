# 两仓算术实验复现

[入口程序](calc_reproduce.py)从五个公开文件开始，使用全新的临时目录，重建 14 个实验结果。它不访问外部模型，不读取账户或用户历史，不会推送、结算或启动生产服务。SDK 路径运行本地程序控制器。临时目录存放中间预测，进程退出时清理。不需要恢复上游私有权重、全仓开发环境或接通区块链。

## 准备公开文件

保留以下文件的原始字节和名称。不要对行尾、数字精度和编码做预处理。

| 变量 | 内容 | 固定版本 |
|---|---|---|
| ARITHMETIC_ROOT | 目录中并列存放 train.jsonl、test.jsonl 和 example_model_solutions.jsonl | [GSM8K](https://github.com/openai/grade-school-math/tree/3101c7d5072418e28b9008a6636bde82a006892c/grade_school_math/data) |
| TRANSFER_INPUT | SVAMP.json 的文件路径 | [SVAMP](https://github.com/arkilpatel/SVAMP/blob/78e727689e1c1bebfc4be39c446898e8e10b0518/SVAMP.json) |
| COG175 | data/questions.json 的文件路径 | [CogComp Aggregate](https://github.com/CogComp/arithmetic/blob/9c8b5855e9d25dc312f25569fccb740cab6ab61e/data/questions.json) |
| CHAIN_TRANSFER | 独立复核程序所在目录 | [Trillionnium-Chain 固定提交](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/1f1275b2f37bca47af339f44ae5adbd4b24ba556/qualification/trajectory-useful-learning/circuit_transfer) |
| SDK162 | 安装了 [SDK 与 NumPy](sdk_requirements.txt) 的 Python 可执行文件路径 | openai-agents 0.30.0，openai 3.76.1，NumPy 2.3.5 |

运行环境使用 Python 3.12 和 NumPy 2.3.5，支持本机 Unix 分组套接字和 POSIX 子进程。主 Python 与 SDK162 可以是同一个解释器。两仓的研究目录应各自保留原来的文件结构。入口程序通过环境变量为每个子进程设置单线程计算，无须提供密钥。

## 从原件重跑

在本目录将前表变量设为相应路径后执行。输出为一份含新计时和对照摘要的 JSON，进度写到标准错误。

```sh
python3 -B calc_reproduce.py \
  --gsm "$ARITHMETIC_ROOT" --svamp "$TRANSFER_INPUT" --cog "$COG175" \
  --chain "$CHAIN_TRANSFER" --sdk "$SDK162"
```

1. 固定前八批 GSM8K 选择，再单独运行五轮读出层比较，避免本脚本的并发任务与计时重叠。
2. 以最多四个任务并发重放 SDK、外部迁移、四进程路由、接手、示范配额、四则动作和新题库补偿。
3. 在 Chain 目录独立复算终态、归因、第二题库、核验联盟和跨题库分配。

13 份结果要求逐字节一致。计时实验要求每批选择摘要、全部得分、提议规模和理论上限一致，独立重算的最大权重误差小于十亿分之一。保留五次新计时与结果判定，不要求秒数相同。文件摘要只指已发布的原件，不能将其解释为不同运行输出也具有相同的时间字段。真实执行计时取决于机器和负载。

## 快速核对已发布结果

不需重新下载原始题库。在本目录设置第二仓库位置即可检查提交计数、对应文件摘要和跨仓库等式。要额外检查历史父关系，可以把完整的 Hepta 和 Chain 本地 Git 仓库根路径依次附在第一条命令末尾，去掉管道执行。

```sh
python3 -B evidence_numeric.py "$CHAIN_TRANSFER" | cmp - evidence_numeric.json
python3 -B -m unittest test_evidence_numeric
```

这些都是研究档案。题库、来源和原作引用详见 [GSM8K](CALC_PLAN.md)、[SVAMP](CALC_TRANSFER.md)、[CogComp](CALC_REPLICATE_PLAN.md)。没有在仓库再发布逐题原文、答案、私人设备地址或实际用户会话。
