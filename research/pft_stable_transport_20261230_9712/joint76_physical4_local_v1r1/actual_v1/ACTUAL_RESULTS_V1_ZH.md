# Physical4：四块精确重建与合并实际通过

## 结果

独立会话本地R1仅执行一次，prepare 1、generate 4、merge 1 的attempted/returned/validated全部一致。4份完整响应齐备，合并结果包含228个精确零残差，384个候选有理数与原共同解逐项相同，half-energy有理数也与原见证相同。Root另作完整token比较核对，没有重复求解或模型运行。

原核心在坐标[0,32)、[32,64)、[64,96)、[96,128)上分别重建三行局部权重，再独立重算各块响应与能量并求和。共同上下文SHA为3e130863c16347f5e9d734329281f99b9b45aaac1d65d603b5ddabcf9b011bfe。局部回复未被当作全局通过；所有4块完整后才取得合并通过状态。

结果为completed_exact_replay、child exit0，wait4终态及stdout/stderr双EOF完整，错误与cleanup_errors均为空。完整父stdout与OPERATOR_RESULT.json逐字相同，父stderr为空。源码和输入前后完整身份一致。

## 实际成本与消息大小

| 对象 | 实际值 |
| --- | ---: |
| 四块产生的有理数操作 | 4 × 29473 |
| 合并有理数操作 | 60668 |
| 算术合计 | 178560 |
| 完整child CPU | 11.259702 s |
| 完整child wall，含有界清理 | 11.851640517 s |
| wait4峰值RSS | 28064 KiB |
| 同PID外层wall，截止最终receipt之前 | 12.308343461 s |
| 共同消息唯一字节 | 590479 B |
| 四个输入packet合计 | 81420 B |
| 四个完整reply合计 | 3314404 B |
| MERGED.json | 984964 B |
| 完整ZIP | 8080791 B |

四回复分别828604、828621、828583、828596 B，均低于原3 MiB留存门，未截断。COMMON+PACKET+REPLY唯一payload合计3986303 B；若共同消息以4次单播发送，双向payload为5757740 B。这里计算的是真实序列化字节；没有4个独立运营商，也没有测量网络报头、调度、结算或跨机延迟。

精确有理数wire明显大于最终384个F32词的1536 B。这一实例闭合了固定分块重建、完整合并及成本记录；高效去中心化系统仍需优化消息表示、真实分布执行、版本一致性和owner原子接纳。不能仅从分解公式推出通信或训练加速。

## 原件和边界

[ROOT_COMPLETION_SUMMARY_V1.json](ROOT_COMPLETION_SUMMARY_V1.json)保留实际拥有者、cost、核心trace和原件身份；[ROOT_POSTCHECK_V1.json](ROOT_POSTCHECK_V1.json)保留Root独立完整token核对。原OP、31个完整ZIP成员及8080791 B原ZIP已列入本次Git交付；[字节交付说明](BYTE_RETENTION_V1_ZH.md)、[完整清单](RAW_BYTES_MANIFEST_V1.json)与[分段传输记录](BYTE_TRANSFER_LEDGER_V1.json)记录覆盖。ZIP原字节已重组并核SHA、CRC与全部成员；Git blob创建返回的对象身份一致。完整ZIP远端body回读尚未完成，这与源字节完整性及已全文回读的UTF8原件分开记录。

完整ZIP SHA256为cb6137b0fd972b29225309b134f96b0f57ff8371e0591100f3ccb8977710de26；OP为27696 B / 7649cc6909309751bf10cd394f8b5108539f6a18c2b4f89227d5103d9fbb8983。

本次为CPython3.12.16本地单科学进程，normal_profile_applied=false。原数学核心与输入字节不变；仅三处运行时版本门及四输入获取方式采用独立R1。没有新优化、F32重新取整、NPZ读取、checkpoint或native88重跑。原Colab请求仍未执行，多主机和live owner CAS标记仍false。

全部源码、差异、预算及独立静态审阅随本目录保留。当前原始结果即使与预期相反也应完整交付，本轮没有改阈值、扩时或重试。
