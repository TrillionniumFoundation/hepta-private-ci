# 三Gram R2独立算术补充与原件核对

实际读过helper 7378B / SHA256 662358537b995adbb0ccb96984d29765c39be632e09ad859bae2614ef91ca063，以及driver 33554B / SHA256 d3befea26b0d9b6268083589060ab34709d99b1f89ba3dc1cb9e9c8cead3e7a8。原component负对角缺口已在decode_unit62及compose_unit_grams两个入口显式拒绝。此补充是源码静态审查；未重放18拒绝或任何native资格。

## 数学范围

R=2^62，Z=L+RH，L/H同号，D=L−H；|Z|<R²保证三组件严格落入|·|<R。单位权重时G(Z)=(1+R)G(L)+(R+R²)G(H)−R G(D)，交叉项完整保留。m≤32时组件≤m(R−1)²<2^129，中间项按<2^254检查，最终≤m(R²−1)²<2^253，统一分母指数248。

显式整数入口拒绝bool；N固定1。decoder核561个sign和3366个radix2^31 digit、规范零、unused零、单位域界及非负对角。host wide是独立decimal JSON；9-limb capacity是表示容量，不等于已有九limb HIA内核。该有限资格不自动覆盖非单位权重或完整M。

## 已完成的独立原件检查

archive 640967B / SHA256 c377ef0c96f14e8bbf5d7af373b5bd140360d5c62c54db0602490c601dff5d8c。先核原字节SHA，再用同一BytesIO解析，不二读路径。

| 检查 | 结果 |
|---|---:|
| manifest成员完整名单、bytes/SHA | 115/115 |
| 内层protocol源码/输入pin | 9/9 |
| packed ABI/Core零状态、规范前缀 | 48/48 |
| 原两父B的L/H/D输入绑定 | 30/30 |
| 同父同组件重复规范前缀 | 24/24 |
| 三个已存输出组合对已存wide | 16/16精确相等 |

两个真实输入匹配本审阅此前生成并封存的6b97fda5…与acd84f6a…；保留原NPZ/array identity/域扫描身份、行列0..31、E124、N1、不量化、无residual列。16组只组合已保存的三个整数Gram，没有从行向量重算来源Gram。六个合成组的内部组件关系、表示及wide组合已核，原oracle未重算。

每workspace只把前31416B作为规范输出，尾部2264B scratch不纳入数学比较。原live allocation不变/canary由原driver当场记录；完整allocation未归档，本peer不声称第二次独立内存边界观测。

RESULT33146B / SHA256 a7a75e4d77d0bdf91969c04d30958b789ebe765b52178ff9f643c7ed9e521fcd匹配terminal。原件终态确认exit0、唯一reap、无剩余live owned成员；未重新查询H请求。

## 保存的成本与边界

从保存样本核四次/算法的中位数，含共同序列化的native桥wall比最佳预声明Python bigint基线慢12.226102752179749倍及11.463154872753787倍。结果相等检查都在计时后；源I/O、ELF、journal和最终写入另计。预声明交错顺序平均位置一致，但四轮不是六种排列完整counterbalance，无显著性或通用速度主张。CPU计时有分辨/量化现象，比值明确用wall。

本peer新增native、Gram、模型调用全部0。它支持这次有限域桥的连接正确性与已观测的负性能结果，不替代Typed来源准入、完整四批物理先验或多运营商执行。
