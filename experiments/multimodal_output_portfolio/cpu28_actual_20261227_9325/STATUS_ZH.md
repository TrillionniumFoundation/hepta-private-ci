# CPU28 实际成功与独立完整读回

这是旧 74 文件工程包之后的独立实际结果快照，旧快照不回写。

CPU28 job `1a2b8b0b459-49c7-7e5` 成功 exit 0，完整 stdout 910 B、stderr 0 B，无自动重试与超时。原固定 7 窗口 × 4 模态共 28 次 processor/model_forward/pooling；attempted、returned、retained、recorded、durable 均为 28。语言塔 28、视觉塔 14、音频塔 7。内层实际 wall 216.3520461720036 秒、CPU 212.20977120700002 秒、peak RSS 5,052,404 KiB；外层实际 wall 240.06174018499587 秒。

科学包 81,179,438 B，SHA256 `4e24af62ef19fb3988015e82986e39775bac0e88a8b5ee70a83d634843f9164f`；controls 包 12,045,570 B，SHA256 `4ba1d160da8b8d41bf52649c84c94e1e233032e42f38285c4672c519ae270092`。

Desktop → ROG 固定源、固定 SHA、create-only 传输 job `1a2b8b58e07-49c7-84b` 成功；3 文件 93,225,918 B，实际 2.034484419040382 秒，沿用既有 StrictHostKeyChecking=yes，未改认证。独立 reader job `1a2b8b6a4f7-49c7-867` 成功，全读回两包所有成员 SHA/CRC/EOF、typed returns、旧失败和恢复环境 lineage。28 observed + 28 raw/unit F32 embedding 文件逐字复制，共 56 文件；未重算或重归一化 embedding。reader 新模型/codec/generation/scoring/target 调用 0；CPU28 参数未训练。

## 科学边界

真实模型为已冻结 google/embeddinggemma-2，744,371,488 参数。四模态分别为观测文本、遮挡 32×32 RGB PNG、16 kHz 的 1 秒波形（中央 8,000 samples 缺失）、4 帧 32×32 RGB 视频（中间 2 帧缺失）。各模态独立 forward 经 masked mean 与 L2 得到 768 维；raw/unit F32 配对文件 6,144 B。完整编码语义和源码 pin 见先前工程包 ENCODER_SEMANTICS_ZH.md。

28 次 forward 只确认固定编码调用成功，不代表全模态理解验证、基础模型训练或 NDU 全局最优证明。本包不声称 N7 G/R/T/S 已完成。7 窗口仅 2 个参与者簇，不是 7 个 IID 样本。

## 复核

normal/ 保存请求与完整工具响应；content[].text 与日志 bytes_hex 保留原返回，不截断。CPU28 科学 RESULT/PROCESS/receipts、传输 RESULT、独立 reader RESULT/bindings 是原文件逐字内容。EVIDENCE_INDEX.json 给原路径、长度、SHA。完整 93 MB 档案仍在 Desktop/ROG，不复制到已满共享盘。本包无凭据或签名访问 URL。
