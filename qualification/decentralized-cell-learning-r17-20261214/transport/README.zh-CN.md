# Direct 云入口的无损运输编码

**已在本地解决源码体积门槛：自包含入口为234,128 UTF-8字节，低于Colab的
262,144字节上限28,016字节。原ZIP和原实验入口逐字节不变。** 这里没有运行
模型实验或启动远端任务，也没有修改router、权限、数值方法、冻结输入或统计协议。

## 可交付入口

提交 [built/direct_transport_task.py](built/direct_transport_task.py)，不带额外参数。
其SHA-256为：

`0e33f4c8d726e32b86bd43917224105a49f263012f93c7c9800a4006d1e44062`

该文件完全自包含，不需要Colab私有input refs，也不从网络拉取依赖数据。它恢复
原PAYLOAD并核验完整原入口后，在独立namespace中编译执行原入口。原入口仍调用
`direct/run.py --mode full`，保留18组运行和550秒subprocess超时；所有原始输出名、
数值与覆盖检查保持原样。原ZIP中的全部23个成员均保留，没有删除unused manifest
inputs。包括5个NPZ内的22个成员，共核验45个成员的plain和stored字节。

|对象|字节数|SHA-256|
|---|---:|---|
|原cloud_bundle.zip|293,795|2a20b5294be705bd907adf34e4d3f3cce7e4a068a1f76e2e39db500c1400bde3|
|原direct_cloud_task.py|395,440|439f159317edad96c7c242b85dc5a54374c5a27be7619889eddba34735c2a3ec|
|展开后的canonical JSON模型|2,840,138|7275e36f4f582cbcdf99e7e61860d91c8fa7aebdc4ecc2286111be5b4d133c32|
|LZMA运输模型|181,636|146ad0d0c2aab203922e479c25419fdc0dfb4b31e235d58cd3b76e13e676715c|
|新自包含入口|234,128|0e33f4c8d726e32b86bd43917224105a49f263012f93c7c9800a4006d1e44062|

这里的体积减少来自运输表示，不能表述为训练、求解或模型执行加速。

## 为什么能无损缩小

原ZIP包含已deflate压缩的NPZ。再次压缩这些压缩流，难以利用NPZ各数组之间的重复。
编码器先读出每个成员的原始plain字节，对NPZ再拆开一层，把数组原字节放入同一个
JSON模型。所有plain内容采用base64，模型整体用LZMA压缩，再用base85嵌入源码。
跨数组的重复因此可由同一个LZMA编码器处理。

ZIP局部头、ZIP64额外字段、成员间字面片段、central directory及尾部全部原字节
保存。对每个deflate流，编码器枚举zlib raw-deflate级别1至9，记录能逐字节重建原
stored流的第一个级别及所有匹配级别；找不到匹配会失败，不重新打包原ZIP。解码时
依次验证plain size/SHA、stored size/SHA、每个内嵌ZIP、完整外层ZIP及完整原入口。

构建环境的zlib为1.3.2。云端可以有其他zlib版本，但只有其实际压缩字节通过原SHA
才能继续；版本变化若导致输出不一致，会在原入口执行前失败。没有为了兼容环境而
修改原SHA或接受等价但不同字节的容器。这一可移植性约束仍需实际云端执行确认。

## 运输收据与完整时间范围

除原来的 `direct_artifacts.zip`、`direct_execution.json` 外，云任务应额外回收
`transport_receipt.json`。收据记录是否完整重建、45个成员身份、原ZIP/入口身份、
构建及运行zlib版本、重建CPU/wall、原入口是否开始/完成及外层wall。

外层计时从新脚本第一个时钟采样开始，包含后续标准库导入、LZMA解压、重压缩、
所有哈希、恢复/编译和原入口执行，截止收据序列化前；不包括解释器启动、解析源码
及平台排队时间。重建CPU是当前进程CPU，不伪装为实验子进程CPU。原入口自己的
wall/child CPU继续保留；比较总运行代价时应使用额外外层wall，不能漏掉运输开销。

重建或原执行发生Python异常时，finally会保存失败收据并继续抛出原异常。外部强杀
或主机中断仍可能阻止收据写入，不能把缺失输出视作成功。收据采用create-only，
不会覆盖同目录已有证据。

## 本地实际核验

[built/build_report.json](built/build_report.json)记录编码级别和完整输入身份。
[built/validation_report.json](built/validation_report.json)记录独立验证结果。
构建自身约6.42秒；它只进行字节读取、压缩、解码和源码编译。

之后以独立Python进程执行真正生成的入口，并明确带
`--transport-verify-only`。该模式完成全部运输还原和哈希核验，跳过原实验，收据
明确写出 `verification_only=true`、`original_executed=false`。实际结果为exit 0：

|测量|本地一次结果|
|---|---:|
|重建wall|0.266188秒|
|重建当前进程CPU|0.262117秒|
|外层wall|0.266191秒|
|完整plain/stored成员核验|45|
|原ZIP/入口逐字节相等|均通过|

五个有针对性的损坏注入均被拒绝：运输压缩模型字节变化、成员plain变化、模拟zlib
输出变化、central directory字面字节变化、原入口后缀变化。后四项在内存中重新
封装运输模型，专门核验内层原身份约束，未改任何冻结输入或交付文件。

这些检查解决源码体积和本机字节回收问题，不是Colab/Kaggle执行回执。原Kaggle
任务的reconciliation仍由root观察，不能因本地编码成功就认定其未启动或重发同一实验。

## 可复现构建

需要Python标准库及原来两个已冻结输入；所有输出目录必须不存在：

```bash
python3 -B build_transport.py \
  --bundle ../r17_direct/cloud_bundle.zip \
  --entry ../r17_root/direct_cloud_task.py \
  --output reproduced
python3 -B validate_transport.py \
  --built reproduced \
  --bundle ../r17_direct/cloud_bundle.zip \
  --entry ../r17_root/direct_cloud_task.py
```

重建报告中的wall/CPU随运行环境变化；解码后的两个原始对象必须始终通过原哈希。
新运输文件本身也受 [MANIFEST.json](MANIFEST.json) 绑定。派云时使用默认执行模式，
不要传本地核验专用参数。
