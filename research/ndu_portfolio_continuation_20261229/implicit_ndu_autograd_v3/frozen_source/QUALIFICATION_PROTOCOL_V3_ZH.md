# 可微 NDU 一阶算子资格 V3：执行前冻结

本资格针对 implicit_ndu V2 的标量联合矩备份。当前仅写入和AST/身份检查；完整源审、运行合同与唯一入口冻结后才运行。V1的域门和溢出问题、原件及审阅保留。

六份科学源为 implicit_ndu.py、decimal_reference.py、qualification_cases.py、qualification_checks.py、qualify.py、本协议。核心逐字等于V2的6398字节源（SHA256 74919dc251b441193f877a6b427ad8e4fbe705b445126327033c7d9b87f52535）。核心用精确有理域门、80次二分、隐式一阶导数及有限乘积检查。无外部数据、模型权重、native或参数更新。

## 样例和参考

七个固定单步覆盖非均匀三原子、beta=0、Delta=0.001、Delta=4、零方差、lambda=0的单原子和64原子。均为代数输入，不是自然多模态质量数据。三步共享目标把同一个三维theta用于每步continuation、logits和rate，并串接输出，核完整参数链和直接项。

独立Decimal只重算完整softmax/联合矩/隐式目标，不导入候选或复用导数。binary64以Decimal.from_float精确转换，100位精度、每根320次二分、根残差门1e-85。完整目标中心差分步长1e-20。

七单步169个梯度分量加共享参数3个，共172个；标量值8项。根请求严格366=单步345+共享链21，无缓存，预算512根，实际迭代全部保留。这不是训练步数。

值绝对误差门2e-12；梯度门2e-10+2e-9*abs(reference)。这些为数值诊断，不是完整梯度误差定理或向外舍入认证。continuation非负性/质量和与logit梯度和诊断容差2e-13。

前六单步和共享链作7项PyTorch gradcheck：eps1e-6、atol2e-7、rtol2e-5、fast_mode=False。64原子的129分量全部有Decimal差分，但不另计gradcheck。开始设torch.manual_seed(2991)，报告实际库版本、构建和线程。

固定continuation/rate而保留logits=theta时，概率梯度最大绝对分量须>1e-3；detach logits的对照与完全不依赖content参数的图均须返回None。这里None表示未连接，不是漏测，也不是已有内容训练。

## 十项固定拒绝

1. float32 continuation。
2. 正continuation。
3. 非有限logits。
4. 正rate。
5. 65原子。
6. M=1+2^-52、beta=1-2^-53、R=0的乘积舍入反例。R=0使其余域约束合法，单独检验精确beta*M门。
7. rho=float(.1)、lambda=0、M=3、R=float(.30000000000000004)的rate域反例。
8. 二阶自动微分请求。
9. 合法Delta4/rho2e-6/lambda0/beta.1/M4/R0、常值continuation与upstream1e308的乘积溢出。
10. Trace(maximum_calls=1)第二次请求。其独立trace第一条记录和第二次在新记录前的拒绝分别保留。

每项匹配预定异常类别，不改门、不自动重跑。独立trace两次forward尝试另行报告，不算入主trace条数。主Trace上限4096是诊断范围，不是owner配额或native W。

## 资源与归档

优先正式Colab/Kaggle小型CPU合同。要求一个实际affinity CPU、Torch线程1/interop1、冻结且实际核对的每进程AS上限；可用16GiB AS-only，不要求整树cgroup。实际Torch版本与冻结入口参数相同。外部硬超时由正式运行回执证明；内部180秒是逐阶段及最终验收门，不是独立硬终止保证。

完成阶段用O_EXCL/fsync写JSON。每项single/shared/dependence行和每个负例在执行前即挂入report；actual/reference及比较误差、判定先写入该行再断言。非有限数以字符串留存，避免allow_nan=False导致失败证据无法序列化。失败保存阶段、在途及已有比较、全部主trace/Decimal trace、源前后身份和原异常。硬杀可能缺最后文件，须保留实际进程与已有原件并报告不完整。数据均为公开代数样例，无私人权重、媒体、SQLite或token。一次科学执行，无自动重试。

通过只说明冻结实现的一阶值/梯度数值资格。真实HCSN内容训练、共同自然语义、完整模型最优性、一般随机梯度估计和二阶梯度须另行建模与实验。


## V1审阅修订

保留资格V1六源和独审5b4d7daf2f6a04678f1e0629dd3bf0fb68122957770a1012aac777654c6f094e。V2只修beta负例的混淆约束和在途取证，入口报告schema标V2；核心V2、独立Decimal、样例/阈值、172/8/7/366/10计数及资源合同均不变。负例记录实际异常类型及实际trace增量，trace边界用实际尝试计数。没有导入候选、求根、前向/后向或训练。


## V2审阅修订

V2原六源/冻结保留。第10负例额外断言实际错误为bounded diagnostic trace exhausted、确实两次尝试、只存在首条forward/SUCCEEDED记录且第二次在记入新行前拒绝。第9负例额外断言实际错误为non-finite input gradient、恰有forward/SUCCEEDED和backward/FAILED两条记录；前向失败不能充当反向乘积溢出通过。判定及实际记录先保存再断言。这两项收紧仅明确已有负例的预定路径，不增加调用或改变任何数值容差，资格仍未执行。
