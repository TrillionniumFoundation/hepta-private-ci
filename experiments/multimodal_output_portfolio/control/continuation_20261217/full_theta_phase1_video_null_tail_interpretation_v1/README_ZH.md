# 已冻结 R4 video-null family 的静态结果判读

本包是冻结执行包3b16bcbf8dd1e72d4f7ee5b68537189eea378efa之外的数学附录，不修改其源码、输入、预算或三个λ菜单。当前没有R4实际结果，本稿不填运行状态。

新增内容：

1. 由实际模型和tree调用证明的条件因果范围：每context节点0…6及49个非video payload应不变；仅两个video-first child节点7/8可先受feedback变化影响。
2. full93 c2/video三law的原始精确缺口；原legacy缺口要求至少25898个1024加权SSE改进单位，不宣称现有方向能够提供。
3. 固定实际view/mass条件下，48-row受限支持的整数质量容量上界；明确这是共享参数可达集合的矩形外松弛。
4. 从保存X、B、c和checkpoint可精确分离的参数级null残差与写入误差；缺少实际preactivation时不进行kernel唯一因果归因。
5. 两个video-first节点的局部TV分解、原菜单全部出口的合法解释，以及结果到达后有明确数据范围的信息增益分析。

THEORY_ZH.md是完整正文；SOURCES.json列不可变源码/事实针及实际阅读范围；DATA_EXCERPT.json直接复制full93 endpoint中的三个失败质量行及参数身份，未重算quality。P只纸面核了第5节的矩形SSE上界条件，不记为全文独立peer。

作者新H、模型、VJP、LP、codec、RREF、方向生成、编译/AST与Git ref调用均为0。仅做源码阅读、现成JSON原字段摘录和普通不可变Git文本保存。原first failures/UNKNOWN、full93拒绝、quarter79/96保留、θF=null均不变。
