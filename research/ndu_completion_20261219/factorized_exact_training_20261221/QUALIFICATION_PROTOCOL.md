# 共享完整图资格合同（源码候选）

只做静态源审阅和AST。该协议不是执行授权；全部七源、固定15辅助源、原model、七输入和运行时须先绑定、预发布并回读。旧三种采样训练及其结果不修改。

## 固定范围

三种子1103/2207/3301，原训练前两行ID1059/205。每seed分别构造原密集tree、冻结complete及共享图的三个独立模型；18参数值及固定buffer相同，参数存储与live图互不共享。更新数0，不生成任何token或actor抽样路径；有限差分方向使用另行声明的NumPy Rademacher RNG。

shared_identity在科学导入前验证自己的完整freeze、固定helper freeze 02a1b7ce…及其15成员、原model a03e34fd…、全部七输入。ROG固定Python3.14.4与二进制SHA52e0a13e…，运行时NumPy2.3.5/Torch2.14.0+cpu、线程2/1由原助手核验。科学模块实际路径逐项核对，前后输入/源/解释器身份不变。无validation/test/external读取。

密集参照直接调用原model.tree、一次action_probabilities、terminal_mass和flat_rewards；greedy首argmax从实际actor概率构造，避免重复actor矩阵乘。dense generator Linear通过仅本实例的临时观察器记录，finally精确恢复原linear属性；actor三次矩阵乘根据固定方法的一次真实返回记录，失败时只保留attempt，不把未返回运算计作完成。

完整320历史、120actor分布、合法mask、质量、utility、期望MAC、路线概率、H/greedy H/TV/L及支持均比较共享图与两种参照。新返回的实际token概率用于与密集树对照及端点排序检查；不从浮点mass相除猜测候选排序。canonical helper仍保持原字节。

## 导数与计数

Jπ、H、L三个目标的全部18参数张量分别求导；三个图完成全部backward后才开始任何copy_扰动。共享图对照两参照：3seed×3目标×18张量×2参照=324张量比较。数学为零的值允许存在；本固定图的总目标必须连接全18参数，不用零填充掩盖断图。

仅对共享图做中心差分：方向seed+1300000，18张量×两步长1e−5/3e−6×两侧=72个batch forward/seed；每点同时返回Jπ和L，72个标量比较/seed。总计216个扰动forward及216个标量比较。所有差分端点核实际p0/pt/pit全排序、120actor argmax与锚点相同；这不是整个区间不跨分支的证明。最终finally恢复全部参数，前后逐字节相同，不再反传旧图。

容差保持旧资格：概率/目标2e−10，奖励2e−12，mass归一化2e−13；梯度atol2e−9/rtol2e−8；差分atol5e−9/rtol2e−5。softmax与exp(log_softmax)只按数值容差比较，不宣称逐位一致。合法零概率、非有限和下溢失败，不floor或删叶。

9个anchor forward与216个扰动forward分开记录：密集646432、冻结complete202912、共享153632 MAC/输入，每个batch为2输入。合计返回forward MAC固定72,386,880。backward MAC保持未知；方向构造、哈希、保存和激活不在Linear MAC内。不由此宣称墙钟或训练质量改进。

## 失败与外层

首次失败停止后续seed，保存已完成值/梯度/方向、具体失败检查、参数身份与可得Work/partial数据。差分任何路径finally恢复；恢复失败亦为整体失败。Checks写入失败不会被当成功。内部RESULT需要独立owned外层的真实Popen.wait、完整输出manifest、源/输入前后相等才能成为资格结果。

科学等待窗口900秒；外层需要另行审阅和授权，不能把该值称为包含全部I/O的绝对上限。本稿不启动资格、训练或开发评估，不新增训练臂，不按开发数据挑checkpoint。新共享训练须在资格真实退出后单独批准。
