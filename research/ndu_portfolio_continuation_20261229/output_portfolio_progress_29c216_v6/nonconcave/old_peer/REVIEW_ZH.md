# 非凹全局分配核心独立 peer

结论：HOLD_PENDING_SAVED_INTERFACE_FIXES。唯一冻结 MF：a07c38a769c082253a9e8908de84382868dc58723995a6bafa2b357136ef7d9e。

完整6件33,078 B、两active共18,776 B均全文读并保留原字；仅AST/字节元数据检查，0数学或项目函数、0 H/Git。原源码未改。

## 两项必修

NG-B01：verify_global_saved.py:66 用普通 dict == 连接 row.spec 与 expected_spec。四固定例的保存 max_splits 整数2048改为JSON 2048.0仍相等，后续只用已核 expected_spec。须完整递归类型相等。同组输入域应一致：producer map接受字符串r="0000"为4标量，而reader要求list；reader原输入缺producer的64-bit及id类型/长度门。四冻结输入本身合法，问题不是已发生数学失败。

NG-B02：producer:139–144顺序为COMPLETE→SPLIT_CAP→DEADLINE；reader:166–167在gap大时无条件接受HOLD_DEADLINE，连splits已达帽也接受。纸面反例取第二例参数、API允许的max_splits=0：顶点下界1/2，中心值1/8加最大切平面3/4得上界7/8，gap3/8。producer必为CAP；仅换DEADLINE仍过旧reader。须先核相同优先级。记录无producer时钟触发证据，reader自己的deadline不能替代；真实时钟归因交外层或明确未核。区间本身不因此失效。此反例未运行、不改原固定输入。

## 数学核对

对称R的逐对交叉项界给xᵀRx≥−κ||x||²；风险Hessian括号沿z和垂直方向因子为1/s³、1/s，故原F Hessian≤κI。线段积分给Taylor上界，未改目标。共同tau方向项−min(tL·uᵀd,tU·uᵀd)正确；先对真实梯度的凸二次上式取顶点最大，再包围各项，得完整cell上界。reader独立二重和及max形式一致。

Q96根由floor(Q√x)构造，reader仅核格点、端点平方、相邻/退化等号；x≥1避免除零。beta0值/梯度精确，但源码仍构根并计数。中点两孩子覆盖由重心系数改写成立；pending split不能取得正常final。长边l>.9D0时新边平方<319D0²/400<.81D0²，保留端点距离≤D0/2；不增长边、每次删至少一条，四顶点至多六条，所以每≤6层直径缩至.9倍。剪枝U≤最佳可行下界及活动leaf覆盖推出全局gap；所有平局顺序完整核定。

用||z||/sL≤sU/sL≤2和四维||d||1≤2||d||2得式11–12。先选足够bits且无资源帽时，gap大所选节点必浅于有限精度深度，浅层二叉节点有限，收敛论证成立。固定Q96/2048并非达到精度保证。一般K仅条件顶点覆盖；代码仅Delta4。三个解析参照1/2、9/16、17/8−sqrt(5)核同。第四例t导数1/2−1/sqrt(1+t)<0，不把R非正定混称F必非凹。

## 有界执行范围

每例S≤2048：point/根≤5+2S=4101，cell≤1+2S=4097，split_start/finish各2048，prune≤S+1=2049，含input/final记录≤9+7S=14345。四例记录≤57380。API4096的界28681低于reader32780帽。这是对象数，不是位复杂度或工时/字节保证。

6件没有外部runner、全输出字节帽或已执行负例。下一载体须核完整流/内存/字节/工时和源身份。正文“任何帽返回HOLD”需限定：只有完整refinement边界的split/time返回正常HOLD；位宽拒绝、emit失败、中途终止只保前缀，不能当完整证书。原solve docstring已承认异常边界。

修两项接口后可再审有限runner；不需改变原数学、四例、epsilon或分割帽。原a07c保留，无实际资格。
