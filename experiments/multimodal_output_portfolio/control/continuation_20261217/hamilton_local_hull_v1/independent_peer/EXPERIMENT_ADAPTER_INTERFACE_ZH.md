# 五正词 ratio<21：未来实验的最小 adapter 接口建议

## 状态与适用域

这是接口建议，不是已部署补丁、旧运行证明或新的 owner 授权。固定数学依据为 36fa2be2b71dcc5d85cbaa61dbf46ff6872917d5 及本次独立 peer。若 ROOT 选择实作，应另固定源码/输入/profile 与正常工程验收；本次没有启动实验。

仅适用：同一实际节点的五个动作全部合法，五个实际 F32 返回词均正有限，D=16、各保留1、剩余11按精确最大余数和固定 tie 规则分配。少于五个合法动作、补零 padding 或另一个量化法不能套用此凸包。

## 最窄接口

建议把纯整数 guard 独立为无模型调用、无授权副作用的函数：

    guard_five_positive_f32_ratio_lt21_v1(
        action_order: [ActionId; 5],
        actual_words: [u32; 5],
    ) -> Result<GuardedFiveWordsV1, GuardRejectionV1>

ActionId 必须来自现有调用者已冻结的真实合法菜单，互异且顺序不变。返回类型私有构造，保留全部5个原词、version、原动作顺序、min/max原词、有效指数差d，以及 d≤5 时的左右精确整数。拒绝类型区分非法词/非五合法动作/ratio不满足，不能伪造为正常计数结果。

GuardedFiveWordsV1 不携带或提升模型、owner、成本、quality、law、critic、clock 等权限；这些字段不可从 hash 或 guard PASS 推出。

## 精确整数算法

1. 对全部5词检查 0<w<0x7f800000。正零、负零、负数、NaN、Inf 都拒绝。
2. 正有限词按 u32 比较取 min/max，动作数组本身不重排。
3. 分别求 M=(w&0x007fffff) | (E==0 ? 0 : 0x00800000)，有效指数=max(E,1)。
4. d=有效指数max−有效指数min。d≥6 立即拒绝。
5. d≤5 时严格比较 (Mmax<<d)<21·Mmin。两侧<2^29；只需 u32。
6. 保存原词与 comparison witness，不做浮点乘法，不重新调用 softmax，不将余量 epsilon 加到严格边界。

Python reader 中 guard_words 是该算术的独立参考实现；oracle 另用 Fraction 解码。它们均不等于已编译 Rust/HIA 实现，未来实现仍需正常工程门。

## 实际接线位置与不可省略的约束

接在真实 actor 返回五个 policy 词之后、现有 count 生产入口之前。baseline 与 candidate 都应按同一新版本记录每个适用节点的原词、真实 feature/input 身份、动作顺序与 guard 结果；共享参数仍跨节点共享，不能把局部P中的策略独立拼接成一个实际NN。

如果现有 count kernel不是数学上的精确配额语义，必须另核它与该语义是否一致。guard本身不证明某个 F32 归一化/求和/FTZ 后端的分配结果属于本稿支持。一个可审实现可把5词按共同二进制尺度作为整数权重，使用检查过的整数宽度计算 floor/余数，并固定 tie 的动作编号；本次不改动或执行旧 Hamilton 源。

拒绝时由新实验的既有失败协议记录 Rejected/Unknown，保留已经产生的原件；不能把词改成0、强制 clamp 计数、静默回退旧profile或继续标作新profile成功。若实验有 accepted checkpoint，是否 HOLD/rollback 必须沿该次事先冻结协议；guard不能自行写回 owner。

## 本地凸包成本/dual 的消费

纯局部计算接口可接收原成本向量，按稳定动作顺序选择 A 或 B，返回精确有理目标与五列dual证书。它不能把新τ行隐去后塞进旧DP矩阵，也不能代替原 CE、32 个质量底线或真实树 law 验证。

如果未来只先安装 guard、不安装新优化约束，则报告“当前词满足 ratio<21”，不声称已获得新的全局控制收益；如果安装完整新控制松弛，需另固定 flow/alias 矩阵身份并逐列核相应到达量 r 的系数。任何质量或费用 unknown 都不能补0。

## 最小正常验收边界

- 五位置分别覆盖 ±0、NaN、Inf、负数拒绝，normal/subnormal 交界与 ratio=21 的前驱/等值/后继。
- 覆盖 d=5 仍可能通过、d≥6 必拒，以及中间数 u32 无溢出。
- 保存 A 的30、B的20个可达见证；(42,7,2,2,2) 必被 guard 拒绝。
- 全部旧必要叶保留；新接口验证不作为旧F32类的追溯证明。
- 一旦接真实实验，验证它确实消费原 actor 词、保留动作/节点身份，并仍经过完整原 CE/floor/成本/owner 门；当前本文尚无该执行结果。
