# 原 joint 候选严格实数审计

本次是已冻结单候选的只读区间审计，未重新求解或选择候选。6/6 组严格证明目标概率至少 0.9，且目标为唯一 argmax；最小概率下界为 0.900978944919923939。

stored-real 选中行 preactivation 最小值位于 [5.999999809027876056,5.999999809313525885]，通过预定 admission 5.5。原 analytic Y 的 design floor 6 仍为 false，保留失败。

联合物理更新范数位于 [49.273072218161533135,49.273072218161533136]；body 为 [41.204039722425313872,41.204039722425313873]，head 为 [27.019673505965218650,27.019673505965218651]。head 相对原物理 head 约 64.8741 倍，尚未验证小半径能力保持。

## 身份和计数说明

53 个身份绑定键对应 51 个不同文件路径；protocol 和 input manifest 各有一个源清单别名。全部执行前后相同。原报告的“53 文件”按此精确计数理解。

十字段构造快照仅改变 base_w1 的 586,752 个 F32 words 与 base_w3 的 764 个 F32 words。前四行/系数及另外八个字段不变。此处未声称已将字段应用到原生模型。

- 新 Python core controls 11/11，binding controls 9/9，通过。
- 实际 interval graph groups 6；selected F64 products 和独立 additions 各 24,643,584；GELU 区间调用 168；指数端点调用 84。
- Native Torch forwards 0；新 candidate 0；optimizations 0。
- 完整 child wall 10.500587583 秒，CPU 9.916679 秒，peak RSS 95,456 KiB。内部计时嵌套，不能重复相加。

## 源码和边界

公开 ZIP SHA256：116a177c09b375e52ea16ef3d02fd64a8f879c9995ecbcea6a75d7297b10ef33；49,336 bytes；23 个清单条目加清单自身，共 24 文件。包含源码、协议、合成资格、实际公开结果与资源回执，不含私有 NPZ 或 exact witness。旧 numerical core 的历史注释保持原字节；当前状态以实际冻结清单和结果为准。

原 candidate SHA256：45c1ea6c5aaa838b2c709e85dbbaab25ccd04129b92a3d514248bf82ea48e80c。原 input：e50855d23abb9c3e69af82bada9d10b4a902abe808794efdd8e2ad1f82a73592。复现还需原公开 source archive f3266ecaccf4f56face7096f8062e952a541db58b86aa8b76d09b5db7418526e 及获授权的私有输入。精确 witness 和运行恢复资料已私有持久保存。

已解决固定 captured H1 下的存储实数概率、物理范数与字段绑定。encoder/LayerNorm 重算、原生 F32 图、自然任务泛化、净 NDU、跨运营商成本及 HIA 正式应用仍需独立实证。
