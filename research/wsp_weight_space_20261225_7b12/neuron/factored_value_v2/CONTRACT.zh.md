# 冻结后继合同：真实全时域因式化价值电路

执行前v2修订：原v1在Sunfo正式NO_READY_ACCOUNT，0科学执行。新请求wsp25-7b12-factored33-full-horizon-v2改用fresh readiness后的Tomas；只将prior和断言移到initial调用计数之前。模型、12输入、η、数值算法和预算完全不变。原104项实现资格按不变源码继承，不重跑；另单独验证失败计数次序。

接续已完整收取的 alpha33 v2，不重复其平铺编译，不改其结果。尚未执行新价值求解或创建云计划。

## 科学域

复用同一原 E6、第一旧开发世界、原始 legal/due_request/successor、同一精确 row-normalized Checkpoint-word 核、同一 eta、gamma=1/4、alpha=.95、c=.01（终止调用计费）、精确累计 fee。deadline仍为tick6；从三个原根展开到剩余终点，分别为6、5、4次continuation。

静态读原图得到368个物理状态、396个旧fee-augmented节点、413条物理continuation边。三个根不缓存、不剪枝遍历全部合法动作时，每个belief最多访问480、204、61个树节点。预检只逆向计数，不计算任何模型值。

固定每根四个belief：33维单纯形第0顶点、第32顶点、均匀分布、v2同reference历史belief，共12项。选择不依赖新值。比较所有合法动作，不只检查被选动作。有限资格不等同全177质量；已曝光的独立256和外部fresh512都不用于拟合或新确认。

## 编译与独立算法

保留正齐次电路 F_z(q)=max{q·g_terminal, −c sum(q)+sum_y F_child(q K_y)}。节点绑定world/public、物理状态、完整可观察控制字段、精确累计fee、剩余时域和eta。参数是固定K、终止系数和控制连线，没有平铺alpha笛卡尔积，不拟合到12个输入。

主算法传播非归一化q；零质量分支返回0。缓存键同时含节点、截断深度和精确q，不只按物理状态缓存。每个保留/返回Fraction检查65536位上限。另用v2已冻结normalized Bayes递归，对相同固定核与原始分支映射独立归一化并计算全时域动作值；不称为独立重建环境。

每个根四个belief也运行新因式化算法的两步截断，逐动作核canonical Fraction SHA和Q48端点与v2已保存参考。不重跑平铺alpha编译；新算法回归前向单独计数。

全时域比较全部合法动作精确值，两种算法采用原最低动作索引的严格>规则。差异、缺片或预算耗尽使completed=false，保留已完成项，不减少belief数来取得成功。

## 工件与资源

输出所有可达fee/control节点、联合核和终止系数的Q48外向端点并逐项验证精确包含；保留确定顺序精确参数流SHA与位宽。不按12个belief剪枝。private参数只保留授权目录，公开源码、协议、pins、聚合。

传播后的q区间可能宽于一个Q48单位，不静默复用现有width<=1的root-dot HIA合同；全电路需要另冻宽度/幅值/调用预算。现有两步native工作不被改写。

优先Colab sunfo新唯一请求，不触碰其他unknown runtime。具体完整源码/输入/v2参考在plan前封存。采用既有private CPU600 profile，内部CPUsoft500/hard520、wall540、单文件<4MiB、总<64MiB、原有依赖白名单，无安装/配额修改。

分别记录编译、主算法、Bayes、回归的CPU/访问/矩阵乘/点积/缓存命中/零分支；原Actor/新世界/梯度0。失败保存intent、未知区间、已完成项。只有明确环境失败且0科学执行可按同源码本地fallback；科学预算耗尽不自动重试或换输入。

全177根PMF、旧law与新reference误差桥、三硬预算、信息匹配训练架构比较及新独立确认，仍需分别冻结执行。


补充冻结界：primitive scalar≤58,015，参数文件≤928,256B，control节点≤512，emission组≤24，Fraction≤65,536bits；5科学工件各≤4MiB、总≤20MiB，加2份官方attestation≤128KiB，总<64MiB。每个root输入只测原四belief；零质量3次。最大factored query dispatch12,000。8个合成belief的实现资格已执行，真实12项尚未执行。
