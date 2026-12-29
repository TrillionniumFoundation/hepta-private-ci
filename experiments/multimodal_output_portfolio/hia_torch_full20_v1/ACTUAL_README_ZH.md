# Torch / HIA：完整两日期控制图实际结果

四个固定 case 完成 4 张 Torch 图、4 次 autograd 请求，返回 112 个 q/z/α 梯度坐标。20 个 NDU forward 与 20 个同次 forward 的 backward 实际完成；alpha 同时进入终端曲线分子与归一化分母，early/late 费用各在对应 driver 中扣一次。

独立保存数据审计先冻结源码后唯一运行，1181/1181 检查通过，新增模型、求根、FD、native、Torch 与 H 执行为 0。Root 已全文复核其 38,988 字节审计源码和完整报告，并校验全部 22 个成员。

| case | 旧 F64 容差通过 | P160 距离容差通过 | 严格区间包含 | 不严格包含 |
|---|---:|---:|---:|---:|
| M0 | 33 | 33 | 19 | 14 |
| M1 | 33 | 33 | 0 | 33 |
| M2 | 33 | 33 | 5 | 28 |
| M3 | 33 | 33 | 24 | 9 |
| 合计 | 132 | 132 | 48 | 84 |

84 项不严格包含保留原值。既定有限容差通过不建立严格区间保证。390 份 native receipts、50 次 Newton 更新、完整调用先后与 source/input before/after 都在完整原件中；混合运行仍含 Torch/Python 超越函数，full_native_ndu=false。

[PEER_ZH.md](PEER_ZH.md)为完整独立审阅，[ROOT_ACTUAL_REVIEW.json](ROOT_ACTUAL_REVIEW.json)为 Root 接受范围。ORIGINAL_ACTUAL_AUDIT_PACKAGE.json 的 text 字段保存完整原 actual 审计包；其 members 中 originals/FULL20_COMPLETE_ORIGINALS.tar.xz 的 content_base64 保存原完整 XZ。XZ 内含全部 51 份原件、collection index 和 plan，包含完整 1,401,529 字节科学 RESULT、4 个 CASE、TORCH_INTEGRATION、全部 native rows 与 36 件部署源码/输入。配套 Library 包另提供原 XZ 及可直接阅读的原 RESULT。

本包另带四份完整父 candidate，明确来自另一个已回收 archive。外部 ELF/Torch 运行库正文未纳入，身份回执的核对不扩大为完整运行库审计。此 full20 的固定 law 分母为 16，不能套用 law 分母为 20 的共享 encoder 统一曲率定理。
