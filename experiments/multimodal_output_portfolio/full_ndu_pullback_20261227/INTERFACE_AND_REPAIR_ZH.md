# 接口、可执行部分与下一次实际修复边界

## 当前交付

这是独立源码/证明与待运行纯资格包。现已实现 experiment.py、run_once.py 和固定 PROTOCOL.json；尚未执行或导入候选，根代理统一决定实际启动。它不是完整向量训练执行profile，也没有模型启动器。旧 recovery_source_v2r2、训练器、价格、B2/N7、原严格模块均保持原字。

|文件|实际实现|明确未完成|
|---|---|---|
|rational_intervals.py|Fraction与Interval基本运算，32768位门，非点区间192bit向外舍入，显式typed JSON投影|外部持久存储|
|strict_pullback.py|原严格C0的有序child区间前向、9输入反向；raw/normalized CE、真实weight CE、logsoftmax和显式Jacobian链|完整IEEE执行图外包|
|finite_graph.py|有限DAG前向及逆拓扑共享cotangent汇总；context显式CE；费用显式节点|自动建完整神经图、硬max/codec|
|terminal_contracts.py|固定anchor affine终端、固定hard常数的不同类型合同|硬质量的可微替代证明|
|mm4_live_reverse.py|新的当前MM4 N2 live scalar+完整vector接线；复用原局部PB，8新factor/8reverse|执行封口、实际整链资格、优化器、原硬生成梯度|
|encoder_port.py|固定mask平均池化+活跃norm分支的有理区间PB及新模型backward需求|Torch/model加载、foundation参数VJP|
|mm4_training_port.py|把新live全链VJP映射到原11块proposal接口，保全34块梯度，旧23块固定|独立完整Direct新训练profile、实际向量资格|
|qualification_design.py|10组有限纯资格输入与完整nested DAG fixture|实际执行；没有声称通过|
|experiment.py、run_once.py|create-only纯资格、固定89请求/80返回/9拒绝、完整前缀与归档门|尚未实际运行；不导入向量或模型模块|

两个 dependencies 文件逐字复制原 strict C0/CE。它们的旧前向资格不会追认新VJP或新vector adapter。

## 1. 纯标量 API

用 source 作为 Python import 根；dependencies 中保留两份原源。调用方提供 retain(label,value)，每个实际primitive请求/返回先交给它，之后才进行下一步。最外层必须另有create-only原件、失败前缀、总字节/时间/地址空间限制和完整归档；这里的回调不是假的durable ACK。

c0_forward 输入：

- raw weights二元组、increments二元组、coefficients(rho,kappa,A)三元组，全部精确Fraction。
- children两点或两个Interval；固定comparison_box包含0。
- 共同正性门与原exp域均必须通过。

返回 roots、Z、tanh、risk、全部原严格角点返回。c0_pullback只对9个原始连续输入给区间cotangent；费用通过单独subtract_fee或CE的fee字段返回，避免再扣一次。

CE 支持1..5条动作/上下文。logs中None是真零支持；有限值为Fraction或Interval。raw/normalized必须显式选。没有“缺context log便补-ln2”的默认路径。logsoftmax的prior必须来自同一logits映射；真实weight CE则先用原严格log包住log(w)再链除w。

finite_graph的命名输入可以共享。所有节点有唯一id、已存在child、固定op。节点只有一次reverse；每条使用边都先汇总。纯controlled_CE的logits是当前输入，不假装等于真实action values。

## 2. MM4 新 live 接线

### 2.1 必须由未来独立profile准入的东西

实际source身份、完整base/actuator/critic owner、kernel原字、两行packet/embedding、全physical/output tapes、固定支持、真实fee、terminal定义及anchor、来源/暴露/normal/归档必须全部绑定。不能把一个手写passed字典当准入。

旧 evaluate_row 把StateStep局限在local live_steps；保存的native_record是公共投影。新模块从实际已准入的当前tapes新做8个native前向，保持真实私有factor到reverse结束。它没有重封旧Tree，也不从旧handle恢复factor。

terminal_provider接收(row_index,key,actual_frame)，返回：

- kind 为 retained_hard_constant、fixed_affine_terminal 或 declared_smooth_terminal。
- output_identity、terminal_definition_identity、精确Fraction value。
- hard_gradient=false。
- 连续terminal有4个完整output_gradient数组；固定hard常数为None。

同一terminal定义在所有FD/候选保持不变。value与gradient必须是这个定义的匹配前向/反向；声明kind本身不能证明匹配。候选返回先保全，随后按shape/type/source检查。

### 2.2 前向与反向

forward返回本进程私有LiveTape，公开保全只含普通primal、精确费用、policy/context原字和原native投影。LiveTape本身不作为可恢复跨进程句柄。pullback要求同一fresh live session，每个LiveTape至多一次；中途失败后不重试。

公共输出包括34参数块结构、两行完整root state/feature/embedding bars、missing/budget/clock/stencil的ambient诊断、原位置fee bars、系数bars诊断。新包装在current native StatePullback上只保全字段投影，不把adapter/module/process塞进typed图。

当fixed硬常数模式下生成输出梯度为0，仍有非零routing/系数/event及其root-state/input链；这是固定收益问题，不是生成器质量学习成功。

### 2.3 静态调用预算草案

以下是该模块一次N2前向+反向的明确角色数，不是已经执行的总系统调用数：

|角色|次数|
|---|---:|
|terminal provider返回|18|
|fresh native LINEARIZE|8|
|fresh native VJP|8|
|action CE / context CE|2 / 1|
|critic PB / event kernel PB|2 / 8|
|paid actuator PB / common root actuator PB|16 / 8|
|paid readout PB（嵌在actuator）/root readout PB|16 / 2|
|16-tick physical PB|16|
|original root head PB|2|
|initial PB / input PB|2 / 2|
|foundation encoder PB /新codec/新目标读取|0 / 0 / 0|

native start/HELLO/QUIT、client scalar请求/返回、owner validate/seal、完整typed保全和持久IO必须在新outer逐项计数；不能把此表当全部操作总账。旧native进程也不能复用。条件源只固定单一h1 driver；duration bar=0不表示16个物理tick、CPU或GPU时钟的梯度为0。

### 2.4 缓存失效与Direct

任一base/actuator/critic/kernel输入字改变均要使相关前向tape失效；新owner不能用旧factor或假造seal。固定原实际physics tape上可先核一次反向，但检验参数FD要按同一terminal定义重新forward相应原图；不得沿用不再一致的物理状态。

同容量Direct应保留独立owner和独立训练目标：使用同一terminal定义、原root features/同modal模块，按真实static费用形成其context CE，再走root chain。它没有动态state/native风险边，不能给它计入未发生的动态成本。新包未假装已经实现该Direct的完整执行profile；纯DAG与root reverse片可复用，最终与原Direct输出/源域需新绑定。

## 3. 独立资格草案

QUALIFICATION_PROPOSAL.json与qualification_design.py给出固定10语义组。核心校核不是重写一份相同VJP：

- 常数child的精确有理根和全部9条导数；
- A=0线性逆的非unit raw law，幅度方向不能被错误归零；
- 9个独立坐标各两个中心FD步长，保留每次前向区间再比；
- raw-weight与increment同参数的两边链；
- raw/normalized common-log shift、支持外零、softmax common-logit null方向；
- 嵌套C0/CE、共享leaf、fee位置的真实DAG；
- 有符号seed线性、mean-pool/norm解析投影、明确拒绝。

pure harness已连同完整源码、资源与全部固定请求封入本包；本包没有运行cases()、nested_fixture()或任何候选函数。唯一启动入口及资源条件见PROTOCOL.json与RESOURCE_AND_PORTABILITY_ZH.md。纯十组不可替代vector整链资格。

独立vector资格建议只做一次事前固定continuous-terminal的fresh baseline VJP，加必要的±h/±h2同目标重前向。方向分组应分别覆盖generator/head、body/drive/initial/readout、critic、embedding，不能靠一个可抵消joint方向认证每块。所有端点严格保原参数盒/初值mode/固定支持；mix端点方向只能合法单侧或固定为0。具体方向字与工作/保全预算在下一profile封口，不由本稿臆造实际owner值。

## 4. 哪些现在可以实现，哪些仍需新的实际作业

可直接进入source审查的是全输入实数VJP、递归scalar composition、当前vector接线以及source上的结构性零。父代理可以先批准纯资格，然后批准一个不含encoder/codec/targets的新向量闭环；两者必须独立保全。

当前不能称完成的有：

- 原硬codec/target quality的端到端可微训练；
- inference_mode旧encoder到foundation参数的autograd恢复；
- 向量训练的新正常process、完整typed durability、全source-after/失败归档；本包纯资格的这些包装已实现但未执行；
- 支持/停止/掩码/预算离散边界的可导性；
- 参数空间全域梯度误差或无条件更新收益；
- 动态菜单能够超过强static的结构保证。

根已报告严格C0实际34返回/1预期拒绝通过；最大保存点误差很小。这是原实数C0/保存字差的证据，不能用来宣布本包新pullback已通过。当前重点是把真实目标链和终端定义接对，而非再重放已通过的C0前向。
