# 共享 policy 的完整支持 range-normalized 约束：冻结方法合同
状态：PREPARED_ONLY；未运行源码、AST、模型、训练、solver、H 或云进程，未移动 refs。
新的 RUN_ID=ndu-colab-shared-policy-range-normalized-v1。
逻辑 TASK 仍为 ndu-colab-shared-policy-ndu-training-v1，保持原 ZIP INPUT_CONTRACT 的原始数据身份。
源：2267e181a0b785b4f0744753f925716e16a546b9；1122行/59862B；
SHA256 1651e6f0f989c1c2706eae03915ffd8e13bd60632cdebcf98a3b6613f2f74520。
相对 d4d4e146ae36ed46f63f2a5f906c1d1e66a6c19a 的17组正逆差分：8fedd0abe942b4abdb22838a43766b88f9d9d650。

## 1. 不覆盖原负历史
原 Colab v1 在 full_public_observation_lookup 准入失败，0 cohort/0 Adam；原失败不改判。
修复 v2 准入检查通过不等于训练；其固定数学另在 CPython3.12.16 local profile 运行，192 Adam 全完成但两组97 iterate全 numerical infeasible。
该本地负结果和只读 saved audit 独立保存，不称 Colab 成功，不称新方法已有结果。
新方法的动机是 raw quality residual 的单位；原 local λ 最大约6.27e-4，未触cap128，故不能说这次是cap打满导致。
本次代码不删掉任何失败行，不提高κ容忍度，不借开发数据决定scale。

## 2. 固定输入与原任务
完全复用 original_inputs_v2.zip：670503B，SHA74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d。
16 members 解包2903455B；原8 train树/584叶/72节点、原完整public grouping、115初始F32 policy参数、
固定677d generator、95899原32κ、text/image/audio/video顺序及原Q32净reward不变。
ZIP 中 original model/tree 只核字节来源，不 import/execute；不用dev，不新增生成器或codec调用。
原 INPUT_CONTRACT 给出的数值 recipe 仍逐项核验；本合同显式新增约束单位，不能说该旧合同已经描述新算法。
原8999B adjoint prefix原字、SHA25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71不变。
admit_environment/policy_forward/recursive_utility/assess_laws/candidate_assessment/Hamilton/leaf_masses定义全字未改。

## 3. 精确尺度与中心化
每个固定请求c、模态m，用完整73叶原Fraction质量计算
  s_cm=max_i Q_i,cm-min_i Q_i,cm。
s>0 时先精确计算 a_i,cm=(Q_i,cm-κ_cm)/s_cm，再单次转float；
同一physical law下 Cnorm_cm=Σ_i μ_i a_i,cm。
精确归一化算术中 Cnorm=Craw/s，因此正s不改变原κ或精确可行集。
s=0不做除法：原baseline准入必须已证明该constant≥κ；该行保持exact support/constant quality，normal residual置0，质量参数梯度0。
这不是对负constant违规行置零；这样的原输入在训练前被拒绝。
scales和centered qualities只由固定train支持决定，不按迭代结果、dev或目标profile重新估算。

## 4. 新 Lagrangian、梯度与 dual
  Lnorm=(1/8)Σ_c[U_c+Σ_m λnorm_cm Cnorm_cm]。
普通质量仍在原physical μ下取期望，不施用隐式R的折现、tilt或方差聚合。
原递归U/mass adjoint不改；每个叶的quality sensitivity加Σ_m λnorm_cm a_i,cm。
原mass/q、softmax、1.5tanh及115共享参数链不改；五动作连续q仍1/16+11p/16。
dual逐请求更新为 clip(λnorm-4*Cnorm,0,128)，等价整体平均L的dual步长32。
在精确实数中 λraw=λnorm/s，因此对应
  λraw_new=clip(λraw-4*Craw/s²,0,128/s)。
所以这是新预条件器；不是原raw cap128/step4，也不保证与旧Adam路径相同。
cohort返回 normalized_constraint_residuals 顶层8×4，train_one仅从该字段更新dual。
原raw quality/margins及feasible_rows仍存各root；normalized rows不逐epoch重复加进TRACE roots。

## 5. 原硬选择门保留
每行 min73Q≥κ 的exact support充分门不变；constant行用exact常数与0梯度。
其余行仍要求原raw浮点 margin≥1e-10，不改成 Cnorm≥1e-10。
raw-C/s与centered-float Cnorm可能存在舍入差；不把数学等价当作浮点逐字或区间认证。
原115参数、同初θ、两profile各λ0、Adam .05/.9/.999/1e-8、box4、global gradient cap1、96×2均保留。
两目标mean/implicit各97保存状态；依自己训练目标选最高raw门可行iterate，严格大于保最早tie；没有则final infeasible诊断。
整数评估不反向重选。原eight directional gradient checks（2方向×2步长×2目标）以新Lnorm为被验函数，
固定非零λ的数值和阈值5e-8不变，失败即无训练。
已知原D16 incumbent可行，不证明连续共享q参数类存在可行点；本新方法仍可能全部失败。

## 6. 原前向/评价与真实执行的界线
选中115 F64先round F32；数学参考forward的softmax p再round F32，走原exact Fraction Hamilton；不round连续q。
分别报告连续selected、rounded-θ连续、reference Hamilton的原32 exact quality signs和三profile float U。
这是参考policy实验，既不是实际Torch counts/full-tree，也不是checkpoint已采用或部署。
不改变公开过滤、hidden-J信息或physical chance，不添加根混合风险层，不把每root最优表拼成共享NN。

## 7. 准入、预算与出版
正常Colab CPython3.13.18/private-cpu-process-60-v1的完整环境准入原字保留：
before private attestation、router RUN_ID、源码SHA、资源身份、真实Python/pid/affinity/nice、原输入文件均核。
CPU45/46、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、1CPU亲和、nice≥15、cgroup=false。
应用预算仍全进程CPU32、从Linux birth计wall45、alarm58；cohort≤240，无续轮或额外进程。
成功构成仍227cohort=18梯度前门+3初值+194训练+12最终连续评估；
192Adam、6144dual rows、144候选Hamilton、72原counts核、16488节点参考forward。
新增只在固定数据准入计算ranges/centered Fraction，并每cohort增加ordinary normalized weighted sums；不增加forward/R/exp/optimizer调用。
五输出名字/每件1MiB/联合3MiB/create-only/readback不变。ADMISSION和RESULT显式记录METHOD_SPEC与32行scale/raw单位；
TRACE仅新增单份method/单位header；五件完整且normal exit0及after attestation才称完成。
硬终止或超量可能留下不可认证前缀；失败保留，不自动重试、不扩预算、不放松原门。
父router plan180/execute600/collect180秒各256MiB、CPU100/nice15与child分开，非合计cgroup资源保证。
collect上限4MiB；正常上传、plan、execute、collect和refs均由ROOT独占，本准备包不调用。

## 8. 当前状态
数学条件和17处精确字面差已静态复核；新actual gradient/iterations/feasibility/CPU/outputs皆null。
原saved-reader由ROOT唯一执行并通过70489含出版检查，REPORT843da974efe2b386af064d90e18939e34a25a51e；
该通过仅验证原负结果，不是本新训练的通过。
