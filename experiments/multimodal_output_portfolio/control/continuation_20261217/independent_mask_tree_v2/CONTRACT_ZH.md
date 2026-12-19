# 输入可用性与输出请求分离：独立有限树接口 V2
1. 本候选从 a7a224d1490d709f61f760cd1213bbcb05403793 精确五处替换派生，作为新的独立源码交付；不覆盖已执行的旧九源，不修改旧四臂、B 门、CE、mask 或保存结果。
2. 新入口 build_tree_with_masks(model, embedding, input_available, requested_output, shared_public) 有两个明确的四模态 F32 CPU 二值、非空掩码。缺失、空、尺寸错误、非二值或非有限值在任何 model.initial 调用前拒绝。
3. initial 仅消费 input_available；legal_actions、completion、policy 和 advance 仅消费 requested_output。head 仍从真实 h/创新产生完整 bytes，不读 target 或 floor。
4. 调用者提供 embedding 与 availability 的真实来源；此接口不制造 encoder receipt、input provenance 或部署权限。available 与 requested 可以不同，不要求输出只能来自同模态输入。
5. 原 build_tree 四个位置参数保留；input_available 省略时走相同 mask，两次初始 key 分量与原数值调用原样。显式新入口的全四输入全四输出与旧路径数值、payload、计数相同，但新 key 故意增加独立 availability 字段。
6. 新公共根精确为 (h0 全64B, available 全16B, requested 全16B)，每段长度定界；两组原始词均保留，不能只用 SHA 或 bool 摘要替代。后续 key 仍追加已选 action 与实际输出原字，不公开 innovation 或隐私 context ID。
7. 新 tree_record schema 为 neural-media-actual-tree-independent-masks-v2，存 input_available_modalities、public_root_layout 与三个完整分量 hex。所有 payload 原字仍只在 live tree 中，因此完整 lossless exporter 需明确接新布局。
8. 76 实际 payload、9 actor 节点、73 canonical leaves 的构造不变，所有合法动作与失败/STOP 概率保留，整数总量1024。目标仍只在 evaluate_tree 进入；评分和所有四模态质量/原费用公式不在本补丁改变。
9. 新双掩码改变部分请求下的初始 h 与策略信息。因此旧 text μ=0 的有限支持推论不能搬到新树；必须针对新 generator、query、input mask、request mask、目标与 law 重新给实际结果。
10. 输入全可用、输出仅 text 与输入仅 video、输出 text 是不同 query；当前真实 bank 有四个输入，后续小域计划将明确采用其实际 available 全1。测试的 video-only 是显式固定参数反例，不冒充已完成自然视频转文本。
11. 现有 soft proposal/训练 worker 仍使用历史单 mask；本包没有静默训练迁移，不声称新双掩码训练/部署同分布、全局最优或质量提升。
12. 回归使用真实 NeuralMedia、原 codec 和完整 canonical builder；参数均为显式固定词，无 initializer RNG。原 a7a 与新 legacy 的全 tree、shared_public、raw/head/count 及完整 tree_record 原字等价须实际检查。
13. 显式 all-one 双 mask 须与原 all-one 数值输出相同而公开根布局不同；video-only 可用/input 与 text-only 输出使实际初始 text bytes 从 y 变 x。策略/flow 的真实调用掩码必须仍为 requested。
14. 另核相同 h0 而不同 availability 的公共根不可混同；八种无效双 mask 在模型调用前拒绝。7 个真实固定参数树、532 head/decodes、63 policy、56 advance 上界仅为测试候选，尚未执行。
15. 初稿测试一度误以为原 UTF-8 codec 允许首位 EOS；全文核旧 grammar 后仅在测试固定字中加 y 的较大基线 bias，负对照改成 y。旧草稿 1ca503209bfabd0db9520639a474a654cf482815 保留，不使用它作最终测试。
16. 本包无正常 PROCESS/CREATE，无新执行授权或预算承诺；7 树回归没有并入后续单树小域实验的计数。ROOT 可先静审此接口，实验另给完整 source 闭包和不变4MiB/4096门。
17. 静态全文与纯字符串正反重放不能代替 compiler/test/实际 Torch。实际执行、RSS、时限、跨模态能力、mask producer 接线都未填成功。
