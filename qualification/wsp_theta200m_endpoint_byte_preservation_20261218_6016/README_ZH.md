# Theta 实际输出权重归档：已审源码与部分原件保全

这批交付记录两份已经生成的实际 checkpoint 的传输保全，新增模型、前向、反向、优化和端点选择均为 0。原三臂实验与逐例配对核验已经完成；准确率为原模型 85.12%、encode-decode 39.64%、固定每 window 10 步 latent Adam 58.75%。最后一臂属于重构能力恢复，仍低于原模型。其完整结果另存 qualification/wsp_theta200m_saved_output_paired_20261218_6016。

## 当前原件状态

远端原 ZIP 长 158,747,076 B，SHA256 为 bf478a1d88c331c854cdca78c18d5915dc0b9cdbd4208f589c3277559444586a。它包含两个各 85,383,224 B 的实际 safetensors 与原内容清单。当前仅 176 / 2,423 个原 64 KiB 块完成逐块 SHA 和写回核对，共 11,534,336 B；本地稀疏 .part 的完整长度不能算作实际已收齐字节。

已核验部分及此前成功、失败、未知读取记录完整保存到独立 Library 备份（ID 和整包 SHA 见 DELIVERY_STATUS.json）。这个部分备份不是原完整 ZIP；原完整端点 ZIP 的 Library 保存次数仍为 0。元数据、全部轨迹与三份逐例输出已独立保全，不依赖当前未完成的大包。

## 已冻结的字节路线

复制器只读原 ZIP，前后核完整 SHA 和 immutable version，把尚缺的 2,247 个原块分为 4,493 个有 SHA 绑定的 UTF-8 Base85 sidecar。官方多文件读取仍遵守每次最多 6 个文件、每文件最多 42,000 B、完整响应最多 262,144 B。没有修改服务上限。接收器先保存原 ingress；整批验证后才写同一个 partial inode，并要求原 64 KiB 完整块 SHA 和写回字节相符。失败原文保留，成功响应仅在可从已保存模板与原字节精确重建后删除冗余 ingress。

实际复制 RESULT 和完整 manifest 已取回：压缩清单 513,265 B、解压后 1,749,055 B，两份完整 SHA 均匹配原复制器输出。共 8 个固定版本范围、9 次读取，保留 1 次失败。批量接收的独立 controller 审阅发现跨 attempt 的未决重入和 preexec 问题，正在最小修订；实际数据请求数仍为 0。正式批次将在源码修订审阅和输入准入冻结之后开始。

初次返回和第一次同 key/原请求对账都是 outcome unknown，后续 SSH255/deadline 也完整保留。第二次完全相同 key/原请求对账返回原 session 的实际运行 PID；随后原 PTY 已明确 exit0、output_complete=true、capture_error=null，实际 RESULT passed。复制 worker CPU 5.065497936 秒、wall 7.583167767 秒，前后两次完整原 ZIP SHA 相等。所有未知历史原文保留，不将其改写为已知零次进程；没有更换 key 或原源码。

## 审阅与验收范围

HIA 完整审阅复制器、Bootstrap、冻结请求和协议。Neuron 完整审阅接收器两版，以及最终 ZIP 验证器两版；原缺陷、修订差分和审阅原文均保留。复制器的 120 秒 SIGALRM 在 worker 解析协议后安装，不覆盖前置 Bootstrap/fsync；CPU hard limit 是同进程总量，而结果 CPU 计数扣除 worker 起点。不能称为整个启动至退出的 120 秒墙钟硬限。

最终验证器目前未执行。全部 writer 终态且 2,423 块齐全后，它必须核对 176 个旧回执、2,247 个新路线回执、每块实际 SHA、完整 ZIP SHA、三个唯一成员、原 manifest 和两个完整端点 SHA。通过后才把同一 inode 改成原归档名并向 Library 保存原完整 ZIP 一次。源文件与冻结协议没有因控制通道错误而修改。

本目录只包含源码、协议、静审、摘要和传输回执，不包含任何 checkpoint、Base85 权重页、逐例数组或二进制归档。包含 source Base64 的完整启动请求仅编码这里已给出的 Python 源码与协议。Git 分支为独立研究证据分支，不更新 root 正在使用的主研究分支。
