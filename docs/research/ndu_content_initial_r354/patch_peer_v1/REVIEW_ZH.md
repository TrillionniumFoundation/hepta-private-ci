# R354 三入口补丁与梯度记录：源码复核

## 结论与限制

在固定 source `c4bc3dbbb80138ba691ae3f018024cba18ca4dc9` 与 owner `b0d959db94229921f0c2f61c1ba891901df4a77d` 的当前菜单中，未发现三个原模型补丁截断初态图、改动默认 None 路径、改变 checkpoint 参数集合或更换 decoder/NDU 的确定阻断。此为作者静态复核，不是独立数值资格或实际梯度非零的证明。runtime import、模型、F/B、测试、H、普通 ref 均为0；两个冻结包原字不变。

必须保留两项边界。初态 W=0 时 state=1/2，故这条初态分支的 ∂state/∂content=0；唯一资格能检查的是内容相关的 ∂V/∂W、∂V/∂bias 非零，以及原 body/decoder 参数梯度。不能把零初始化等价输出称为已学到内容相关初态。text/video 只做功能等价，不 backward、不证明生成质量；image/speech 是真实固定训练输入上的重建目标，不是新留出质量或四模态同世界 law。

## 三份补丁、四个方法

| 原方法 | 增量 | 保持的行为 |
|---|---|---|
| HCSNImage.forward | keyword-only initial_state；非None传给原stem.state | None分支是原调用；形状拒绝、final两层state拼接、原decode及返回字段不变 |
| HCSNSpeech.forward | 同上，原masked64×64输入不变 | valid_mask、last-valid-frame gather、所有layer cache检查、原decoder原字；不读取padding后的最终state |
| PatchForecaster.forward | 非None向initialize传initial_state | 原4 context/4 horizon检查、4predict/3advance、tuple返回不变 |
| HCSNPatches.initialize | 非None传入原stem.state | 原events/patch顺序、neural.clone和last=context最后一帧原字；clone不是detach |

共有4个方法改动，3文件其它完整定义分别11/9/17件逐字保持。本复核把新增keyword-only参数和conditional expression的非默认分支从内存AST去除后，完整模块AST必须与原before一致；只处理文本，不import。完整before/after/patch随包。

原image/speech各22个checkpoint tensors，新initializer是另一对象，不注册到旧state_dict；video22/text19也不变。旧positional调用保持。MLPPatches没有获得非None初态功能：其旧默认调用不变，强传新state仍由原initialize签名拒绝。当前bridge限具体HCSN结构，不能泛化任意模型。

## 同一图与公共信息

记公开已观察x的summary为s(x)，初态eθ(x)=sigmoid(Ws(x)+b)，输出为D(B(x,eθ(x)))。image列均值、speech有效prefix逐位置均值、video原events均值都来自真实内容；没有ID/split/标签/未来video target。text是已经公开的64-token上下文直方图，不对整数token求导。若未来按逐位置teacher-forcing训练，不得把整段未来token当作每个历史已公开；当前只资格化完整已观察prompt的功能等价。

原_forward_blocks把两层state传入各block；flow_from_preact仅作同device/state-dtype的.to再进入原renewal_scan，没有detach或伪造替代tensor。initializer的reshape/slice是同图views。image用两层最终state，speech用实际last-valid-prefix，video初次state再沿原3次advance。没有复制body。

原image/speech terminal分别Y_j=-1/4-L_j与Y_j=-1/4-L_j/2；L为原decoder对实际内容的MSE（speech有效样本）。p_j=1/4，rate=0，Delta=1、rho=.02、lambda=.005、beta=.1，都是原profile，不能冒充新物理费用。设m=ΣpY、S=sqrt(1+Var(Y)/Delta)，原backward是

    dV/dY_j = p_j [1-beta(Y_j-m)/S] / [1+Delta*rho+Delta*lambda*tanh(V)].

该seed沿同次output/loss/Y/value的一次backward累加到W,b。该profile分母为正，但实际有限样本梯度可能抵消；非零必须由新运行检查。没有另取旧cotangent、用progress替换content，或重forward伪造tape。

## 记录覆盖（目前UNRUN）

| 字段 | 保存范围 | 限制 |
|---|---|---|
| prefix.observed/target/lengths | normalized原输入、detached target、valid lengths | admission没返回时只有attempt/原异常 |
| prefix.forward | summary、initial_state views、实际body/decoder output、stage | 是值/prefix，不是可重放autograd图 |
| losses/terminal/value/trace | 原MSE、4原子、同次NDU值、原F/B trace | prefix.complete只指forward返回；B失败由外层首错/计数/trace区分 |
| initial_gradients | image/speech的完整weight,bias grad/None；失败后收取已返回initializer部分grad | text/video未B的None不伪造成有效梯度 |
| model_gradients | 所有named parameters的实际grad/None，包括原inactive参数 | 构造没返回的内部局部对象不可恢复 |
| observed_gradient | 已返回leaf输入的.grad | W=0时新初态分支对raw贡献为0，原body仍可有梯度 |
| parameters_before/after及initializer_before/after | 实际F64参数副本、未更新检查 | 不是原F32 checkpoint原字；原字另由输入pin保留 |

非叶initial_state没有retain_grad，所以不声称保存每个中间节点cotangent/Jacobian。原NDU Trace保存残差和质量和等诊断，不是完整Y/logits/rate梯度证书。Tensor在科学完成/失败后才detach序列化，这不影响先前回传图。

retain_returned_models在finally收取已返回模型的partial grads；单项捕获失败仍处理其余返回对象，cleanup不覆盖科学首错。hooks在finally移除，预登记attempt与actual entry/return分开。若最后序列化/内存/IO失败，仅保证真实已写文件和supervisor流，不承诺完整内存prefix。owner不以prefix.complete单项接受科学。

## 真实接受与剩余接合

新成功必须同时有8/4 F与2 B、两份NDU F/B成功、image/speech新参数有限非零、原三组梯度、四模态零态等价、完整source/input前后身份和private archive。没有optimizer、actor更新、controller选择或费用重定价。旧registry/hash仍拒绝新source；生产采用需要Root另冻结source/profile/成本接合。原视频负结果保留，未增科学菜单。实际回来后只读核保存原件；本报告不预判其结果。
