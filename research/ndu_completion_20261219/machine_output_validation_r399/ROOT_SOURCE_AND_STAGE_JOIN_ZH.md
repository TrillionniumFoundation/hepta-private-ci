# Machine32 最终源码、物理准备与主审接合

本文件接合已冻结源码和已经发生的准备操作。它不把源码验收当作32路模型实际结果。

## 最终来源

- 完整62成员源码包：2597933 B，SHA256 29d669648e511b862262c3b869d8a762ccabf295f56e493fa823bbc18e44ffe7。
- 最终独立物理源码peer：765012 B，SHA256 e21b337cccc03b7a78b225fb8e51d2114fa61335d1611afef4fbc87d5b801ae3。
- 最终合同接合补记：90002 B，SHA256 da15f4b2a095f55b042cc043594a836adfe327535133470bba0b648bf13ffaf6。
- 原完整准备操作包：1254044 B，SHA256 0887aa12b1de1c71b95fd75c3756d82aa958719885c57da89c906421d5ac6375。

root已逐件核对上述原包和成员字节。六个计算模块、worker、publisher、bootstrap、decoder、inbox、preparer和组装器按原文本分批保存为可审代码；本提交再保留完整来源闭包和历史版本。

## 准备操作已确认

唯一准备H操作 rog/1a2d3f1e3c7-5600-3284，正常退出0，full/durable，stdout38939 B、stderr0 B，双EOF。
原stdout SHA256 efae50b1af07e676df977a8a0e39afa4d95db6b741f84c5064175c45a7b995c5。
保存数据的76项接合包括14件来源前后、6输入、胶囊和清单副本以及实际配置绑定；全部通过。
本准备操作0 Torch导入、0模型、0训练、0科学worker启动。
实际ROG绑定为2215 B / cd68b9538052115a48da926ffc4e35403eb22af3694d773a630ada8a9439656b，等于冻结期望绑定。

## 优先云端当前状态

正常计划 ndu-r399-machine-mix-282018-colab-qiqian-v1 已固定SOURCE 247496 B / 4d0ab2aa70c3efeb1a38449616fc7812a8f6370ace46dbabfed94704dbad7a4e，6输入8156017 B，25输出声明。
唯一execute外层H rog/1a2d3f9b4fd-5600-3331 已退出0，full/durable，完整stdout17394 B / a559858b29bf5556942c79ddd0d11e5610af423398eea70caae6db5ec2078874，stderr0 B。
其路由器结果为RECONCILIATION_REQUIRED；allocate、bind和submit_local已确认，run未知。原provider adapter job为672ee637-b169-44e6-996f-f9704914b686，owned runtime/kernel均已取得，提交次数1。OSError未被解释为未执行。
首次并发inspect仅返回ACCOUNT_OR_REQUEST_BUSY；第二次只观察原任务，仍报告未知。正在走原任务的collect路径。尚无32路科学结果接受，也未启动ROG科学后备。

## 科学接受仍需实际证据

固定工作为4分支各8个B8调用，32次forward、0BP/0优化器；128样本只使用验证集预先冻结的两个输出权重。
验收还需要原worker终态、完整来源与输入前后检查、所有返回字节、38个二进制结果、真实事件及逐坐标混合误差、12个固定NDU点区间和原输出分片完整回读。
真实费用未知；图像和语音的既有任务是自重建，COPY的质量上界分析另存output_activation_frontier_r399。本实验只检验固定推理/组合实现与计量，不能单独证明语义生成或多模态foundation能力。

原RESOURCE_AND_EXECUTION_CONTRACT.md保留当时SOURCE_ONLY描述；后发生操作以本文件及原actual包为准，不回写历史声明。
