# Stateful 一次 joint update 的固定输入准备

本目录只准备输入，不执行模型、encoder、loss、optimizer 或 provider。数值执行协议由后续 joint-update 源和独立 consumer 另行冻结。本输入对应 Stateful 源提交 `ec00560891fe10c209606e0c6a8345ddb9bd3199`。

## 固定输入与顺序

唯一 checkpoint 是原 capability archive 的 `checkpoints/supervised_08.f32le`，完整 3,308,588 字节，SHA256 `90fab334794c9dbfae2b1eaf8d64fd97497cd14ca6c615a53686ac18d24b6654`。完整原 layout 为 5,415 字节，保留全部 19 blocks、827,147 参数及原 phase_trainable/train_body=True/steps=4 标记。提取时只复制和哈希参数字节，不解析参数浮点值，不重新选择 checkpoint。

训练顺序固定为 context 8,9,10,11,12,13,14,15，模态顺序固定为 text,image,audio,video。先按 BANK_MANIFEST 的 split 选中这八个 index，之后才打开其八份 E64 vector 和三十二份 target。embedding 为原 F32 words 的直接拼接；mask 由原整数 [1,1,1,1] 明确序列化为 F32，并记录该转换的来源。

Actor 的可见输入只有 embedding 与 mask。原始 target 字节另用于未来训练目标；准备程序只调用已固定 434853f1… 原始标准库 codec 的 decode 做格式准入，不调用 quality、loss、feedback 或模型。清洁 target 的独立解码不构成向 actor 注入目标。

## 两个声明文件

- `head8.f32le`：完整 checkpoint，不是 head-only 参数片段。
- `stateful_train_inputs.private.zip`：37 个 ZIP_STORED 成员，包括 embeddings、masks、32 个原始 targets、完整 BANK_MANIFEST 元数据、原 head8 layout 和逐成员身份 manifest。

bundle 每个名字最长128个 ASCII 字节，原始总量上界1,545,639字节；无ZIP64、无额外字段、无注释的37成员ZIP上界1,557,945字节。加完整checkpoint后，两声明文件总量上界4,866,533字节，满足单件4MiB、合计8MiB。实际运行仍核每个真实大小，不以压缩比例推断准入。原生私有声明JSON上限128KiB、原生运输ZIP上限9MiB、未来ENTRY源码上限属于分别核验的合同；这里不把尚未生成的ENTRY或运行配置冒充已有输入。

完整bank ZIP和旧科学ZIP会作为不透明字节全SHA验证；随后只打开规定的checkpoint/layout、BANK_MANIFEST、train8..15 embeddings与targets。完整 BANK_MANIFEST 含所有split的来源描述，因此本报告会声明解析了全split元数据；没有打开或解码eval payload、输入媒体、旧质量、sites、feedback或其他checkpoint。也不声称本次重新逐项审计了全部295份bank文件。

## 接口

```text
python -I -B extract_stateful_train_inputs.py \\
  --science <固定e59完整ZIP> --bank <固定173987完整ZIP> \\
  --codec <精确434853f1原codec.py> \\
  --protocol <本PROTOCOL.json> --protocol-sha256 <冻结完整SHA> \\
  --extractor-sha256 <冻结提取器完整SHA> --output <不存在的新私有目录>
```

程序在验证原codec全部源码字节后加载其纯标准库定义；不会导入Torch/NumPy/SciPy/mpmath。源码、协议、codec及两原ZIP都有读取前后完整身份。只用create-only写入，保存选中的原始成员、输入ZIP、完整来源/access log和成功或失败receipt；失败有真实非零退出，不能把已生成前缀当可用训练包。外层调用方另保留真实stdout/stderr/native状态，不需新增数值资格套件。

下游在任何restore之前必须重新核完整checkpoint SHA及layout；重新核输入ZIP/所有成员的SHA和精确namespace，并用原BANK_MANIFEST的固定hash及train索引复核packet关系。数据和原参数保持私有，只发布源码和聚合身份。

这些训练context及head8此前已被项目使用。这里没有新的泛化结论，也没有训练成功、梯度正确或因果效应的主张。
