# 两个完整 C_K 后缀的16行原 Actor H捕获与2288行版本

## 唯一目标与已冻结选择

只获取已确定的16行H49，建立新2288行约束输入。旧2272行NPZ、身份表、不可行证明及回执全部保留。没有权重修改、优化器、训练、价值DP、Boolean DP、新世界或随机数调用。

旧2272输入包含1387个design161保护状态和885个已曝光fresh128状态。先前两个世界采用根终止的充分性快捷证明，只有根H已采集。已完成的独立完整C_K计算复用了原BP4-first、否则最小action ID规则，得到更完整的后缀；本次不重新选动作。

| 世界 | 原根标签→新根标签 | 复用原H | 新捕获state ID |
| --- | --- | --- | --- |
| iid_17 | SUBMIT_0(4)→WAIT(1) | root0，combined1599 | 4,17,43,101,205,250,251,369 |
| iid_60 | SUBMIT_1(5)→WAIT(1) | root0，combined2043 | 4,18,62,138,282,581,582,583 |

各9行switching-support闭包已经保存；这两个实际图的两law正支持相同。价值保证仍分别针对原independent/learned固定law，不推导切换law的收益。完整C_K结果、Boolean及saved envelope witness随封套冻结，不重算图DP/价值。其它287个世界的预先目标通过旧输入与原策略证据继承。

旧99正乘子支持中的row3980/combined1599要求SUBMIT_0胜过WAIT；row5117/combined2043要求SUBMIT_1胜过WAIT。两根改WAIT后，原比较不属于新标签合同，因此同一旧证书不能直接应用。它不证明新2288可行，也不排除另一证书。

## 字节身份与原件恢复

旧31H完整证据从明确Library v0恢复，外ZIP 1,140,323字节、SHA256 `99b399d7a3e7c10dced7267bc31a391d210aec3e4027d81d43840645449bc3b5`，内ZIP全部42内容逐字验证。执行读取desktop原件，逐size/SHA及inode/mtime/ctime稳定核对，不重生成旧世界/H/策略。

旧NPZ 927,081字节、SHA256 `03556e8d51d5df67fa319f4bd8ecfd14ce6985ecac2dbe6e1ddf4ca0431eb41a`。两根H与原854捕获文件、旧2272位置交叉逐字验证。旧身份表不忽略额外provenance：重建最初2241的四键/六键身份，保留既有三根FORCED_WAIT_V3来源，再按原31 append plan重建后31行，要求全表相等。

两原TAR、INPUTS、FULL_FORWARD与master353完整哈希绑定；新2K六个output、protocol、receipt、policy和Boolean原件一并冻结。其receipt无RESULT SHA字段，因此由output manifest绑定RESULT，另查终态/protocol，不假造字段。协议中的9个原2K输入角色同时绑定旧2272身份和这两原graph/shortcut policy。

## 真正的Actor算术路径

使用原desktop venv `/tmp/wsp2a7-matched161-environment-v1/venv/bin/python`，以`-I -B`执行。原BP4全文件SHA256为 `1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134`；joint_deploy/joint_task/legacy_task、Actor AST、物理模板、numeric profile均按原完整字节绑定。

8个已审helper逐字复用。新worker仅改输入版本和两根C_K schema解码，原actor.predict数学及被动tanh观察方式不变。Observer返回原tanh对象；每新行一次完整BP4 Actor得到H48，补精确+1为H49，没有第二次body/head。

每行q、belief、logit、mass、bank逐F64字对历史FULL_FORWARD，共80字段比对；真实q按原mask首个最大值规则与保存BP4动作再核16次。任意bit差异拒绝，无容差或替代平台。两根不前向，另做10次保存字段交叉比对和2次保存动作核对。

原profile在捕获前、完成后和合并后检查，实际helper import origin/source pin一致。SciPy expm仅导入以加载原BLAS image，不调用。保留affinity0..47，不称单核；BLAS/OpenMP环境线程1，FP rounding沿原检查。

## 合并与诊断顺序

先保存每世界8行捕获、FRESH16和H16_CAPTURE_FROZEN。新COMBINED2288前2272行除desired_actions[1599]及[2043]改1外，各数组dtype/shape/原字/顺序不变。两根source_policy由SQ改COMPLETE_CK_V1；其它旧身份（含旧三根和31 appended）不改。追加顺序固定iid_17升序8行、iid_60升序8行，位置2272..2287；reference_head及old1387_target_position原字不变。

新输入与身份在任何alias分析前原子冻结。相同H49原F64字+6mask字节+固定q[0,4,5]原F64字但标签不同，是共享头必要障碍；无冲突不证明线性/范数/舍入/根目标可行。alias出现矛盾也保留真实捕获，不改标签。

原2272保存score的argmax仅用于计数标签与BP4差异，是已保存数据分类，不记新Actor/head或策略选点。

## 预算与失败

唯一create-only execution root，固定source ZIP/protocol/launcher SHA和完整argv。ZIP≤262144字节/32成员，启动前必须完整source readback。同一进程hard CPU(30,30)秒、AS512MiB、单输出2MiB、合计8MiB，desktop /tmp至少16MiB空闲。Python SIGALRM共享60秒deadline从launcher入口计时，不宣称恰60秒内核不可中断kill或PDEATHSIG。

完整成功需要16 Actor/16 head/16被动tanh，0 optimizer/backward/valueDP/BooleanDP/support propagation/native/weight write/world/entropy。准备期保存数据解码与索引哈希CPU/wall单列。空间门拒绝不等于science已运行；claim成立后失败/未知只按原身份对账，不换key自动重跑。保留所有失败和completed lower-bound counts。

当前仅供root审阅，未执行新捕获。成功只证明原模型H和新版本标签输入已建立；Q147或joint Q+B实现性需独立问题和协议。
