# 主执行路径的 PRICE 保护门

本次把 `partitions.protection.scorer_change_max_abs <= 1e-5` 明确加入最终接受条件。原来最终 AND 检查独立二维 row 路径、原物理范数、训练 margin、主路径 action 变化与 argmax；主路径三维选择张量的 PRICE 最大变化虽已测量，却未被该 AND 直接使用。

新 `port_acceptance` 同时保留上述检查，逐项输出九个布尔门。阈值、原始 target、父权重、生产接受权限及独立检查均保持原义。没有以独立检查的通过代替主路径的测量，也未增加模型前向。

`MAIN_PATH_PROTECTION_GATE_CHECK_R4.json` 的 14 项回归直接 AST 提取已写入 runner 的函数，无 NumPy/Torch 导入。零变化、恰好边界、超界、NaN、无穷、缺失测量与其余门的拒绝均被覆盖。它验证最终判断，不声称已找到实际 FP32 二维/三维数值差异。

本工作区在写入较早的未发布草稿后重建。本次记录是恢复后重新执行的回归，使用新源码摘要；没有冒充丢失的较早回执。两份原已提交云科学源码仍逐字节保持 64059 字节、SHA256 `d165f1a5a7cfe1ec21893f5f5a7dfcc19732f2b71436ef5c3e74bf579d8289f7`。原 UNKNOWN 请求继续绑定原版本，新门只属于后续新版本。
