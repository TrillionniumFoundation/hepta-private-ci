# V98 Colab：完整收集后的前置映像身份拒绝

## 实际结论

本次正常 Colab 请求已经唯一执行、正常收集并释放。科学入口在 `runtime_inventory` 的 `actual mapped image inode and device` 检查处拒绝；`worker.run` 尚未进入，实际 LP、Actor、候选生成、质量评价和训练次数均为 0。`RESULT.completed=false`、`scientific_result_present=false`、`counts={}`。这是已冻结入口的运行时准入失败，不能据此判断约简后的联合约束是否可行，也不能把控制器的 exit 0 解释为科学完成。

原入口先导入模块定义和 NumPy/SciPy，再完成映像核验，最后才调用科学 worker。因此“零科学调用”不意味着“零模块导入”。原失败只保存联合谓词消息，没有保存具体不匹配映像行；本报告不将失败归因为某种 overlay、内核或库版本，更不声称 Colab 普遍不适用。原门没有删除或放宽。

## 请求与正式终态

科学请求为 `wsp601614-q147-retained-joint-20261220-v98-a`。冻结 CLOUD 源为 214,913 B，SHA256 `7ca1e9fe0acabd3a042dbbde304dca4a5022aa582890825200d0028dd5a9b435`；计划摘要为 `d434f2150f37f77d4f1c04a01dfdf630033097c68bcb725a4ab9604e23bd821a`。实际正常执行控制器为 `1a29e969dd9-d253-b89c`，收集控制器为 `1a29e9f889a-d253-b947`，二者均有完整权威终态、原始工具请求和响应。

正式收集回执为 `actual_collect/COLLECT_STDOUT.json`，33,672 B，SHA256 `1b626e499acd821750852730d2d7166d44657678a365cf105e79c3f7e09d5964`。其最终状态为 `COLLECTED`，release phase 为 `released`，没有缺失的声明工件。原科学 key 没有重投，没有启动配置主机 fallback，也没有自动派发 B。

两份官方回执确认：三个原私有输入共 7,109,135 B，名称、大小与 SHA 均与冻结 manifest 相同；实际子进程 PID 2845 与 BOOT/RESULT 一致。资源保持 CPU soft/hard 45/46 秒、wall 60 秒、AS 1 GiB、单 CPU affinity、nice 15、FSIZE 4 MiB、NOFILE 64。官方 Python 字段为 3.13.18；这仅记录实际版本，不将其冒称本次错误原因。

## 全字节闭合与失败前缀

32 件声明工件及 2 件日志全部取回，共 15,310 B。归档为 12,230 B，SHA256 `ce5e6c0dc9f3b50170225b2f2f82f0ffc18dc888122c2d388961d2af9cd19d63`。本地逐件重哈希均与正式收集 manifest 一致。私有原件留在 `actual_originals/`，不进入公开白名单。

28 个分包的全部字节均与原 INDEX 相同：第 0 包为 3,360 B，其余 27 包为空但仍保留。完整流只含 `BOOT_INTENT.json` 和 `COMPLETION.json` 两帧，payload 共 3,201 B，序号、头、名称、长度、SHA 与原 INDEX 全部匹配。没有缺失科学帧被解释为已完成计算。

原 `RESULT.json` 为 1,554 B，SHA256 `7069f6742a84d9a5a5b7142796b9af78a78deb42d3af410279153a1dc67acd03`。入口记录 CPU 0.49851065 秒、wall 0.592996201 秒；完整分包收尾后进程 CPU 0.572985487 秒、子进程 wall 0.651487637 秒，最大 RSS 126,552 KiB。上述为实际前置失败和收尾成本，不是 LP 耗时。

首次本地 after-only decoder 错把第二帧预期为 `ENTRY_ERROR.json`，在已写 BOOT 后断言失败。该错误与部分目录保留在 `actual_decoded/`。修订 decoder 在独立 `actual_decoded_v2/` 依照真实 INDEX 读取两帧，未重跑任何科学；其 `PACKET_CLOSURE.json` SHA256 为 `4892d513e11e01162172199bcd3efcd3e97134dd69f245e27781a89a7ef83817`。

官方私有输入回执在 child 结束后仅把 `all_file_bytes_unchanged_after_child` 从 null 改为 true。依据已固定的正式 `colab_private_protocol.py`，用最终回执还原该单字段，得到与 BOOT 中 before 哈希逐字相同的规范 JSON。该 before 字节仅用于生命周期比对，不冒称另行取回的原件。绑定记录 `actual_decoded_v2/OFFICIAL_RECEIPT_BINDING.json` 的 SHA256 为 `298eae7cc32149f135aa44fcdab78356bac05a7b1b26d222c4dfd76d44736b76`。

## 科学范围保持

原问题仍是固定表示下的 Q147 + z8 联合族，固定原 P196 中心、原盒、总平方预算 16 和 τ=2^-20。V97 的精确约简证明未被本次环境失败改变。原 V95 的 nit=1000、x=null 仍只表示那次求解没有返回端点；本次 V98 连约简后的求解器都未进入。

后继若采用映像诊断或另一个正常配置主机，须使用独立、明确绑定本次失败的请求身份，保持科学源、输入与数值/资源门，并保留原始失败。本报告不包含后继科学派发授权或任何可行性、收益、原生部署结论。
