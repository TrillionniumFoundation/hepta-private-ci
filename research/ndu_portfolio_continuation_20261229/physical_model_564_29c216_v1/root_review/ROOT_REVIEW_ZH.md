# 四坐标 physical primitive：独立源码审阅

## 结论

ADMIT_PHYSICAL_PRIMITIVE_SOURCE_ONLY；must_fix=[]。独立审阅者为 root，作者为 repo_audit。此结论绑定源码清单 SHA256 3d477e16ae8261a53f49a5b3281acbce60d112ad261742ab3c7a738ce25a0fc8（Git b6551d3c91913b8da8757ea6660620548d5cdb91）。

完整读取了唯一活跃模块 source/physical_model.py 的 20,182 字节、固定输入、接口、图合同、primitive 微分与保存界证明。其余 provenance 按完整字节核回固定原文。源码 Git afc361e75537c1dd04130820ea60fde48138dc11，SHA256 2885a606e296a17a05374e79a583d623f19d99c79784abf48fa8ee5ee5dc97fb。

根的 metadata-only 检查完成全部 14 payload 的原始字节、SHA256、Git blob 身份、完整目录集合及稳定 token 核验；15 成员源码 ZIP 全成员 CRC、SHA、EOF、与原文件逐字相等。AST 解析了一个模块，唯一 imports 是 fractions、json。没有 import 或执行候选函数；actual 仍为空。

## 模型与依赖核验

两个请求、固定外部 mu、13 个 theta 点、h/rho/gamma/beta/price、初始 n/k/b 均与 c76f 原合同相同。初始工作 z=origin，而 raw=raw0；origin 含 theta1 方向，初始 raw 不含。这一差异在根节点与所有请求字段均保留。

A/B 的曝光和概率律分别使用正确坐标组。四 atom 是同一次联合条件抽取，不是四份边际独立抽样。law 只用名义 p；没有以风险 q 改写物理概率。全盒 p 下界、归一和三个切方向和零均有显式检查。

Flow 对真实物理状态实施 z'=(1-alpha)z+alpha e，并令 raw'=z'。Reset 回同一共享 theta 的请求 origin，保存 raw/draw、历史、n 和已付费用，只消耗 k 与预算。terminal Reset 继续构造；源码没有按其价值或可达 own 策略剪枝。

每个决策节点保留足够资源完成 Stop。最坏路径消耗两次 Flow 的 6 单位、Reset 的 1 单位与 Stop 的 1 单位，等于初始 8。Flow 的前置费用在动作外接口，原子后置费用保留在 atom；值层公式必须使用净 child。这里不把 primitive 的正确费用字段直接当成下游值计算已正确。

## 总切线核验

origin 的 theta1 导数、alpha 的 theta3 导数、law 的直接 theta2 项及间接状态项，与合同一致。transition 中同时保留 (1-alpha)dz 和 dalpha(e-z)。Reset 的 dz 接回 dorigin，draw 继续 carry；终端 quality 的导数为 raw 总方向平均。

这些是固定离散历史下对共享 theta 的总方向，不是局部 partial。后继 scalar NDU reverse 可以给 Stop/law 的总方向加权，但不能再沿 physical parent 重复累加物理导数。该约定已在返回字段、接口和合同中明确。

## 结构、完整性与编码

每个历史有独立 ID；碰撞拒绝，不按数值相等合并。rank=2n+k 在全部非 Stop 边严格下降；preorder 只是生成顺序，后继值计算须用依赖顺序。按纸面递推核对每请求 282 节点、407 动作；双请求为 564 节点、814 动作、146 Reset、104 Flow、416 atoms。所有未选动作仍保存。Q4 own 的 28 个可达节点另列，不替代完整图。

严格 Fraction 类型与参数盒检查排除了隐式 float、bool 和 list 输入。Fraction 使用具名 q 对象编码；计数保持严格 int。编码无 NaN，末尾一个 LF，超过完整 wire 帽拒绝；没有截断保存。graph_to_wire 是编码器，不是消费者独立 verifier。

代码的通用 64-bit 参数入口与 13 个登记输入必须区分。primitive 纸面有理字段界和 JSON 保存界没有给下游 risk/gradient 运算自动授权，也没有证明 Python 内存或 CPU 必然足够。

## 执行接点

后继 564 图验证需要新的有限资源合同。登记 13 个完整图的 raw 保存上界为 208 MiB；旧单角色 80 MiB profile 不适用。可以逐 theta 分离 producer 和 fresh saved reader，但必须完整计算累计资源和保存量，保留同一 13 点，不删除原件来凑旧上限。

本结论允许该冻结 primitive 进入后继整体源码审阅；不单独启动数学任务。q4_control、q4_directions、独立 saved reader、owner、执行原件和训练接受条件各自核实。当前不填写作者源清单中的 source_review/actual 字段；本报告单独保存本次根审阅。

