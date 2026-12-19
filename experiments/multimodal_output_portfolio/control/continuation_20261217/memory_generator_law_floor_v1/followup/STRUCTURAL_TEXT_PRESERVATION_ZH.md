# 单步 memory 训练：保留文本饱和约束的后继候选边界

这是未来候选构造的静态建议，不修改当前已冻结的14-block单步、32底线或CE验收；没有生成或执行任何新权重。
依据：实际 M fc39ac08d7fadf8fcb9d11e5c3ab8cb710e2ca7c、memory T ae8ae423f7811f6b896e9da2039fe07a426b9b0f、协议57144c88db846b1fc1b88b9adf3b9eea3acf04af。
已复读 JOINT_MODEL_POLICY 6925356adbc596d4a3f064b65b810f79d42e5338 §2–4/6 与 LOCAL_POLICY c268834fd0ff8c61260dbb7e1b2330cbf3486b06 §2–3。其完整新law比较已有理论覆盖，不另造一个“soft下降保证实际提高”的结论。

## 具体风险与当前门的作用

当前 soft_partition 对同一创新 sigma=-1,+1各1/2作完整枚举，root创新0，没使用Monte Carlo梯度；这和实际树的chance权重一致。仍存在三个不同对象：token soft CE与decoded edit-distance；soft feedback与真实序列化反馈；连续softmax与正count/16策略。因而memory路由验证通过只补一处输入状态，不把soft loss下降或grad norm换成实际CE证书。当前single-step协议用完整fresh law及32有理floor复核，已经能阻止这种误认；失败只能HOLD，不能由负结果反推全参数无可行改进。

## 一个可实现且不需要假定margin的充分不变子空间

未来独立版本可预先冻结 adapter_w、adapter_b、head0_w、head0_b 四块以及既有policy两块，只对 flow1/flow2 的四块和 head1/2/3 的六块构造一次候选。原14个generator词为827008；冻结adapter的12304词与text head的279616词，剩10块535088词。固定输入embedding/mask和memory route，不改任何字节目标或输出缓存。

命题：在精确算术的既定模型下，这个子空间保持每context初态c及所有text head(c,sigma)不变。sigma仍只取0,-1,+1；当前H2的每个text occurrence只依赖c和同head0。故各canonical occurrence的text输出不随新h/flow/policy counts改变。对于当前H2且原所有text输出正确的八训练树，新候选每个canonical叶text仍为1，任何合法新count law的条件text均值都为1。

证明直接由initial仅读固定adapter/input、text head仅读固定c/head0/innovation以及固定codec得到。改变flow或非文本head可以改变h、非文本feedback、policy概率和counts；这些变化不进入memory text的head参数。没有说这些其它路径或费用不变。也没有由该命题推出非文本32行、CE、dev或长程动态text最优。

实际F32应使用后验字节条件，而非把精确算术命题当backend认证：四冻结块原字相等；fresh c的16词相等；全部text full-head/decoded raw与baseline逐发生相等；再重建完整候选law并核原32floor与CEstrict。若这些原字条件失败，拒绝不变性主张。无需授予未认证uniform E，也不复用已存payload作为实际输出。

## 最小接线与验收

当前propose(generator_only=True)明确要求14块requires_grad，不能只把四块False而宣称旧API仍适用。未来版本须显式新增固定active-parameter清单，按这10块定义梯度与范数/step，守固定policy和四冻结块，并以新源码/算法身份预冻；不能静默改变本轮14-block流程或把修复前后半径混同。文本repair若保留必须另说明目的及最终修改域，不能让它偷偷更新被冻结head0。

新门不变：候选自己的完整实际law计算CE与32条件均值；当前accepted baseline逐字绑定；所有FAIL保概率；freshbaseline与floor相等；判后dev。此子空间仅使当前饱和text约束具有可检验的不变结构，不保证剩余约束或strict CE可行。无需增加一次实际候选、重跑920或使用dev选超参数；是否实现应在本轮结果后单独冻结版本与资源。

这补的是候选构造的可控性，不是新的全局最优定理。若本轮14块已能实际通过，不能据这份静态建议倒写成必须改算法。
