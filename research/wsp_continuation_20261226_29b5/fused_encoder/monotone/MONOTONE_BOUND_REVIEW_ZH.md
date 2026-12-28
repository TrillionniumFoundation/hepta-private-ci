# 单向锥候选：独立存储参数及浮点边界审查

这是TRAIN-only消融的独立复核，没有新模型调用、PMF调用、新世界或新留出。真实父/子gzip checkpoint在ROG读取；子SHA bd4cd6cd73221444713459cd61950cb930b878ec69536d47769f7a12a1ba8189。审查输出SHA 748427f03ccc9a83b492ee15db0a57daa84662ac97e368dd3d0e644feea39339，CPU .010761912秒。

## 精确存储参数

逐字比较得到147可编辑坐标中仅9个F64字变化，每条continuation行3个。整个非network工件、encoder w1/b1、第四条belief head行与bias不变。选择tick5来自正reserve的唯一可接受TRAIN case，不是新留出选模。

对任意共同hidden h∈[-1,1]^48，实际存储delta的精确最大分差是delta_bias+sum|delta_weight|。三行分别为：

|行|精确cube上界|两次前向绝对误差合计上界|含误差后的分差上界|
|---|---|---:|---:|
|0|−1/16777216|9.321218210732133e−14|−5.9604551563208515e−8|
|1|−8589934593/144115188075855872|9.055684991764791e−14|−5.9604554225479600e−8|
|2|−8589934593/144115188075855872|8.219723543488665e−14|−5.9604562585094086e−8|

这些数值由实际父/子checkpoint重算，与ROUNDOFF_BOUND.public.json精确Fraction全部一致；不是相信LP浮点容差或名义v。

## 浮点推导及其边界

令u=2^-53，a=2^-1022，n=100，gamma=nu/(1−nu)。对于由48个系数与hidden乘积、加和及bias组成的dot，在不溢出、每个舍入满足相对误差≤u加绝对容差a、最多n次相关舍入的模型下，绝对误差由gamma*sum|coefficients|+n*a/(1−nu)控制。hidden模≤1，所以不需知道具体h。对父、子各加一份误差界，仍保留严格负裕量。

标量48次乘法、47次求和、1次bias共96个操作，满足100上限。向量BLAS的实现可能含额外部分累加，任意BLAS都≤100并未在此证明；已限定“满足所声明运算模型”，不能将其改写为无条件库实现证明。FMA、重排或底层SIMD是否满足这个合同需要单独检查；只要合同成立，误差界也覆盖不同累加顺序。tanh自身无需近似误差定理，但必须产生相同、有限、落在该cube的hidden。

未改的belief行、非network工件及deterministic编码器使terminal输出和mask保持不变。若原父选择terminal，三个continuation严格下降且terminal相对顺序不变，在相同合法mask和tie rule下仍选同一个terminal。因此parent terminal→child continuation不可能。这是动作方向保护，不是总体收益保证。

不保证continuation→另一continuation不发生；不保证所有新状态下mean/CVaR/J改善；不保证FOSD；不把128TRAIN全Actor+PMF通过当新holdout。ROUNDOFF_BOUND生成时的full_Actor_training_verification_pending=true是较早工件，后来的full_actor_train_v1证据应另外绑定，不覆盖原记录。

## 复现

review_monotone_bound.py只读实际父/子及bound，输出INDEPENDENT_MONOTONE_BOUND_REVIEW.public.json。原训练结果另绑定身份并保持原样。后续共享encoder实验使用既有E6/Direct/Adam，不把这个新9词候选悄悄并入已经冻结的第三轮比较。
