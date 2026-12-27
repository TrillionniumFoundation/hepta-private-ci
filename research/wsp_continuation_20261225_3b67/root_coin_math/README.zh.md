# 根随机门的精确量化

本轮实际检查 9 种固定概率表示、16 种浮点阈值/整数格点组合，以及 K/K+1 边界。
两条归档 law 的最大风险可行 u32 阈值均为 **427465620**。科学方法和完整结果解释见
`PROOF_AND_NATIVE_CONTRACT.zh.md`、`RESULTS.zh.md`；精确数值摘录保留任意精度整数。

原执行源 `SOURCE.py` 字节未变。`PROTOCOL.public.json` 仅把两处主机路径替换为
可移植名称，所有科学参数与输入身份未变；映射见 `PROTOCOL_PUBLICATION.json`。
实际冻结协议及完整原始结果保存在私有交付归档。复现用 `--protocol` 指向 public
协议，再通过 `--input-dir`、`--baseline-archive`、`--output` 指定已授权文件和新目录。
公开协议的哈希与原执行协议不同，程序会在新输出中如实记录所使用的协议哈希。

原完整 RESULT SHA256 为
`2887835039676c9bf69f43fbe7b94e19e788025365bc40faf35e59e50599b144`，
完整 Fraction 表 SHA256 为
`1bc4f1d889a4a525c439aae7ce44106b822597386889a19773cb9000fd9b95c7`。
它们已通过分块传输和完整字节哈希核验；公开摘录不替代完整证据。

根门的 HIA 执行、来源数学资格与全 resident 策略资格分别记账。本目录没有新增
神经前向、梯度、LP、DP 或随机采样；只对既有精确 PMF 作资格计算。
