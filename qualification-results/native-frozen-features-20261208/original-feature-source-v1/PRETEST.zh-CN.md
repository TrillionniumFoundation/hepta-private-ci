# 完整 frozen feature 原件重建（PRETEST）

新 readout Dataset 要从当前 Memory 实际引用的原 source 重建全特征。这个小阶段只解码精确 feature-only 七帧：原 basis/request/response/operations/plan/private implementation/elapsed。原 basis 必须与新 authored root 完整一致；沿用原过程内容核验器，重算完整1024 FP32、任务绑定和 forward/token 成本，最终要求 reconstructed source 全 bytes 相等。legacy prediction 域、缺帧及多余字节都拒绝。

这只是内容重建，不包含签名/ACK/current/Replay/ModelUpdate。新 Dataset 后续必须由具体 owner 验证这些门。人工协议原测试加了完整 cold decode 与 tail 拒绝断言；未运行 Rust 或任何模型/程序。
