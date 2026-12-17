# 冻结实验制品的独立回收校验

`source_original.py` 是原科学请求的逐字节恢复源，SHA256 为 `6b09ad437608897f05be1b18be7b21bfbcdaf951285deea862603ee66cab7866`。科学请求保持 `ndu-generator-step-projection-20261215-v1`，冻结代码基线为 `0258ddd19087b9b55c33b6df80abd253eb3ccf2c`。

原请求在尚未提交 kernel 时，通过支持的 allocation-absence reconciliation 进入终态；见 `original_request_retirement.json`。重新分配采用独立 transport request `ndu-generator-step-projection-20261216-attempt2`，保持原科学源、T4、600 秒执行上限和 19 个制品。回收等待上限不改变科学执行预算。

## 校验入口

`verify_transport.py` 读取实际 router collection receipt，要求外部独立获取该 receipt 的 SHA256，逐级绑定 19 个制品、transport index、256 KiB chunks 和恢复后的文件。所有 ZIP 使用原协议的 ZIP_STORED；单个 ZIP 必须严格小于 30 MiB，集合和重组总量分别不超过 512 MiB。校验拒绝重复成员、目录逃逸、符号链接、未声明成员、偏移缺口、非布尔完成字段和输入变化。

```bash
python -B verify_transport.py \
  --artifacts /absolute/path/to/collected-artifacts \
  --output /absolute/path/to/new-reconstructed-directory \
  --router-receipt /absolute/path/to/router-receipt.json \
  --router-receipt-sha256 EXACT_INDEPENDENTLY_OBSERVED_SHA256 \
  --transport-request-id ndu-generator-step-projection-20261216-attempt2
```

输出目录必须不存在。失败会保留已恢复内容、部分文件和失败回执供诊断；重试使用新目录。校验器不执行恢复的 Python，不加载或反序列化 checkpoint。`integrity_complete` 只描述传输完整性；科学脚本报告的完成状态另列为 `scientific_complete_reported`，科学结论还需要检查训练轨迹、预算和评估数据。不要制造 receipt、修改哈希、或用本地合成字段替换实际 collection 结果。

## 已运行的工程验证

`test_verify_transport.py` 的 15 个离线测试在 Python 3.12.16 实际通过；unittest 用时 0.115 秒，进程总时长 0.221 秒，退出码 0。`independent_test_receipt.json` 保存两份执行源码的字节数、SHA256、Git blob 身份和完整测试日志。

测试覆盖正常恢复、空文件、错误外部锚点、制品损坏、逐块及整文件错误哈希、目录逃逸、偏移缺口、额外 ZIP 成员、重复 JSON 字段、布尔计数、字符串伪布尔、保留科学失败、输入变化和已有输出保护。这些离线验证不执行科学实验。
