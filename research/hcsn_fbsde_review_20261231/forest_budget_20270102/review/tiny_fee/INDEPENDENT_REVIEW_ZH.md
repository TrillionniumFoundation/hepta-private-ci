# 微小费用修复独立复核

结论：新 forest_budget_feedback.py（SHA256 11e4c0b3b04d12eb037214b4b2ce5def8f0b74562d86f52e7579b6a5dbc2121d）修复了旧版本（3f68d92a993074375a8cfa3e9a72ee94edc1d1be1389106f9675f3265e299dc5）的 mpmath entropy 消减。未修改候选。不是正式冻结资格面板。

旧源码和结果在 recovery/runtime/tiny_fee_review；新快照及完整结果在 tiny_fee_review_v2。两目录均含 SOURCE_SNAPSHOT.json、RESULT.json、RESULT_RESOLVED.json 和可复现脚本。所有候选依赖均按 SHA 冻结，执行期间源码未变。

## 缺陷与修复证据

单 cell，beta=.2，D=.5，x=1.4，T=.75，refractory=1，temperature=.8，fee=1e-20，budget=0。费用 span 触发 80 位计算而更小 dual 不再增加精度。旧 exp(t)*t-expm1(t) 从两个 O(t) 项减出 O(t²)，新版采用局部无消减级数。

| dual | 旧额外代价 | 新额外代价 | 独立正积分参照 | 新相对误差 |
|---|---:|---:|---:|---:|
| 1e-80 | 7.454314997801353e-162 | 7.470203429517085e-162 | 7.470203429517088e-162 | 3.97e-16 |
| 1e-90 | 0 | 7.470203429517085e-182 | 7.470203429517088e-182 | 3.59e-16 |
| 1e-100 | 0 | 7.470203429517086e-202 | 7.470203429517088e-202 | 3.65e-16 |

旧第一例相对误差 .002126907502，后两例为 1。这些结果并未输出下溢。只检查总 original_policy_value 会因较大基础费用掩盖额外代价错误。

独立参照令 a=dual/temperature，q 为未加 dual 的超预算概率，使用 temperature*a²*integral_0^1 s*q_(as)*(1-q_(as)) ds；其中 q_t*(1-q_t)=q*(1-q)*exp(-t)/(1-q+q*exp(-t))²。这是正积分，不调用候选 entropy，不减两个一阶项。首达概率独立计算。

## 数学审阅

Bernoulli KL 分解正确：若 l_s 是倾斜后与原两类概率的 log 比，phi(l)=exp(l)*l-expm1(l)，则 sum p_s*phi(l_s)=KL(Q_dual||Q_0)，因为倾斜前后总质量均为 1。故 J_original=V_0+temperature*KL，等价于 V_penalized-dual*q。新版无消减级数是 sum_(n>=2)(n-1)*t^n/n!，递推与已有浮点后端相同。

单位质量改写 H_corrected=1+Z-M，其中 M=product_i sum p_i，等于 1+sum p*expm1(-C/temperature)。精确概率律 M=1 时严格等价真实分区。存储浮点质量 M 一般不精确为 1，因此这是物理单位质量的数值修正，不能声称与未修正浮点权重的 Z 完全相同。后验用 raw safe/bad odds，cavity 分母用修正值，恒等式应按舍入容差理解；未删除计数支持或裁剪风险。

风险导数正确：q=B/H，r=H_x/H，s=H_xx/H 时 q_x=B_x/H-q*r，q_xx=B_xx/H-q*s-2*r*q_x。选择较稀有一侧再取 complement 与之等价。使用相邻 cavity 差和首达尾导数，不使用 p'/p。所有导数针对固定 dual，不能混入重新拟合 dual 的导数。

## 数值范围与参照精度

10 个 targeted cases 涵盖 1e-300 费用、全超预算、极小 dual、正负微小 pair coupling、零资源权重。通用字段经参照精度问题消歧后最大相对误差 3.59e-15；额外 KL 正积分参照最大相对误差 4.79e-16。三组中心差分 step=1e-4，V_x/risk_x 最大相对误差 7.27e-9。

90 位原枚举在纯 dual=1e-100 的总原目标，以及 1e-100 四节点耦合、零资源权重节点的微小 risk_x/risk_xx 上自身消减。不能把 RESULT.json 的这两个 raw 差异当作候选失败。未改独立参照原件；resolve_extreme_checks.py 显式把已加载模块 PRECISION 设为 240，结果另存 RESULT_RESOLVED.json。两例最大相对误差分别 6.28e-16、2.46e-15。

## 存储记录

V2 首次运行在结果写入时 ENOSPC；仅清除了本代理可重建字节码和重复存储，再完整重跑。旧源码、结果字节保留；相同冻结依赖采用硬链接节约空间。所有已完成 V2 JSON 结果已在持久目录；当前磁盘再次已满，报告与完整恢复压缩包放 /tmp，供主代理立即保存 Git blob。未启动云任务。
