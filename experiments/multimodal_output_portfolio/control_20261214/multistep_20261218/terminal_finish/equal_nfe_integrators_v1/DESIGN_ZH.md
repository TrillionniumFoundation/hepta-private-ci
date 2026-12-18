# 同16 NFE的真实积分方法探索

本轮只比较同一冻结 MUNI 图像特征生成器上的 uniform-8 Euler 与 uniform-4 Heun；两条路径每个 cohort 都是16次整批 decoder forward。已有八图及其历史质量已经被查看，所以本轮属于探索，不是盲测、内容泛化或确认性优越检验。24个新输出全部报告，不以质量改善作为成功条件。

## 1. 真实执行范围

12个原 cohort 来自3个固定flow seed、mean/sampled posterior、matched/cyclic_shift_1 context。每条路径共同处理八张图，复用精确已存context和initial_noise，不新抽噪声、重算encoder/CLIP或训练任何参数。成功运行产生24个整批终点、192个逐图终点；这些仍只涉及同一八个内容。

新方法对照为已有 prefix7+Euler FINISH，成本同为16 NFE。旧uniform-7 Euler为14 NFE、uniform-25 Euler为50 NFE，它们保留为明确标价的参照，不能冒充等费用比较。生成全部结束后再重算所有三种基线的质量，并保留原MSE、raw CLIP cosine、检索指标与范数。

## 2. 直接调用原场，不重写骨干

admission.py复用旧的源/权重/包准入约束，从原资产中导入已绑定的quality_components和quality_precision，读取原75个decoder tensor和原FlowSampler定义。integrators.py直接调用原FlowSampler.step及其原_predict_velocity；外层观察器只记输入、返回速度、时钟与实际费用，不改变网络、CFG混合、求值顺序或返回值。

两个网格均由原make_timestep_grid生成。8步网格为0,1/8,...,1；4步网格为0,1/4,...,1。所有这些数都是float32精确可表示的二进制分数，原linear schedule使用torch.linspace。源码仍逐字节检查实际clock与独立常量构造相同，并在协议记录由Python struct静态序列化所得SHA。

设实数状态z、场v、步长h。Euler为

    v1=v(z,u),  z_E=z+h*v1.

Heun为

    v1=v(z,u), z_E=z+h*v1,
    v2=v(z_E,u+h), z_H=z+h*(v1+v2)/2.

实际执行使用源的d_tau和原float32运算顺序，不用实数代数重排替换浮点代码。每个accepted state都会与同一实际v1/v2按原运算顺序重算的结果逐字节核对。这个核对验证实现路径，不是独立评估网络场或宣称求得真实生成最优解。

Heun每步重新调用两次真实场，每次场又执行两个CFG分支，所以4步×2场×2分支=16 NFE。上一corrector的v2是在predictor z_E上算的；下一步必须在accepted z_H上重算v1。没有跨步斜率缓存，没有末点额外FINISH，没有未收费探测或拒绝步退款。

## 3. u=1的静态接口审查

原FlowSampler的noise_scale=1使alpha=u、sigma=1-u、tau=u。pred_type=v且CFG rescale=0进入直接v分支；_v_u_to_v_tau在noise_scale=1直接返回v_u，不含1/(1-u)。denoising_state(1)=1，模型TimestepEmbedder将t送入有限频率sin/cos后通过MLP，不在t=1取logit或除零。

因此原源码允许Heun末次corrector在u=1求值。每条Heun路径会实测并记录两次端点decoder调用，总计24；Euler8的最大求值时钟为7/8，没有端点场调用。数值有限性仍必须实跑检查，不能仅凭接口审查保证。

该源训练loss把v target的1-u分母下限设为0.05。可在端点执行，不等于端点场具有已校准的语义质量或生成误差保证。本轮不把Heun的局部数值阶数当作目标MSE改善定理。经典Euler/Heun阶数结论需要光滑稳定场和相应局部误差条件，也不保证接近已学场就更接近评价目标。

静态依据：flow.py blob1a159225ca2c8322f024a24d00e5d55afc52e662；MLPFlowDenoiser blob78250faa1392b28dc4f49c034592a083459ddccb；TimestepEmbedder blob493b1dfc93b63dae8d1232e79aaac3177430a743。

## 4. 观测/标签边界

准入阶段可以hash全部旧文件字节，但生成只解包context和flow_noise数组，不materialize target、旧生成输出或质量数组。生成器接口没有target/quality参数。方法、步数和顺序在协议固定，不能根据质量选动作。

所有生成已结束，包括失败导致生成终止之后，reporting.py才调用evaluation_inputs读取评分目标和历史输出。评分不能触发模型forward。未开始、失败与完成路径都保留；失败后不换参数、换容差、删cohort或恢复重跑。

## 5. 实际工作与保存内容

成功总计384 batch NFE、3072 sample NFE、192次真实场求值、144个accepted steps。每个CFG pair的Linear MAC为1097859072，每条16 NFE路径为8782872576，全轮为210788941824。

条件分支37个Linear层，无条件分支跳过context_proj的两层：35×384+2×192=13824个层调用。费用从加载记录的矩阵shape与实际hook重新核对，不只靠声明计数。MAC只覆盖Linear运算，不等于所有FLOPs或硬件测量。

TRAJECTORIES.npz保存192个实际返回速度、144个accepted state，共336个float32数组。每步/每场收据含输入/输出hash、时钟、实际进入/完成调用、MAC、instrumented wall/CPU time；Heun predictor可由前一状态和v1重建，并与实际第二场输入hash核对。所有初始状态绑定旧noise字节，不重新采样。OUTPUTS.npz成功时有24×15=360个新终点/指标数组。

旧Natural36已付792、prefix已付600、FINISH已付72 batch NFE，分别列为历史acquisition，不当成此次新增或免费部署成本。本轮不声称墙钟加速：仪器化trace、hash、保存状态和报告会影响时间；真实field/step/path与全进程时长分开记录。

## 6. 准入、资源与一次执行

当前科学profile是原CPU参考路线：Python3.12.3，NumPy2.4.6，Torch2.14.1+cpu，Torchvision0.29.2+cpu，Pillow13.0.0，einops0.8.2；精确旧venv、source/AST、75权重、precision和输入hash均需通过。CPU线程/interop均1；源墙时600秒，外层660秒，内存4GiB；输出目录必须不存在。

优先检查HeptaRuntime正常Colab/Kaggle准入。2026-12-18T10:43:24.905Z的Colab authenticated T4 ready记录，不等于本科学profile的资产/环境已绑定。若Colab能建立同一CPU参考链可在那里运行；本协议不默许CUDA替换。采用T4 GPU须另冻结CUDA路线并在同设备重采比较基线，不能把CPU/GPU混合比较称为纯积分方法差异。

外层必须先发布并回读精确源码，再绑定source commit、源码hash、argv、环境、UTC起止与原始stdout/stderr；使用独占目录和一个明确的HeptaRuntime幂等键。若作业状态未知，应查询既有作业，不重新启动别的命名空间。准入失败和真正开始后的部分失败须分别保留。

接口为run_equal.py --asset-root OLD_ASSET --prefix-root OLD_PREFIX --finish-root OLD_FINISH --output NEW_OUTPUT。OLD_FINISH包含其原sources/及results/；它不是新任务的输出目录。现有desktop原路径可直接满足此布局，host实际选择由正常资源准入决定。

## 7. 通过条件与解释

必须完整覆盖24路径、4个无新增调用的budget/reuse拒绝、384真实trace、144个浮点更新身份、12对重复同初始场身份、75个权重前后相同及生成RNG不变。每个方法都在同一cohort上与现有16 NFE FINISH配对；mean/sampled和matched/cyclic分层全部报告，undefined cosine保留mask/None。

这些条件证明源约束下执行和计数正确，不证明新方法质量更好。质量不改善是允许且必须保存的发现。更优方法若由本轮选择，至少另做冻结的新噪声条件验证；内容泛化仍需要独立新内容组。自适应dt/停止策略、风险critic、全模态联合质量、encoder/骨干训练和最优NDU组合都没有由本轮自动完成。

静态准备只做源码阅读、AST parse/compile和无模型的clock字节构造。尚未调用任何新科学model forward；该事实不得写成已完成实验。
