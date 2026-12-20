# 原始媒体 bank 的无损重组

本目录的三个二进制分片逐字节来自已记录的 `bank_originals.tar.gz`。分片和整体的大小、SHA256 与 Git blob 身份列在 MANIFEST.json。

在保留本目录结构的 Git checkout 中运行：

```sh
python3 REASSEMBLE.py --output /absolute/path/bank_originals.tar.gz
```

程序先核对各分片和整体归档身份，再写入新文件并完整读回。已存在且逐字节相同的目标只作核对；已有不同内容的文件保持原样并报错。程序不会解码媒体或调用任何模型。

整体归档为 1,197,506 字节，SHA256 为 `dc4935329d560550f84865584f2474f75160c94b5a806ea7875ad3126f861c52`。原 bank 含 145 个文件、共 1,789,527 字节。其原始 manifest、来源和接收记录位于上级目录的 ROOT_ORIGINALS.json 与 ROOT_RECEIVED.json。归档中保留原文件名和原字节。

该归档补齐全参数单步实验的媒体输入。生成输出的原始归档另见 `full_theta_recursive_actual_v1`；独立媒体解码与质量复算见 `full_theta_media_receiver_v1`。重组成功是原始文件恢复结果，不改变训练候选未通过全部质量门的结论。
