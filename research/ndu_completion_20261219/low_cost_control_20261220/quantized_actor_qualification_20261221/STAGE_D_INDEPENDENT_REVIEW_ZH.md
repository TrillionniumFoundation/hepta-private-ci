# 真实 actor 主资格 D 组：独立静态审核

本审核覆盖 `qualification_common.py`、`input_fixtures.py`、同批 `PROTOCOL.md` 共 381 行，绑定作者候选清单 `86020f8075ca32d7dc619ac439f16b1101b3ec08b8c1acbb9aabcbba89501b06`。三源 bytes／lines／SHA 与清单一致，两个 Python 文件通过 AST 解析。**在本次范围内没有发现确定错误。**作者源码未改，候选未 import、fixture 未枚举执行、没有编译／native／模型调用。

本次为静态审核，不是 1,447 项 fixture 已通过。E 组调度、逐阶段真实终态、路径 worker 和完整外层尚须各自审阅与冻结后执行；D 组协议对它们的规定不构成已经完成的实现或资格。

## 身份与读取闭包

`collect()` 明确列出本批七源、native 七源及 freeze、旧量化五源和父源闭包、全部 18 profile 和 prepared manifest、合成 ABI v2 完整清单、固定 ownership.py、唯一开发 `train_inputs.npz` 与其 manifest、三个生成器 joint.npz、固定 compiler 八源和 linker。函数逐个读取列出的字节作 identity，不加载 NPZ 数组。

prepared、量化／active freeze、合成 v2 RESULT／MANIFEST、ownership、开发输入及 linker 均有固定摘要；三个 generator 摘要来自固定 active freeze。profile 集合须精确等于 raw/pre × 三 seed × 三 arm 全 18 项，不能选通过子集。ABI 门复用已审 A 组并要求真实 v2 outer／driver／ECHILD；ownership 源同时绑定 v2 before/after。

读取开发 manifest 只用于身份与 provenance，不追随其中 targets、validation、test 或 external 的路径。源码没有打开这些数据文件，亦未解码原 train.npz。后续 `verify()` 将完整实际集合及固定 PLAN 与预先给定 SHA 的 qualification freeze 作严格相等比较；native freeze 虽在初次 collect 时取当前摘要，随后被这个整体 freeze 绑定，不能只靠自报 SHA 宣称已经固定。

正式路径中读取头两行 x/id 的实现仍属 E 组以后范围。本审核没有读取开发输入字节或 checkpoint，也未解码原 NPZ。为核对动作 fixture 的范围，仅解析已冻结 profile JSON 中的累加界／阈值元数据并核对文件摘要；没有把 raw weight hex 解码为 F64，没有调用 profile 重算或点积。

## 固定计划及 fixture 计数

15 个预算有四个低于 5792+576=6368；18 actor × 两输入 × 两坐标 ×15预算为 1080 请求，预期288次 draft 前拒绝、792条实际路径。18个整数 worker 各228调用为4104；这是预先计划，不是当前运行结果。

每个输入 fixture 有26个舍入案例（8个零／次正规／最小正规和6组中点三邻位）、7个域内预算值、4个有限域外预算值。基础语义拒绝15个，confidence 增加2个 one-hot 错误，state 再增加末三列零约束错误，blind 使用1个 token 零约束错误及1个末三列错误。因此 confidence/state/blind 分别54/55/54，六组共978。

valid 舍入案例的参照是精确 Fraction 最近偶数规则，对照原 `round(math.ldexp(...))`。nonfinite 和语义错误须抛 ValueError；有限 r 域外须返回 None。日志把输入写成 hex 字符串，NaN 不作为 JSON 数值输出，符合 `allow_nan=False`。blind 的舍入变量使用预算坐标，避免把已经屏蔽的内容坐标误当可变输入。

每个动作 profile 有6个有序动作对×2个 gap、2个 tie/singleton、6个 score越界、3个非法菜单，共23；18份共414。五个责任状态各检查三个不同预算边界的−1/0/+1，加0与36000，共11个，合计55。三部分总计1447，和末尾要求一致。

## 严格阈值与菜单

`certify_integer_action` 的真实规则是 gap≥T，其中 `T=floor(D(E_a+E_k))+1`。因此 T−1 拒绝、T 接受的断言正确，不能把 T 本身误写成应拒绝的等号案例。两种 gap 均远小于固定 profile 的累加绝对界，避免 fixture 自身越界。

当被检有序动作对是 T/I 时，STOP 仍合法，源码令 STOP 分数为其负绝对界。这一第三选项必须也满足接受条件。本次读取全部18份固定元数据，所有累加界都大于7.68×10^17、所有阈值都小于3.07×10^10，故第三选项不会妨碍 T 边界通过；不是把该性质无条件推广到任意未来 profile。

tie 保留第一索引，STOP singleton 因没有竞争者而通过；score越界检查先于动作选择；非法 mask 包含非 bool 的1与长度错误。五个菜单状态分别是初始及一次 T/I 后已付288或576的状态，预期公式保留当前576和未使用另一 refiner 后的576责任，与固定 `liability_menu()` 一致。

## 失败与范围

fixture 内每次写记录都 flush/fsync，首次异常停止并保留；原件含错误与末尾身份检查，身份变化也转失败。输入、动作和菜单组件的静态覆盖不证明生成器可达状态或实际路径访问率。这个 worker 不调用 native，不能代替真实核；它也未验证整体外层生命周期。

正式执行仍须先发布并冻结全部七源，固定实际启动文件与 expected SHA，等待 E 组逐阶段真实 exit／deadline／ECHILD 门及最终 manifest 完成。outer失败、未知收尾或未访问分支都不能借 D 组 inner 结果改写为整体通过。此审阅目录封存后停止写入，后续源变化需要新版本审核。
