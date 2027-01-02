# 原 FUTURE 输入恢复：固定视频任务的实际结果

三个缺失的原 FUTURE 文件现已恢复，合计 **417,792 B**，长度与原 SHA256 全部相同。这闭合原输入缺失；新的 future-image/video 任务仍需自己的模型、law、费用、输出与 owner 资格。

## 1. 不改变数据选择的恢复路径

复用原 V2 在像素读取前固定的 21/7/6 captures 和原顺序，仅恢复每 capture 的 frames 4、5、6、7。来源仍为 [DAVIS 原官方归档](https://cgl.ethz.ch/Downloads/Data/Davis/DAVIS-data.zip)，对象长度 1,958,016,855 B、ETag 为 `"74b4f757-585a1da143ce4"`。原对象可用性先经 HEAD 核对；本次三个阶段随后分别冻结源并运行一次。

| 阶段 | 已完成的实际工作 | 结果 |
| --- | --- | --- |
| 索引 | 2 次 HTTP range，读取 1,629,674 B；解析 14,038 项 central directory，固定 136 个成员 | exit0；约 19.4881 s 内部墙钟；未取图像成员 |
| 取回 | 8 个并发 worker、136 次请求、0 重试，读取 26,591,230 B；目标压缩成员本体 17,668,882 B | 136/136 成员 local header、长度、CRC 和 JPEG 完整性通过，exit0；约 124.4504 s |
| 固定解码 | 136 次 JPEG 解码、RGB 转换、32×32 BILINEAR、NumPy uint8 C 序及原 capture/frame 顺序拼接 | 三个原 pin 全匹配，exit0；模块导入后约 0.322911 s |

取回范围为每个 local header、名称、最大合法 extra 长度和已固定压缩成员长度，故读取总量大于成员本体；额外范围没有进入图像解码或样本选择。以上内部墙钟不等于完整路由、传输或归档成本。三阶段共 0 模型调用、0 训练、0 新质量评分；解码读取未来像素是输入恢复操作，后续模型选择必须仍遵守训练/开发划分及 target 揭示规则。

## 2. 原字节验收

| 文件内容 | 字节数 | 原 SHA256 / 本次恢复 SHA256 |
| --- | ---: | --- |
| train FUTURE | 258,048 | aaf8ee682d9140ed0ca8f9789b0d4784dbb65005d79a804666a5ec3d7a691f24 |
| validation FUTURE | 86,016 | 21bc49498e1830d6d2c38151cd444b230e538fe9df808309e51965d0bd066b68 |
| test FUTURE | 73,728 | 654428065b2491d3f85fdb36b3170be2f30e9c8a6843a4ed75d5c2be0ab40f83 |

实际解码环境为 Python 3.14.4、Pillow 12.1.1、NumPy 2.3.5、libjpeg 8.0，self 最大 RSS 45,256 KiB。它与原预处理环境不同；验收依据是全部原输出字节匹配，未宣称软件环境复现。

根端只读复核重新解析保留的 14,038 个 central entries，逐件核 136 个选中成员元数据，逐段核 136 个 RGB32 帧块的顺序与 SHA256，并核三份完整原 pin、12 个传输页和原 archive 成员身份。该读回没有再次解码 JPEG、缩放或运行模型。

请求的宿主 CPUQuota 为 100%；索引 MemoryMax 128 MiB，取回及解码为 512 MiB。原结果记录实际退出、耗时和请求配置；本轮未另做持续 cgroup 峰值测量，不能把请求参数当作完整资源测量。

## 3. 复现与保留范围

三个 `source/*_source.py` 是此次实际执行的原字节，源身份见 SOURCE_IDENTITIES.json。原路径和 create-only 输出在源码中固定；直接重放会拒绝已存在的执行目录。需要新执行时应另立任务和明确路径，不覆盖原结果。

ACTUAL_PUBLIC_EVIDENCE.zip 保存索引、成员计划、取回结果/事件、解码完整结果和根端读回，逐件身份见 PUBLIC_EVIDENCE_MANIFEST.json。该公开包不含像素或权重。完整授权包另保留三份 FUTURE 原输入、ZIP tail/central 元数据、三个实际源和私有运行回执；源 JPEG 与完整 range bodies 仍保留在原执行位置。

原远端运输包为 722,092 B / SHA256 `2eb290d23d56334b2cc54adbe7f1538f36b5c295f13185f47ce3bdab69a263f6`。增加根端读回的最终私有包为 722,685 B / SHA256 `f8e6a5e2b71707cba08808fb0b70a5c4103aa3f82ca5150d73e7c245f7c96aaa`；15 个原成员字节不变。原 manifest 的 `frames_included=false` 指源 JPEG 对象；FUTURE 的解码 RGB 字节已包含，根端注释明确了这一范围。

## 4. 对原目标的作用

这份恢复允许继续[同 context 的 future-image + future-video 任务 B](../image_atoms_recovery_and_task_audit_20270101/COPY_TASK_ALIGNMENT_ZH.md)。它不把 frame 3 的重构 copy 解释成 frame 4 的零误差预测，也不把已暴露的 21/7/6 开发划分重新称作独立测试。新 27 项目录必须绑定新的目标、同 capture 配对训练 law、合法 persistence 输出、完整费用和终值评分；原 R5、Copy5 与旧视频 V2 的资格分别保留。
