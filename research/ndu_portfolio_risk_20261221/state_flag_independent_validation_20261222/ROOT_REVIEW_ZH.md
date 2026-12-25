# 新域输入审计与适配器：root 审阅
root完整阅读来源、采样接口、协议及163行适配器；对9件候选身份、AST和两份官方test文件的固定metadata进行核对，尚未下载数据或运行适配器。
冻结的两个test长度/SHA与TensorFlow Datasets提交ab25353173afa5fa01d03759a5e482c82d4fd889的原文件逐项相同；该原文件逐字附存，train记录只作完整metadata保存，不安排获取train数据。
Keras官方MNIST说明、UCI官方optdigits说明及CVDF镜像说明亦已直接读取，数据域、形状和来源许可表述与其一致。

## 接受的实现选择
- 已保存的四数组前缀身份和16张量F32→F64一致性用于说明512来源及父模型，不能把剩余566条当未训练验证集。
- 新域固定全10000原test顺序，完整28×28画布整数面积权重、F64除法再F32、固定新id和噪声次序；无需把两域处理差异包装成IID等价。
- 旧3个c在新评价前固定，baseline与edit逐seed同形状配对，末16行保留；不按新结果重新挑c或删失败批。
- 旧full-tree P/q52和selected-only之间的8项接口有明确未闭合范围，新精确midpoint保留独立profile。
- adapter尚需格式/几何/重复性资格及实际输入身份核验；模型评价入口和runtime另行冻结，当前AST不能替代运行。

## 授权与文稿修正
用户已授权持续推导、实验、实现和自动推送GitHub，无需再次征询。原候选PROVENANCE末句的“取得一次固定预算评价授权”改为完成源码/运行时/产物冻结后执行；这是一处流程文字修正，不改方法、数据或资格门。
原candidate_v1及其manifest保留，本文目录重新列出修改后的manifest；mnist_adapter.py的d7a976707cbd91ec660844786106c9ac33e02f29cebaf37ec2a64ed2296b2091完全未改。当前真实dataset/model执行数均为0。
