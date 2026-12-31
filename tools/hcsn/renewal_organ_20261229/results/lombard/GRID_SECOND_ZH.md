# 独立计分器与合成验收

grid_second.py 只定义内存中的 evaluate(a,b)，不打开文件、不解码原始媒体、不运行模型。a 为 hold0、b 为 hold1。开发仅依据 PLAN_ZH.md 和给定数组协议。未读任何真实样本、实际留出和设备收据。GRID_SECOND_ZH.md 的数字都是合成例。

## 接口和约束

~~~python
from grid_second import evaluate
result = evaluate(a, b)
main = result["primary"]
summary = result["combined"]["all"]
~~~

两个字典各含以下 NumPy 数组。若宿主从 NPZ 读取，使用 allow_pickle=False。宿主应自行核对原始清单、预测封存摘要与顺序。输入不会被就地修改。

| 字段 | 数组及检查 |
|---|---|
| meta | N×3 int32，原始说话者数字、模式 0 或 1、真值 0 至 3 或 −1。每行编号取模 5 必须分别为 0、1 |
| names | 一维 Unicode，非空且不重复。至少含 audio、vision、seed、edited、shuffled、ordinary、duration |
| pred | N×列数 int8，每项 −1 或 0 至 3。按名字定位，允许两包列序不同 |
| valid | N×2 bool，配对有效是音频有效的子集。无音频时全部拒答；无视频时 vision、seed、edited、shuffled、ordinary 必须拒答。audio、plain_audio 和 duration 允许在音频有效而视频无效时预测 |
| permutation | N 维 int64。按原顺序取有效配对绝对行号 idx，令 m 为有效数，第 j 个接收项必须引用 idx[(j−⌊m/2⌋) mod m]。无效行保持原位。m 为 0 或 1 时照算且标记无实质移动 |
| emitted | 4×6 int8，行依预测 0 至 3，列依次为文字、PNG、视频、三项 WAV 读回。允许 −1 表示读回失败。两包必须共用相同矩阵 |

每个数组先检查结构、类型、范围和有效性约束。违反契约直接抛 ValueError。列交集用于合并计分，各组保留自身额外列。结果只含聚合与检查标记，不含样本、说话者列表或逐行答案。

## 判据

- hold0、hold1、combined 分别有 all、p、l 和 valid_pair_only_diagnostic。只有 all 进入主检验。有效配对子表仅供诊断。空条件表显式标为未定义。
- 正确当且仅当真值已知并与预测相等。未标明真值、拒绝和解码失败留在分母，−1 对 −1 不算正确。每位说话者的准确率以该组实际行数为分母，再对说话者等权平均。主比较完全使用整数或有理数。
- edited_vs 以 edited 相对每一对照的改对、改坏和净增计数，另列未改善说话者和平局。合并两组时每人净正确数取正负，平局不入二项试验。令 n 为非平局人数，k 为胜负二者较小值。双侧精确概率为 min(1, 2 × Σ[j=0..k] C(n,j) / 2^n)，全平局取 1。未验证说话者独立或符号可交换的假设。
- primary.passed 要求两组中 edited 各自相对 audio 的逐条准确率、说话者等权准确率均严格提高，并且合并的说话者双侧 p 严格小于 0.05。诊断臂、输出成绩与算术结果均不改变此判据。nominal_50_and_passed 另要求每个已出现的说话者在两个条件下各 50 条。即使满足也无法仅凭数组证明没有整位说话者被遗漏。
- replay 按行比较 edited 与 ordinary、audio 与可用的 plain_audio，分别列两者同拒、仅一者拒答、均有预测但值不同。输出相同不能证明中间张量或实现逐位相同。验证 permutation 也不能证明模型实际使用了对应供体帧。两者均需另查执行记录。
- delivery 只按非拒绝的 edited 索引矩阵。主读回计数 strict_success 要求识别本身正确且六个值全部等于预测。另列文字、图、视频及每个单独 WAV 分类器的联合正确数和说话者等权准确率。unanimous_but_not_full_success 保留六项一致但任务失败的情况。恒蓝与强制下一色在该矩阵上反事实替换，只核对索引后果。无法由分类矩阵证明实际终端收到内容、视频时序、音质或独立解码来源。

## 合成测试

运行 python3 -I -B grid_second_test.py。覆盖 24 类坏包拒绝、66 种精确符号组合的穷举核对、60 次随机双组共 180 个聚合的 NumPy 独立对比，以及奇数移位方向、零配对、列序更换、未知真值、全平局、额外语音算术对照和宏观退化。6 胜零负时 p=0.03125，改成 5 胜一平后 p=0.0625。另有 600 条合成行全部识别正确，但第三个声音读回器在一个类别失败时，严格联合只保留 450 条。将六个输出固定为同一色后，450 条均一致但错误。
