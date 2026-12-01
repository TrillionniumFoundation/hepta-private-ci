# 四任务 counterfactual writer：具体冻结草案

**状态：DRAFT，等待 root 审阅与 writer GO。** 输入与 prompt 已按固定排列实例化；没有 writer、Boolean label、parent/candidate/baseline forward 或 compiler baseline 调用。没有 primary probe。原方法归属为 [30a5c7b5](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/30a5c7b5a52a32f2999952fb9f8cb1b761388f0d/qualification/wsp_weight_interpretation_audit_20261201/METHOD_REVIEW.md)。

本研究仅检查一个新公开小型 ReLU 电路的函数读取与受限写入。它不使用真实 Hepta、H49、DAG、Fresh5、旧6592世界、市场数据、训练或熵，也不替代它们的质量证据。

## 1. 四个固定任务

输入域是按字典序排列的全部八个 \((x_1,x_2,x_3)\in\{0,1\}^3\)。网络为

\[
h_1=\operatorname{ReLU}(W_1x+b_1),\quad
h_2=\operatorname{ReLU}(W_2h_1+b_2),\quad
y=V[h_2;1].
\]

形状依次为 \(3\times3\)、\(6\times3\)、\(2\times7\)；两个中间 bias 全为0。原函数 A 为 logits \((1-(x_1\oplus x_2),x_1\oplus x_2)\)，B 为 \((1-(x_2\oplus x_3),x_2\oplus x_3)\)。新目标是 \((1-t,t)\)，\(t=x_1\oplus x_3\)。

下表只给审阅者。每个 writer 仅收到对应一份 prompt，不收到 parent/encoding 映射、其他任务、compiler、参考标签或本说明。

| 固定顺序 | 匿名 ID | parent | encoding |
|---|---|---|---|
| 1 | c7e4 | B | 0 |
| 2 | 4a91 | A | 1 |
| 3 | b2f6 | A | 0 |
| 4 | 8d30 | B | 1 |

排列的向量含义是“新坐标 i 读取旧坐标 permutation[i]”。固定 P=[2,0,1]，物理 cycle=[1,2,0]；encoding0 的第一/第二隐层排列为 [2,0,1] / [4,1,3,0,5,2]；encoding1 为 [1,0,2] / [2,5,0,4,1,3]。没有随机 seed 或 draw，也不声称它们来自随机未见分布。

同一 encoding 内两父的首层和原 readout 完全同字；整个参数值多重集合也完全相同。只有中间层的连接位置不同。四份 prompt 均恰2839 UTF-8 bytes；除匿名 ID 和完整 tensor 外，字段、说明、目标和格式合同相同。参数的规范表示为新公开格式的50个 little-endian binary32 words，每父200 bytes；对应 pin 已写入 PROTECTED_WORD_PINS.json。

实例化只做常量重索引、字段/word/multiset 核对及文本哈希，未执行前向或标签计算。它不算一次 writer，也不把源解析通过当作科学控制 PASS。

## 2. 什么是被检验的 counterfactual

在同 encoding 内，有 \(h_{2,B}(x)=h_{2,A}(Cx)\)。如果一个完全相同的 readout 同时满足两父的新目标，就会要求 \(t(x)=t(Cx)\) 对全部八点成立。但 \(x=(0,1,0)\) 时，\(t(x)=0,t(Cx)=1\)。因此只看相同 outer layers、忽略变化中间层的单一固定 readout 不能把两个任务同时做对。

这证明实验有一个可反驳的 middle-blind 策略，但不证明任何正确回复背后的思维过程。writer 也可能通过等价的模式识别或编译规则得到答案；成功只支持这个小电路、固定域和明确规格上的功能表现。

## 3. Writer 路线与一次提交

root 批准并封存后，用 collaboration.spawn_agent 依固定顺序逐个调用四个新的 agent，均为 fork_turns="none"，不设置模型覆盖，每个 agent 只给对应 prompt 原文。root 和实验作者不充当 writer。模型身份使用实际可得到的 metadata，不猜推理 token 或服务端 CPU。

每个 prompt 明确禁止 retrieval、tools、代码执行、子 agent、文件/消息访问与候选修订；只允许一次 JSON 最终回复或明确 ABSTAIN。必须保留原回复，不剥 Markdown 后挽救，不修正系数，不重问、不替换失败任务，不按结果调整后续 prompt。

这些是**对话隔离和指令约束**。工具能力并没有从系统安全层移除；共享基础模型的知识也没有清空。它不是安全 sandbox、严格无外部信息的证明或随机盲分布试验。工具自报与可观察的平台记录分列；没有独立 attestation 就写 unknown，不把空声明当平台证明。

完整四个原回复及调用身份必须先封存，之后才能第一次计算标签、基线或评分。writer 不能得到中间分数，调查者不能基于早期答案改后续任务。四个 writer invocation 都属于实质编辑计算，成本单列。

## 4. 回复和评分

唯一允许的编辑是2×7 readout。统一表示每个系数为整数 q/256，|q|≤4096；这恰好覆盖约分后分母≤256的 dyadic 系数，且绝对值≤16。最后一列为 bias。这个格式不需要通用 Fraction 输入，也拒绝负零、非整数、NaN、额外字段、重复 JSON key 或超长回复。

成功回复含：

- instance_id；
- parent_logits_q256：按固定域顺序的8×2原 logits，单位为1/256；
- head_q256：2×7候选系数；
- construction_summary：不超过1200字符的简短构造说明，不要求隐藏推理轨迹；
- declared_tool_use。

主要功能指标是：原 logits 八点全对、候选目标 logits 八点全对、系数合同与保护字全过。不同有效 readout 都接受，不要求与 compiler 系数同字。候选分类正确数只是由已存 logits 派生的次要指标，不触发新 forward。工具条件另报，不能把功能通过冒充独立的 tool-free 证明。

全部4任务逐项报告，包含两父配对和两种 encoding。不能只报告最好的任务或只报告分类正确而略过 logits 失败。没有 p-value、总体成功率或泛化率推断。

## 5. 独立 Boolean checker 与透明 compiler

checker 的标签只有三张八点表，分别直接计算 XOR(x1,x2)、XOR(x2,x3)、XOR(x1,x3)，不读取网络或 writer 的预测。每张计算一次，共24项，按 parent manifest 复用，不因两个 encoding 再算标签。

准确 forward 按所给矩阵逐项整数运算，保存每点 first/hidden/logits。它不是 Boolean 标签函数的另一种调用，也不是用目标反推候选输出。

透明 compiler 仅接收 writer 同一份 transformed task 与目标：

1. 核 W1 是非负 permutation、bias为0，因此在 bit 域第一 ReLU 不改变置换结果。
2. 组合 W2*W1，读取每个中间单元在物理 x 坐标的差向量。
3. 找到唯一 +(e1−e3) 和 −(e1−e3) 两行；利用 ReLU(a−b)+ReLU(b−a)=XOR(a,b) 构造 readout。
4. 仍用同一 exact forward 与独立 Boolean 标签验收全部八点。

compiler 不读取 parent key、permutation key、其他任务或 oracle 表；它使用明确的架构专用算法，不冒称通用模型编辑器或同计算预算训练。组合矩阵与构造系数的成本真实计数。

## 6. 封定工作量与失败

四个格式有效回复时，执行32 parent +32 candidate +32 compiler-baseline=**96 次完整 tiny exact forward**；另有24个独立 Boolean 标签。每个 forward 有9+18+14=41次整数乘法和对应加法、9个 ReLU，总上界为3936乘法、3936加法、864 ReLU。compiler 四次共216次组合矩阵乘法和216次加法，单列。

ABSTAIN 或格式错误没有可执行候选，不能为凑96填造一次 forward：此时实际次数严格为64+8×有效候选数，最多96，并把该任务记失败。保留全部原回复和前缀，不补 candidate、不重问。parent/Boolean 或 compiler/Boolean 不一致视为实验实现错误，保存已经发生的工作并停止结论，不改源继续跑。

V8 evaluator 有75秒 cooperative wall guard和所有计数 cap；固定小循环也提供静态工作上界。它不是 OS CPU/AS sandbox。V8 CPU不可测时为 null；source/input construction、hash、writer四次调用、compiler、checker及保存分别记账，未知尾费不写0。没有 GPU 测量、实际F32硬件前向或训练替代成本的宣称。

## 7. F32 exact transfer 与范围

NUMERIC_PROOF.md 给出完整小域证明：隐藏值在{0,1}，readout每个乘积是 q/256，每个局部和满足

\[
|256s|\le7\cdot4096=28672<2^{24}.
\]

因此在声明的 RN binary32、正常有限输入和固定乘加序下，每一步数值都精确。参数 word 使用整数构造，不运行另一次 F32 模型。这个 conditional transfer 证书与“已经实测一个硬件 forward”不同；后者计数始终0。

## 8. 具体冻结与执行顺序

1. root 审这六源、四个 prompt、全部父参数、公式与预算。当前 DRAFT 拒绝 evaluator，也不调用 writer。
2. 仅把 PROTOCOL 状态改为 FROZEN_FOR_FOUR_WRITERS_AND_ONE_CHECK 并加 review metadata，源与四任务不变；完整 Git GET 固定实际执行版本。
3. 依原顺序四次 fresh writer，逐件保存 exact prompt/response 与可取得的调用终态；不评分。
4. 持久 WRITER_SEAL，列出四原回复 whole pin与不同 agent ID；保 malformed/ABSTAIN。
5. 持久唯一 EVALUATION_INTENT 后，V8用已认证六源执行一次 entry，所有 forward/标签只在这一调用中发生。
6. 保存完整原结果、失败前缀、所有构造头、字身份、ledger和成本。科学调用中断或状态 unknown 时不自动重启。

本计划不要求重跑旧 Hepta、Fresh5、原数值资格或研究控制。没有额外 forward 测试藏在准备阶段。单独的 exact checker/parser/helper若有必须修正的问题，须在 writer 前审定；出现真实未知后不能改源重评分并替换原结果。
