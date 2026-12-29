# 视频 V2 固定来源的三次传输与解码前冻结

采集计划保持 `7f4c7374e69d1c1e17c8f84763542c64691ff40c20672941fcb36e89c61f066f`，
34 个 capture、每个前24张 JPEG，共816个成员。模型、训练、选择协议保持
`PROTOCOL_V2_ZH.md` SHA `90beb33420438a5bc331fb0ef869c4a8be35ee7b03a82e84ef86267b282fcc53`。
重试只处理传输失败，不根据像素内容、预测误差或验证结果换数据。

| 原始执行 | 实际结果 | 原始回执 SHA256 |
| --- | --- | --- |
| attempt1，8 workers，600秒，128MiB body上限 | 505/816完成，exit1；保留错误及中断的partial | cf55d6326bc321eaf9f5a8b206635bdf79e267c3f707fb6a8c3ce61988967f31 |
| attempt2，原311个缺口，8 workers，600秒，64MiB上限 | 309/311完成，exit1；另2个read timeout | 172163a8467951518aa02577673ffdd3510468675cd0821e84ee09fe2c2e6fe7 |
| attempt3，仅原2个缺口，2 workers，90秒，2MiB上限 | 2/2完成，11.782248秒，exit0 | e1084ea231d963db1b82275b5079ae9e9e6d4636f238280deb96680e2749b003 |

第三次仅请求 `paragliding/00005.jpg` 和 `scooter-gray/00003.jpg`，声明的两个
range body合计209,962字节。三次复用原冻结的JPEG worker，检查206、固定ETag、
完整Content-Range、本地/central ZIP头、解压长度和CRC；尚未调用图像解码或模型。
三个总上限的和为194MiB。由于第一次有未形成完整回执的partial request，这个上限
和全部JPEG的字节和均不能当成真实接收网络字节的精确测量。

`collect_jpegs_attempts3_v2.py` 重新核对每个计划成员唯一成功来源的实际文件、
SHA256、大小及central CRC，必须分别选中505、309、2个成员。它只创建一个新的
集合身份清单，不移动或复制原JPEG，不改写前两份 `completed=false` 的失败原件。

实际解码入口固定为 `prepare_rgb32_collection3_v2.py`：只接受新的三次来源清单，
仅从三处明确的attempt目录读取，继续使用原设计的JPEG→RGB→Pillow BILINEAR
32×32→uint8处理。旧的单次/两次收集与解码候选保留为未执行历史。

解码产生私有train/validation/test三个npz和DATA_MANIFEST。解码本身不选择模型、
不计算测试指标。随后训练程序只读train和validation；全部四个arm/seed的checkpoint
选择写入SEALED_SELECTION之后，才加载test进行固定评估。来源预处理与模型测试
访问采用不同的口径，不把预处理已读取JPEG字节说成测试文件从未被任何程序读取。

这一来源修复没有改变两seed、400步、六个test capture、比较基线、数值资格门或
480秒科学资源上限；原V1负结果不受影响。
