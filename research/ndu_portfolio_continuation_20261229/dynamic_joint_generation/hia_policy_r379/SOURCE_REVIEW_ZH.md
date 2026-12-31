# R379 HIA 有限反馈选择器的只读独立复核

## 结论

对固定的 u8 状态编码，policy.hia 的位提取、两个优先序、强制 STOP、全完成 STOP 和非法值覆盖顺序与已保存策略投影一致。本次未发现这些语义上的阻断项。这里只核源级表达式；Core admission、HIA 到 native 的精化、完整256输入资格及实际调用仍由 Root 经正常工具完成，本文没有执行 HIA、native、原 Python reference 或模型。

## 来源与绑定

完整读取：

/workspace/scratch/282018167c22/ndu_r379_hia_policy_v1/policy.hia

2120 字节，47行，SHA256：
967fa2f62666d69fc28beb3edd3ab8045b7d97e8cf83566dff5309fb4212c278。

保存策略的原完整包：
0ab418a1f2869238d5239141efdf7413626b3be2，
108392字节，SHA256 d9374cf19770fcc467490ba99c36a52d10b0eac777b9e11661cf3e8e1974880b。

其 PACKED_EXPECTED_256.jsonl：
18148字节，SHA256 4fce149f8122967737bd3f1fc28fe0a6d47e7cb91f230b17faffdf206654903e。

该期望文件从原保存动作投影得到；本次没有重新枚举运行任何候选函数来生成期望。

## 位编码与有效域

固定 word=mask+16b+64n，mask=8p0+4p1+2p2+p3。
p_i 是已完成位；b 是整数物理预算，n 是剩余步。

源码分别用8、4、2、1提取 progress0..3，compare.eq(进度位,0) 定义未完成，方向正确。预算用48掩码、剩余步用192掩码，保留的是移位后数值。因此预算等于2比较32，剩余步等于2比较128，正确地识别 b=n=2。

144个有效编码为16种进度×3预算×3剩余步。预算3或剩余步3共112个编码无效。这里的计数是编码集合的有限乘法，不是新HIA执行成绩。

函数入口本身是 u8。宿主必须先验证上下文、有限模型/profile身份及原数据类型；更宽整数不得先截成u8再声称完成非法值验证。context=0及 horizon 的约束不在字节中：horizon=0只准n=0，horizon=2允许n=0..2，均需宿主绑定。

## 两种优先序

按 select(condition, true_value, false_value) 的表达式语义：

- rank2_tail3→tail2→tail1→rank2_action 从内向外覆盖，优先序为 p0、p1、p2、p3，即 [0,1,2,3]。
- rank1_tail2→tail3→tail0→rank1_action 从内向外覆盖，优先序为 p1、p0、p3、p2，即 [1,0,3,2]。
- active_action 只在 b=n=2 时选择 rank2，其余有效可继续状态使用 rank1。

动作码为0=STOP、1..4=e0..e3。所有低四位为1时，所有 unfinished 条件为假，两个尾链都返回0，所以全完成状态选STOP。

第二优先序不可简化为统一 first-unfinished：[0,1,2,3] 在原192状态表有15个反例。源码保留了 rank1 与 rank2 的不同策略，没有作这一错误简化。

## 非法值优先于 STOP

valid_action 先处理 budget_zero OR remaining_zero，然后最后才执行

action=select(invalid_state,255,valid_action).

因此例如 b=3,n=0 或 b=0,n=3 返回255，而不是因为其中一项为0就返回STOP。全完成且预算/剩余步无效也返回255。非法码255表示宿主拒绝，不是停止动作或可派发模态。

0预算或0剩余步且编码有效时返回0。所有内部计算只是常量、位与、比较、布尔组合与select；即使非法编码中间先计算 rank 动作，也不调用生成器、访问策略表或产生外部效果。

## 成本与证明边界

源码只有一个block，按赋值指令计41个操作；8输入位的完整行为域为256。实际 Core/profile接受及编译器如何计操作，以正常工具结果为准，本读审不冒称它们已经通过。

策略代码的零在线风险/H求值来自其源中没有这些调用。它不意味着整个生成系统零成本，也不把先前的离线原动态求值、两次Bernstein运行或保存审计成本消掉。真实联合decoder、上下文编码、输入校验、action dispatch 和执行后的真实状态更新仍由宿主承担。

原有限模型中策略全局最优的数学依据是：全域连续动作顶点归约、64非强制状态严格候选间隔、完整共同后继区间及逐剩余步归纳。HIA源码正确表达保存动作，只接最后的策略执行步骤；它自身不证明那些概率模型和数值前件，也不推广到真实多模态语义总体或神经网络参数全局最优。

审阅状态：SOURCE_READ_ONLY；HIA/native/reference/model/risk/H实际调用均0；未修改源、菜单或Git普通ref。
