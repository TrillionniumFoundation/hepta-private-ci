# 真实 v3 特征产物：独立内容核验

## 已完成的检查

三份真实 NPZ 已按完成 terminal 的字节数和 SHA256 独立重读，并从同一份内存 bytes 解析。491 个身份、数组结构和原件一致性检查全部通过。此次工作只使用标准库与 NumPy；没有重新加载母模型、没有 encoder 前向，也没有运行候选求解器。

| 真实产物 | 字节 | 数组数 | SHA256 |
| --- | ---: | ---: | --- |
| configured_parent.features.private.npz | 2,209,173 | 53 | 71a79fd8f8c56c5127c59f29964d8c4275e49453319a107669e860e32fc859a2 |
| latest_retained.features.private.npz | 2,209,187 | 53 | a0a8155f6782415d4b25e9e5ebb84b360d63600be843330af080897a46c17080 |
| head_weights.private.npz | 506,815 | 30 | b953dcddc847f4d3e8ac6f8e78e02ce6b9cd91c46a3b7498324a83369c808a73 |

NPZ 合计 4,925,175 字节。全部数组与 terminal 清单逐项一致，没有 object、complex 或非有限浮点数组；ZIP 无重复条目且在解压预算内。

## 两父身份和原参数

configured_parent 保留原 4 张量 mask，latest_retained 保留原 6 张量 mask；每个已存在 adapter 因子与独立保存的原 safetensors 逐元素精确相同。scorer.1 的前四行基础权重与 bias、scorer.3 的完整输出行与 bias，均与此前从完整母模型 SHA 校验提取的原 F16 小切片转 F32 后精确一致。

两份特征 binding 与 terminal 逐值相同，共享 head binding 也逐值相同。canonical binding SHA 分别为：

- configured_parent：e45a2078614d35bcfe391762b88d1746e2556a3cbf4571e6fa9bf739a952ef3f。
- latest_retained：0107e8ad8930c167649679eabb590a9c682a93355a5d3554341c5d672ceccb0b。

base、候选、adapter、source、输入、extractor 和 admission 身份均在绑定中一致；三个 norm 分母与父 norm_reference 的值、层顺序和原预算一致。

## v3 真实 hook 与数据隔离

两父的原始输入字节、row ID、token/offset/marker/qtype、完整 scorer1_input、真实 scorer1_base_preactivation 和 pooled 均逐元素完全相同。这验证了两份父实验共用相同冻结输入与未编辑前缀。

scorer1_base_preactivation 与完整父 scorer1_preactivation 分开保存，形状为每样本 7 个 option、4 个可编辑行。以实际捕获的 base 输出加原 adapter 复算，跨全部样本的最大绝对误差为 2.38096068195e-07；对实际捕获的父 preactivation 用标准库 erf 求 F64 GELU，与实际 scorer.3 输入对应四行的最大绝对误差为 8.89811056088e-07。两项都是小 head 的存量张量一致性诊断，不是新的 encoder 实验，也不能替代云端 Torch F32 接受门。

configured_parent 没有原 action adapter 张量。提取器保留的初始化 action B 精确全零，A 有限，所有实际 action hidden 输入下 NumPy F32 adapter 增量精确为零，符合原 4 张量父版本的动作头零增量路径。

三个分区严格为 32 训练、16 保护、1 开发，合计 49 个唯一 row ID。保护和开发只有输入字段，没有标签或 target 数组；训练标签与冻结原 JSON 完全相同。开发样本仍是已暴露历史输入，独立 heldout 数量为 0。

## 可继续推进的范围

实际产物身份、v3 字段和原件一致性已闭合，可以继续既定冻结与云端 scorer/action 复算。当前没有声称候选被接受、第一层非线性编辑已验证、独立泛化成立或生产模型已更新。无需再次运行 encoder。

审计器第一版误漏了训练分区原本允许的 outcome_receipt_digest 与 teacher_probs 两个字段，因此曾在 schema 检查停止；已对照冻结 extractor 源码纠正。该次失败回执与源文件保留，三份提取产物完全未修改。

完整私有回执 SHA256 为 01ca7807a31a58cdca61497dd7ad55b9549e0d263e5c36b5a35bcaa4e2bbf3dc；公开摘要只含身份、计数和误差，没有输入内容、标签或参数值。
