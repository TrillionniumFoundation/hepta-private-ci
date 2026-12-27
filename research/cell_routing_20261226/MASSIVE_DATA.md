# 外部请求的数据来源与派生文件

本目录以 [MASSIVE 1.0](https://github.com/alexa/massive) 作为独立的短请求评测。数据版权归 Amazon.com, Inc. 或其关联公司所有，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 使用。原论文为 FitzGerald 等的 [MASSIVE: A 1M-Example Multilingual Natural Language Understanding Dataset with 51 Typologically-Diverse Languages](https://arxiv.org/abs/2204.08582)，其英文请求来源参见 Bastianelli 等的 [SLURP](https://aclanthology.org/2020.emnlp-main.588/)。原作者没有为本实验或结论背书。

## 本研究的修改

- 从[官方存档](https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.0.tar.gz)读取 10 种语言。主清单保留数值 id、排序后的领域与意图、选中范围、分配次序的摘要、重复标记等派生元数据。将原任务拆成两步菜单，省去槽位。
- 局部运行时会产生 local_text93.json。它只供本地模型分词与核验使用。仓库不发布该文件、完整原始句子或标注人员信息。
- 派生结果含模型选项分差、经中心化及投影的量化坐标、成功标志、版本和计数。仅针对上述公开基准发布。派生资料中来自 MASSIVE 的部分沿用上述署名和许可。模型与 SDK 保留各自条款，见[三个本地模型](THREE_REPLAY.md)。
- 对真实用户不能沿用此发布方法。特征、选项排序、样本编号和摘要都可能泄露请求内容、所属任务或某个样本是否参与训练。此处没有给出隐私保护或可转售训练数据的授权。

## 在已有私有工作目录复核样本

~~~sh
set -eu
umask 077
archive=amazon-massive-dataset-1.0.tar.gz
curl -fL "https://amazon-massive-nlu-dataset.s3.amazonaws.com/$archive" -o "$work/$archive"
python3 -B massive_panel.py "$work"
cmp massive_panel.json "$work/massive_panel.json"
~~~

[读取程序](massive_panel.py)验证整个存档的长度与 SHA-256，再逐行读取所需字段，不展开归档路径。[固定方案](MASSIVE_PLAN.md)规定了抽样和主要假设，[特征约定](MASSIVE_FEATURES.md)规定了选项与量化。共 712 条单语训练、118×4 条开发和 232×10 条测试。表中语言版本不能视为相互独立。训练各端均为 178。训练只有 cooking_query 不足计划数，取到 4 条。开发缺少 audio_volume_other，测试缺少 cooking_query。测试的 general_greet 和 iot_hue_lighton 分别有 1 和 3 个源请求。按原文本和按统一 Unicode NFKC、小写、空格后的标准，测试与训练重复的语言实例各为 2 条。组间源 id 无交集。

## 读入二进制结果

每个模型生成一份元数据和三段 zlib 数据。domain 为请求数乘 18 的有符号小端 int32。action 为请求数乘 2 条路线乘最长分菜单长度的 int32，先原始路线再校准路线，未用位置补零。features 为请求数乘 63 的有符号字节。分差均以当前菜单首项为零点，单位为 2⁻¹⁶。字段顺序由 [flatten](massive_panel.py) 确定。模型字母 m、s、q 见方案。

为通过小文件通道交换，每段压缩数据按原字节偏移每 33,000 字节分一块，末块可以短。每个 JSON 数组依次为偏移、块的 SHA-256、标准 Base64。读者应在解码后检查偏移、长度、散列，再按序拼接，校验整个压缩流、解压后的数组、对应选择和面板。时间是该次实测值，重跑不能要求时间字节相同。
