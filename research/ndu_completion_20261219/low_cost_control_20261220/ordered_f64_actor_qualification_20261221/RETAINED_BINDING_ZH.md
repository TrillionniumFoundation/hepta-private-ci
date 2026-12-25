# 已保存参数与输入的绑定（仅源码候选）

本组不生成输入、不导入生成器、不读取 NPZ、不访问标签，也不重新执行旧 wholepath。实际资格尚未授权。retained_gate.py 在未来获准运行时先完成清单与原退出链检查；retained_cases.py 只在此门通过后解码已保存的三份 raw F64 参数及旧 JSONL。

## 固定身份与真实旧执行

旧来源发布为 7034e6aed60215b5518f4124dc3a64d41805dce5；SOURCE_FREEZE SHA256 为 239a7e65e4eedc3b510ade7977278b1cdfbfc0bde02ab4e722528b29bc4794c5。原 H job 1a29981fd89-d253-48ac 有实际 succeeded/exit 0、非超时、非取消、完整持久输出及确认终态；旧 outer 的实际 Popen.wait=0、inner=0、ECHILD/observed=[] 另行核对，不能只用内部 passed 替代这些条件。

顶层、outer、inner 的清单分别严格覆盖 21、9、3 个成员并拒绝额外文件、链接及越界路径。原工具回包含私有 nonce，继续保留在旧私有原件；新门只返回不含 nonce/绝对路径的派生身份。此门不将旧资格结论外推给新 kernel。

三份 profile 是 pre_1103_confidence、pre_2207_confidence、pre_3301_confidence，分别固定为：

- 18,758 B / e1818f94ffee3d10179f99b29b5196d91786de89339181f0db5b9a0b1993666e。
- 18,737 B / 3c01acbdecd77605c398de4aa6d2640c53f267b25d7bd312af1441db4488d05f。
- 18,761 B / 61cd7683728599657aac47a81b0edd4fbd30d570026a5c184e1ce9ab0f2a56d7。

只将 raw_weight_hex 的 96×3 和 raw_bias_hex 的 3 个数按精确十六进制有理数解析，再证明其恰能以 binary64 表示并按 little endian 打包。负零显式保留。不读取 integer_weight 代替原权重，不调用 float.fromhex、NumPy、BLAS 或原 HIA oracle。新 2,328 B 参数 wire 的摘要在获准实际解码时另存。

## 300 条输入的完整取用范围

固定 records.jsonl.gz 为 98,918 B / aaf18cc7f71c52a9952d8117ebcce17439b1c02708bfc4984df575771e771dee。完整 820 行均读取并校验词汇与行边界，最多 1 MiB/行、64 MiB 解压字节。实际读取尚未发生；超过预声明上界视为明确失败，不能临时放宽。

1. 全部 240 个 vector_attempt 及紧随的 vector_return。每 seed 原分组 4 anchors、10 onehot、24 midpoints、20 magnitudes、8 remaining、14 invalid 保留。新 actor 组件一律使用 mask=7，这是显式新组件菜单，并非该输入对应的旧部署菜单。旧整数快域拒绝状态保留；新 F64 只检查有限性，不能要求两种域状态相同。
2. 全部 30 个 route_fixture_return 的 54 次决策：三 seed、旧训练输入 ID 1059/205、STOP/T/TI/I/IT。STOP 每条一次，其余每条两次，TI/IT 最后为强制结束而无第三次 actor。使用原 legal 菜单、原 18,000 MAC 元数据与原特征字节。记录 qualification_route_override.original_action 为旧实际 softmax 参照；被测试覆盖后的 action 是 prescribed_action，不能冒称其为旧模型选择。
3. 全部 6 个 remaining_attempt/return（每 seed 两配置）。保留原 finite-r fallback 的 source_status=16、576 预留、实际 288 MAC、旧 logits/概率/动作。这次只调用新组件，不重新执行 fallback，也不把新的组件费用直接当作旧整请求费用。

每条保存原行号、旧状态和已有决策元数据。真实执行时将保留全部新旧差异：新 native 对独立顺序 RNE 参照必须逐字相同；新顺序 logits 相对已保存 BLAS logits、已有 logits 的首 argmax、已有 softmax 的首 argmax 都单独报告，不能用差异选择或删去案例。240 个向量没有旧 F64 logits 时，明确缺此参照，不补跑旧 NumPy。

本组 300 加 A 组 232，合计固定 532 次新 actor native 调用。这里只评组件，不运行新生成路径，不测新整体 NDU/延迟，不修改 576/288 原资源合同。全部旧输入/参数/退出原件在解码前后完整字节核验；绑定失败先保留并停，不改源重试。

