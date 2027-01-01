# 单一 owner 固定 checkpoint 端口：独立源码窄审

SOURCE_ONLY；0 AST/import/Torch/模型/provider/H/测试/普通 Git ref。

固定完整包 d909d0c6a44025371eee29b280f4ce1fdf1a78d5，267876 B，SHA256 7364ed4ef4b079f29f634df0bf9895a8854a0da81df7b35a173f4171da245b44。包全文取回核同。九个新 Python 全文、原构造/_admit/_run 及修正版 admit_handoff 已阅读。未发现新的确定性阻断；不是实际执行通过。

- Vault 与 restore expected 的 image body/head、speech body/head 同序：source48→target48→closing48，身份只有四字段。
- _streams 在 admit 前登记；基类 _admit 先建立版本/config，再调用覆写guard。原状态、partial commit、STOP、no_grad路径保留。
- 固定内容仍依赖可信无写调用图、无可变模型别名外泄和无反射/外部修改。版本号/no_grad/末次扫描不能单独证明不变性。公共树仅不可变数据；活动观察仍provisional。
- closing 全词及原依赖后核、证据与费用保留后清理 streams/vault/models，再发布成功结果。内部publication部分完成保持UNKNOWN，失败不返回payload；最终费在closing，失败仅known subtotal。
- E0六次同线程调用加58次恰64；下一非closing拒绝而close可进入。foreign-thread拒绝不入私有账。E1比实际state/output/memory words，不误比不同generation hash。
- E4模型前拒绝；E5/E6/E7是固定私有故障，不是生产选项。费用与restore copy前缀接合，未知失败工作不作免费。
- 原依赖131635 B +新九源77720 B +binding12031 B =221386 B；后续wrapper/IO/合同仍须实量，不能加旧47KB后宣称满足262144 B normal source cap。
- 工具链、资源、artifact原字、实际生命周期与科学菜单仍待正常owner资格。本审不证明模型质量、速度或一般Python隔离。
