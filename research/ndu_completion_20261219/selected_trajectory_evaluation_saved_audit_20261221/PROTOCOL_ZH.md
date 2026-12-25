# 固定 selected 评估的保存结果数学审计候选

当前仅源码准备、静态审阅与 AST；没有执行本审计、打开目标或新评分数组。运行须先冻结七源、Git 预发布和回读，再由根任务授权唯一独立进程。输出新建，第一次失败保留，不放宽容差、换输入或重跑科学评估。

## 对象、身份与真实退出

原科学提交固定 da3b608fc843cc2bcb74f05d6ee160fa3d2ba445，freeze 845474f834fad964890eabc6a6612fd05059705968cf28b732028fca8c4949e9。新 export 与 score 的 collector/内层 manifest、RESULT、EXIT_RECEIPT、真实 Popen.wait 和原 H 成功终态均固定。完整 export/score/旧104成员 score 的成员集合及 SHA 在读取数组前逐项核验，结束再次检查；原九科学源只读取字节，不导入。

三 seed 1103/2207/3301；新 path_zero/path_loo/event_bound_loo 各 stochastic/greedy/actual，共27组。旧 initial_dynamic/actor_only/generator_only/joint/static_T/initial_static_T 的48组仅复用已封存评分数组；不重新生成旧模型，也不把代数核对称为再次独立重算旧图像质量。

训练链直接核固定原 H terminal、collector/stage/science 的原 metadata 字节、真实退出与 9 fits/5400 updates/691200 paths。训练完整原件在原 export 门已逐成员验证；本审计只重核其中用于引用的元数据，不再次读全量训练路径、权重或更新图。36行 train-development 表的训练数值逐项回溯原 training RESULT，而不是从开发样本估计。

实际 runtime 固定隔离 CPython 3.14.4、NumPy 2.3.5。H 原始回包含本任务内部 launch nonce，单独私有保存，公开材料只引用其 SHA 和成功状态；不得将原始私有回包放 Git。

## 独立重算

目标为固定已使用的359行开发集，SHA dbcc2b795b939b1521b0dd7d5d2b6b4d796614d84129873fac6bdeb57fb49942。按原 ID 原序全部保留，不访问 test 或新外部集。目标只在全量身份/终态门闭合后打开。

audit_math 使用逐像素 Python 浮点运算与 math.fsum 得 foreground 加权 MSE，再显式列出 STOP/T/TI/I/IT 的 10/100/100/10/100 历史。由保存 p0、pt、pit、actor 概率独立重建 stochastic/greedy 320叶质量和费用；greedy 是保存的 mask 后概率首 argmax。TI 图像按新 token j、IT 图像按旧 token i，先逐叶形成正确 token 指示乘 (1−MSE)，再求期望；不会相乘两个边际期望。

54批 law、9份实际 samples、3231条完整 trace 全部纳入。实际样本另按真实图像和 token 算 G/C/J；trace 检查源 ID、原 little-endian F64 图像字节、公共候选、actor 首 argmax、STOP同载荷、forced STOP、实际 Linear 序列/形状/MAC/18k预算，核对策略总账本。只验证已保存 RNG before/after 的连续链和抽中 token 的正概率；不调用 PCG64、NumPy choice 或原采样器，不宣称重新验证 RNG 状态转移。

## 数值与全部表

容差在读取本轮数值前固定：质量/效用/准确率/MSE及一般汇总 atol 3e−12、rtol 2e−12；MAC atol 5e−9、rtol 2e−13；law概率/归一化 atol 2e−13；实际路径对批 law 概率 atol 2e−10、图像 atol 2e−11。不同求和顺序只在这些数值比较中允许；不因结果调阈值。

严格符号另按原保存 F64 数据核验：逐输入先按三 seed 做声明的 NumPy F64 均值，再作 candidate−comparator；全部216份 paired 数组必须精确等于该差。严格大于/小于/等于零不设容差。独立 math.fsum 重算用于均值表的额外数值对照，不用其末位差别重定义原正负数量。

完整核27新+48旧、加 pooled 后100策略行/1000类别行、216配对行/2160分类配对、36训练—开发行。期望模式对静态 fixed，actual 对静态 actual；其他比较者保持同模式。不抽样审查、不选择较好 seed/模式、不删负项、不做 bootstrap。

## 结果与作者边界

候选作者 repository_audit 曾编写旧 joint scorer；本次重算没有导入或调用原 scorer/law/model/path 模块，数值组织改为标量像素/显式历史求和。它是独立实现的保存结果交叉核对，不应称为完全作者独立的复验；根任务仍需交叉审阅。

checks.jsonl 逐检查 flush/fsync，首失败保存具体数值与 traceback，输出 AUDIT.json/完整 MANIFEST。自身 freeze、原源/manifest/目标首末不变。只声明本次审计实际检查覆盖，未验证的 RNG 转移、旧图像质量重算和全量训练重哈希都明确为 false。

内部 exit_code 仍需独立外层真实退出回执。即使全部通过，也不产生新的训练、推理计时、独立 holdout、全模态能力或全局最优性结论。
