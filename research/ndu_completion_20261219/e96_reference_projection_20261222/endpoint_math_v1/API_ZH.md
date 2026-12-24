# Mixed96 最小数学接口（SOURCE ONLY）

## 当前完成与范围

本包仅形成/独立回检候选字值，不读取数据、不调模型、不运行 rank/LP、不给参数赋值。原 64 槽和实际 E96/sparse 原件保持不变。两角色端点执行器及保存检查另行接线，不阻塞本核审阅。所有表中的实际结果仅绑定 Root 已完成的原件；本包尚未调用 form/verify 或提取原字。

## 输入的准确来源

INPUT_PLAN.json 固定三个 seed 的原 STEP600、对应 E96_RESERVATION、原 strict proof/八槽以及实际 sparse 四原件。32 原字不是缺失数据：取原 NPZ 成员 `parameter::model.theta.image_refiner__0__bias`，不是 hidden 激活，也不是 generator 初值或旧接受候选。其 shape=(32,), dtype=<f8；逐字 SHA 必须等于各 seed 的 reservation.fixed_weight_binding.full_model_identity 对应角色。64 原字同样从 checkpoint 取并与旧槽原字相等。

沿已审 `e96_arrays.npz` 完整 ZIP/NPY bounds 解出数组后，`e96_original_words.extract(checkpoint,reservation,actual_checkpoint_pin)` 只读取两个数组和 metadata。外层仍须实际核完整文件 pin、来源前后不变、原 H0；传入一个字典本身不是文件来源证明。该 helper 不构建 JointLowCost 或导入 Torch。

实际 sparse 的 CONSTRUCTOR/CHECK 大整数必须 Python lossless JSON 解析，禁止 JavaScript Number 重序列化。先核整个完成结果和各原件 SHA，再使用其保存 INPUT、CONSTRUCTOR、CHECK、MAPPING；不重跑构造器/消元。MAPPING 依原 e96_sparse_fields.extract 已核旧 64 与负 MAC 符号。原 strict proof 和每个 stored slot 仍调用原 backtrack_inputs 的完整 admit/candidate 验证；新核中的原 slot getter 不替代该证明。

## 两个入口

```python
formed = form(document, constructor, checked, mapping,
              old_wrapper, new_bias_hex, new_role, form_observation)
qualified = verify(document, constructor, checked, mapping,
                   old_wrapper, new_bias_hex, new_role, formed, verify_observation)
```

两个 observation 必须分别是空 dict。form 返回完整 `hepta.e96.strict-plus-sparse.slot.v1`；verify 用相邻 binary64 与偶尾位回检原 RN-even，重新形成所有精确字段并做递归类型相等。只有两次完整且相同，且 `qualified is True`，才能交未来物理端点。

四行顺序严格为 root、quality、负 pixel、负 MAC，均保持旧原单位。完整 96 维顺序是旧 image_refiner.2.bias 的 64 字，再新 image_refiner.0.bias 的 32 字。新根内积写入 `actual_signed_products[0]`；原 Armijo 必须使用完整值的 1/4，而非旧 64 槽的值。

## 固定形成与拒绝

rho=r=1/16，t=2^-k、k=0..7、三 seed 共用。每槽从同原模型形成；旧 64 proposed 字直接复用。新零 z 坐标逐字复制（含 -0）；其余坐标一次 RN-even，越半径才至多一次向原值 nextafter。实际半径/四项旧半裕量/新块至少保留一半理想正根预测均精确回检。附加新块资格属于未来候选形成协议，不回改原五个真实门。

结果区分：formed+qualified、formed+unqualified、unresolved_incomplete、not_run。全部新槽不合格允许零端点试验，不能为了补满 origin 缓存而额外跑模型。原五门仍需完整真实 root/quality/pixel/MAC/Armijo；cheap false 时 CE/Armijo 仍 not_evaluated。

## 预算与失败记录

每次 form/verify 分别用已发表 Book：10s cooperative deadline、50000 Fraction、200000 登记 operations、原行输入4096位、返回32768位；旧 record另限16384位。它不是整个未来程序的 wall/IO 限额。24槽全 form+verify 上界48个 API，最多2400000 Fraction/9600000登记 operations；外层需要独立总 wall/输出限制，尚未冻结，不可自动调度。

每次保留 attempted/returned round、nearest、inward，失败 partial words、Book/时间费用。不把所有 Python/GCD/序列化操作都算作已逐个登记。位长依据见 THEORY_ZH.md §10；超限是未完，不能称约束几何不可行。

## 下一小步接线

Root 可先审源并单独授权有界原字提取和24槽数学形成/回检；此处没有自动执行请求。需要准备的最小外层只复用现有 pin/NPZ/旧proof解析，不新建科学 owner。随后两 bias 写入/恢复、19角色不变、候选两成员 NPZ、full96 Armijo 和 baseline reuse saved 检查接原执行器。该后继必须重新冻结；本包不冒称完整端点已可执行。
