# 保存路由与输出组合的独立复核

## 结论

保存数据核验首次通过，共 **167 项**。四个评估身份、12 个相关私有输入/预测 artifact、四条 validation 路由、三条已经冻结的 test 路由及固定 H 下的改善下界全部接合。没有导入或重跑原 evaluator，没有加载 Tensor，没有新增 forward/backward。

二维求解器、随机选择与物理组合的区分、固定 profile 证明、风险尺度统一理论均已全文审读，未发现本次范围内的代数或符号阻断。实际 driver 的 IO 首错问题已经 Root 修复；修复后完整版本与数值不变性均已复核。这里的静态审查不代替最终 Colab/ROG owner、实际输入和运行结果的独立验收。

## 保存数据的来源和独立方法

原 20 件评估包为 635526 B / ecf4c0cc4299234d48fc3461666d66690361a0c97fdf4759b077aa59d83de36a，全部成员逐字核 pin。六份路由发布文件从提交 2f6167b9e59fb30db271388d4118c531267e0b4e 全文取回，与已保存原件相等。原 evaluator 为 8044 B / e555658a817e54ac0bbbc844fb82a0685b395c82f84fb5d92809d828541d1912。

独立 verifier 为 11610 B / ed9007643f2b1737cae4e96b4d6257d8f76bc8e2bfc29d8ca3cd028c0156e543；三件源码/输入包先封 Git 8ab3a0954278a23e9e8512c4520fd21ed1ad6431 并全文回读，之后才唯一执行。RESULT 为 46486 B / d3970a0f72b8eaa17373649d4e60d1d6f6fe18eed2de977bc9f0c5a99142d036。

原 binary64 通过整数比提升为精确有理数。方差用 E[Y²]−E[Y]² 重算，与原代码中心化求和写法不同。根区间用下端网格整数、下端平方、下一格平方和上端完整性验证，不调用原整数平方根搜索。每条路由的 128 个 float.hex 字、来源 generation、预测 artifact 和两模态均值都逐项连接。

实际限制为 CPU 10/15 秒、AS 256 MiB、45 秒 alarm、输出 4 MiB；只处理固定四份保存评估和七条原结果行。这不是任意输入的硬完成保证。

## 验证集选择和固定测试结果

精确可行集合只有 old_old 与 new_old；唯一选择为 image=final、speech=initial。选中目标下界与其他可行目标上界之间相隔

497684222354982508185495199885799 / 166153499473114484112975882535043072，

显示值约 0.0029953279583829254。选择文件绑定 protocol，结果绑定选择文件；源控制流确认先完整写/读回选择，之后才 decode/evaluate test。test 没有重选。

| 比较 | F 改善下界（显示值） | 固定 H 的 U 改善下界（显示值） |
|---|---:|---:|
| new_old 相对 old_old | 0.002804388281355515 | 0.0027359885671761125 |
| new_old 相对 new_new | 0.0005926942495732002 | 0.0005782382922665367 |

完整分子分母见 RESULT。test 图像均值改善，语音保持旧分支均值。原主体 45 项与结果写入后的第 46 项回读严格区分。

固定 H(u)=c*u+ell*logcosh(u)，c、ell 取原 binary64 的精确实数值。c−ell>0，故全局严格递增且为双射。正 F 下界除以 c+ell，负下界除以 c−ell；本次两个正下界的精确转换均核同。浮点 U 仅作显示。已看过开发汇总这一事实保持披露；结论不提升为盲测、总体保证、物理净收益或同时多模态语义生成。

## 二维物理组合与随机选择

审读原件为 group_output_mixture.py（10027/171bfc75c5b994f4187c62647d89c1760d0cdbce641ffb14a8e559d6833e7e0d）、THEORY_ZH.md（5783/1667d9a0d3715cce2e07e6437cb74db6f08d6cbfd633796dc29fc776459d9ad6）、LAW_SELECTION_VS_COUPLED_OUTPUTS_ZH.md（3892/e508b662bd06e8099eff0602e0d2368e45f45c69a4d06c57a641015002808934）。

同一输入的两个真实输出插值得到 y_i(w)=a_i+(d_i+A_i)w−A_i*w²。A_i≥0；组均值约束精确化为 w[(dbar+Abar)−Abar*w]≥0。源码的三类 [0,u] 分支正确。prepare 通过端点与必要顶点检查整条曲线的共同支持，不将组均值约束提升为逐样本保证。

支持直径2、beta≤1/2使 F 的各坐标偏导非负。协方差形式的 Cauchy–Schwarz 不等式给出 F 对终值向量的凹性，因此与逐坐标凹输出曲线复合后，在固定二维矩形上仍凹。源码均值导数、方差导数和风险导数系数正确；风险分子允许负值，对根端点商取 min/max 的处理正确。

epsilon=sum max(0,−w_g*l_g,(u_g−w_g)*r_g) 界住整个固定矩形的最优差距。活动坐标 w=u*x 的新二次振幅为 A*u²；源码正确。移动只在候选下界不低于当前上界时接受；最后保留实际 gap，不把八轮优化当成收敛证明。

完整策略随机选择的前两矩对选择概率仿射，其 F 二阶导为 beta*sqrt(delta)*[a²/s+(b−2*mu*a)²/(4*s³)]≥0。因此完整有限单纯形存在纯策略最优者。有限条件路由的乘积单纯形同理；文中保留了仅平均约束可能产生随机化顶点的必要例外。物理输出组合需要共同输入与共同概率空间，不能用边际法则或参数平均替代。

## Driver 的首错修复

前版 10680/484a676355c1790ed2f6b7231c6b68354e83fbd4f9a5dbbe6ad95a536c5ed1a5 存在具体留证缺陷：finally close 可替换 write/fsync 首错；最终 GROUP_STATUS 写失败时，可能尚未输出已构造的数值/归档失败 summary。

Root 修复后版本为 12179/dd293f5bce52219084949a0eaa50d0ae0db927bc84f6e9fe5a99931ed1c216d1，已全文接受：首个异常与关闭错误分别保留；记录已写字节、fsync/readback 状态；traceback 留尾部并附原 UTF8 全长、SHA 和完整标志；最终状态文件失败先输出已构造 summary 后失败返回。

纯文本精确接合确认 profile/import、输入 decode 与 report_only evaluate、完整 fit/freeze/test/comparison 数值主体三个区域与前版原字相同。test 的 prepare 只验共同曲线；evaluate 使用全 [0,1]×[0,1] 和 report_only，因此允许保留退化而不重选。MSE 从质量还原时 image alpha=1、speech alpha=1/2，符号正确。signed F→U 分支正确。

本节只记录源审；后续新实际运行与本源审分开留证，本独审不重跑优化器。

## 风险尺度统一理论

THEORY_ZH.md 为 6184/ec97b338a9968bacb8c932acdbb4fedbbc7ef1bdad50c8070293e108c58d0706，已逐式核对。

令 kappa=d_h/h、Gamma_h=v_h/h，风险率恒等于 K_kappa(Gamma)=sqrt(kappa*(kappa+Gamma))−kappa。其有理化形式、关于 Gamma 的导数≤1/2、关于 kappa 的非负导数全部正确，故一步 O(h²) 方差余项给出对正 kappa 一致的 O(h) 风险率误差。

有限正 kappa、kappa→∞、kappa→0 三种极限及以下界正确：

Gamma/2−K = Gamma²/[2*kappa*(sqrt(1+Gamma/kappa)+1)²] ≤ Gamma²/(8*kappa)；
K ≤ sqrt(kappa*Gamma)。

尺度表中 d_h=1、sqrt(h)、kappa*h、h² 分别给 O(h)、O(sqrt(h))、O(h)、O(sqrt(h))。总误差保留光滑解、共同域、稳定和统一局部矩前件，没有由局部展开宣布整个问题适定。beta*L≤1 的一步单调性和 L-infinity 常数1不依赖 d。

对显示的局部目标 J_kappa(w)=a^T*w−beta*K_kappa(w^T*Sigma*w)，Sigma正定、beta>0时，q=a^T*Sigma^-1*a 的阈值 q<beta²*kappa、有限最优点、最大值、等号不取到的上确界及超阈值无界全部正确。风险关于 w 的 Hessian 在有限点正定；K 关于单独 Gamma 的凹性不与此矛盾。二次极限持仓 Sigma^-1*a/beta 和最优值 q/(2*beta) 正确。

该解析式只适用于所显示的局部 Hamiltonian。若真实生成元另有依赖 w 的独立 Itô 二次项，应显式保留后重解，不能塞进线性向量 a。有限控制域上的统一 Gamma 上界也不能自动推广至无界控制。原文已有接口、紧域和生成元范围说明；这是适用边界，不是新的代数错误。

h=1 的同一原实验不能识别连续化偏好；参考时间、风险尺度、beta、共同H、条件核和费用均须显式冻结。当前固定输出后处理不证明某个连续极限。

## 保全与限制

完整输入、独立源码、首次167检查结果、执行回执、已读静态原件及 driver 前后版本共同封存。最初把 commit 2f6167… 当作 blob 查询所获原404亦保留，随后以正确对象类型全文读取六文件；原数据无误，没有因此重跑科学。

本任务不修改原评估、旧训练权重或候选源码。没有重放旧失败任务、原训练或已冻结测试策略，没有新增模型或资格菜单。普通 Git ref 由 Root 统一管理。
