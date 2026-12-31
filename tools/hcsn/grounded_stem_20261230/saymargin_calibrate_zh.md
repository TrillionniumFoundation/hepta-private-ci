# 单独封存六折校准

遵循[预案](saymargin_protocol_zh.md)。使用 Node.js 22 标准库。此时仅复用 saycomp 的匿名 templates。校准目录只需 saymargin_calibrate.cjs、saymargin_core.cjs、sayroute_echo.cjs。在模型与程序封存后再进入新语音的保管和推理步骤。

```sh
sha256sum -c saymargin_calibrate.sha256
node saymargin_calibrate.cjs --selftest
node saymargin_calibrate.cjs < templates > calibration
head -n 1 calibration > weights
tail -n 1 calibration > audit
sha256sum weights audit
wc -c weights audit
```

三件源码不引用保管清单，不读新查询，训练入口只接受标准输入的一项固定内容。首先检查原始匿名训练流共 3,584,954 字节，SHA256 为 `b0ebe52dee0cad09eed18e6b3e30de896e1590c409a904267091db346ab01ae0`。核对完成后才解析和提取特征。标签由[旧模板固定排列](saycomp_protocol_zh.md)恢复，每个词每位说话人两个参考。拒绝不属于该输入的内容。校准完毕可独立重跑，换用不同查询材料时校准程序及其输入完全不动。

第一行是本轮模型。每个参考的 27 维原速帧描述符按 little-endian binary64 写入，连同有声行号、起音指标、长度和校准错误表，不含原始录音、路径或说话人标识。六折评分前逐个解码同一特征字节，每个查询只与另外五人的 140 条参考比较。第二行保存权重摘要、6×6 的实算配对矩阵、原始折外 Q24 向量、错误表和反例数。只有完成全部 23,520 对并核对每个对角为零、非对角为 784 才输出。

与早先 Python 权重相比，本实验使用 JS 特征重建与独立序列化。不声称两种运行时的双精度特征字节一致。声学计算沿用同一固定算法，不使用新查询更新模板。权重和匿名 PCM 都只在隔离目录中临时使用，归档只留摘要和匿名整数证据。

自检覆盖四个非校准输入、每位说话人的 14 组双模板、静音拒绝与 4,096 个错误子集。对后者分别枚举通过固定正负门的合成点和四种追加门，共 147,456 次压缩前后比较。此处的校准得分只用于检验错误表，不能替代新的说话人留出。
