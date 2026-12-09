# 真实 positive-RR 神经接线独立审查

审查者 `/root/ndu_theory`，2026-12-09。只读当前首版完整科学接口与其复制依赖；没有修改候选，没有运行神经路径、autograd或optimizer。记录在seal之外。

## 结论

未见阻止按原固定人口封存并进行资格执行的科学公式或接线错误。结论覆盖注册L4 positive profile及理想total/IID混合生成law的有限capped目标J_L；不证明v5全域total性、真实总体梯度等于人口W梯度、数值导数误差统一有界或训练收益。

## 审查版本

| 文件 | SHA-256 |
|---|---|
| geometry.py | afa9bde5e0f513542a721cade1571e9efdc782eb2fb3ae29ce50f7167dccc290 |
| plan.py | e682aab3aa4975557462e8a994b5f438d953d4e85feac2550b841c65af9e61c6 |
| rr_tree.py | d834e601c697208a08fedd34565b5a206e4e0bd5f83d155289c0085008a5318e |
| objective.py | c79ab68d816eb485092878e65e61e0c36ea9975b31ee8021cf1c1a24ad21c54e |
| gradients.py | ec13f1f63c6683b37db367375247452aff1d1df7c5ce9ab99e74f44c4a8760e3 |
| values.py | 4628dbc87057c584e9d8fa843acf11ef10cec5da595f25dede07fed208e92dae |
| case_runner.py | 22f8cf80194b58195bd7b2fd722e04383aa6b9dc202b3927ef753459affd835d |
| parity.py | aed0d3219295ea92dd7b55dc0d35fe183c0e52699de09378556453a2db535bc5 |
| qualify.py | 187792ab4b8380bd1fc4ea47a97ca9a51be1455b195bc16171dff23a05fa77e6 |
| components.py | 819c789cb0dcaf48857e8a6ebe7d54ebf9c8f240853acb99df5a3f2a58834457 |
| PROTOCOL.json | 769d8335153660c9e6864441a0d4f704bda11abf3cf950909648e4faf414442c |
| COPIED_SOURCE.json | f357ad861865aa1e64128c6af90ab984c8c31ca5520e6eb303ba8c6dbe45aa63 |

另读取原字节的frozen/live_tree_origin.py，确认实际复用的clone/measured/deliver无需旧branching字段；旧build虽包含该字段，但RRTree明确覆盖入口。实际parent kernel文件SHA为3253bd2cb09ac1b8493414eeb03e0e4e9e634fcaf111b133d93e1c0978ac3cd2，其pair_record默认modalities确为全部四模态。

## 几何、完整状态与真实计数

auxiliary概率使用Fraction，owned random.Random(seed)的randrange(denominator)<numerator，保留整数draw、分母/分子及前后RNG状态。它没有把有理几何概率换成浮点阈值。完整shape在任何encoder/core之前抽取并写入；纯组件只查看强制一分枝/全五分枝controls，没有预读primary shape。

独立性仍是注册PRNG假设，不由地址hash或无碰撞本身证明。辅助stream与core/emission名称域分开，参数、输出、私有target不参与shape决策。强制controls明确不计科学随机抽样。

RRTree从完整live父状态clone执行每条实际edge，clone使用tensor.clone而非detach，保留所有父状态导数。每条真实core只登记一次聚合事件H score；terminal再各登记text和raw-media。因子数量按实际shape产生，不套固定128叶/424因子。每层和整根均核父状态未被后代修改。共享确定encoder图不破坏条件于固定根状态的root独立性。

计数按全部预抽shape计算，随后与真实attempt/returned核对。52cases、196candidate roots、3原路径references、55encodes、147完整梯度向量的构成正确：3无梯度parity cases、1最大几何control与48primary cases各3向量。输出/core/media/credits按实际shape，不按数学期望或最大值冒充实测。

## 原目标、分数与全product Gaussian CV

每个叶先计算完整Q的E[1/(1+k_native_joint)]，再沿固定shape应用正RR product；没有把inverse移到Q期望之外。native文本是真实采样值，媒体为实际codec交付结果。

每root独立构造完整F、合法whole-subtree baseline及全product proxy，再对四roots的surrogate求均值。这样每个unique score使用所属root的系数，避免把无关roots的大常数引入该因子。baseline把整受影响subtree替换成注册样本包络中点，排除自身H/endpoint与后代。它允许使用独立预抽shape。

Gaussian CV仅在raw-media部分形成(F−C)score，并加Dtransport C−Dfixed C；core-H/text保持真实F及合法baseline。C由同raw媒介与实际sampled text组成，并经过相同整树乘积；fixed/transported前向值逐位核对。辅助coin与独立base Gaussian没有重复score。

文本直接偏导应为所属root的(F−baseline)/root_count乘(one_hot−prob)，raw为所属F/root_count。PRIMARY除4，MAXIMUM单root除1，源码对应正确。三估计器真实autograd同时请求全部55块/589968参数及全部实际terminal logits，检查None/nonfinite及解析文本偏导；centered与CV直接文本偏导相同。case原生primal数值门只核当前值误差≤1e−12，不能扩成全域梯度数值证书。

## target时点、controls与值证书

每个case所有实际输出先交付，才读取full Q。PRIMARY guard的四条路径分别取四独立roots的child-0链；MAXIMUM guard取单树四不同首层分枝的(i,0,0)路径；PARITY不读取target。两组guard均有其所需独立完整路径。

原路径parity逐张量树核encoder、三core packet、STOP、decoder、raw emission、text probabilities、RNG、全部decoded observation和交付receipt；它是本backend的新实际对照，不冒称此前fixed-tree资格已经成功。

只有PRIMARY进入moments及人口值区间。每mask16个case向量用于三对paired variance描述；64个完整独立RR roots用于单次Hoeffding值界。controls、旧结果、同root子树不会混入。代码在汇总前再次核对PRIMARY case IDs与完整数量。

Hoeffding使用root样本范围[8/19,16/19]、每input alpha1/60，总三输入family1/20；按有理log上界/sqrt上界计算半径。根区间端点先平均，J上端只加Bcap，再交人口W先验[16/35,16/19]并反向取倒数。没有旧f0层、deep-Jensen B1或事后EB择界。

该值证书覆盖population W的值；梯度仍对应capped J_L。完整执行成功、值CI较窄或某个CV方差较小，均不能单独推出无偏人口梯度、梯度数值误差统一界或优化收益。源已保留这些限定。

## 审查状态

当前科学源码无阻断。可在完成README、最终registration及source manifest之后按原人口执行。若表中源改变，本记录仅覆盖列出的版本；实质差异需补审。零神经/零更新是本次独审的实际计数，不是即将执行的真实资格计数。

## 封前无科学变化修订补记

已只读核对后续两处修订：objective.py仅对expected因子对应的subtree地址取set并排序，避免同一terminal地址因text/media/core多个因子而重复重算同一个baseline。每个地址最终对应的公式、值、信息集及gradient均不变。components.py仅把未证明的higher-noise措辞改为different-noise，不改变组件算式或seed。新版SHA如下：

| 文件 | 补审SHA-256 |
|---|---|
| objective.py | 226547bc0ce8dc608828ad5da7fafb3ca5b9129f1ae1b0803abc26a72cabfcef |
| components.py | f7cdeb7ad5b99d9f8044c72844ec0fc520eb3c6b9b836797b16e14c3a388b760 |

这两处不构成新科学阻断，其余审查范围及前提不变。
