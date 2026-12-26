# Optional-query full400：首次固定资格通过，当前合成 gate 仍逊于 stop19

本轮按完整冻结 [ba1e0b5b843bdb7927d05097bd46d0fd46ab06b7](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ba1e0b5b843bdb7927d05097bd46d0fd46ab06b7/experiments/multimodal_output_portfolio/optional_query_full400_20261225) 执行了一次资格，进程及完整传输均返回0。29个新完整图、1个独立 static parent 前缀、28个双目标中央差分、84条坏梯度对既存差分的见证、18项前计算拒绝全部通过。没有训练、旧 fit/selection/evaluation 读取、旧37图资格重放或原生/HIA调用。

该结果闭合了有限接口中的可选停止、付费 gate 与完整反向接线；没有证明 gate 的模型净收益。在这两个事先固定的合成 context 上，未训练 gate 的外部 CE 比独立 stop19 **低0.004292060842947754**，NDU **低0.02576126184520844**。负比较保留，没有改参数、价格、阈值或再次运行。

## 1. 实际执行了什么

三个完整400存储坐标状态来自同一真实 HCSNQ001：一次 encoder/ResetDeposit，parent16，以及两个各16 tick的查询 child。stop 的42维 head 使用同一个 parent；gate只读取8个归一化边界、encoded5及公开 clock/进入决策时余额。目标值与 realized target 不进入生成器/gate。

前向完整图实际调用一次 gate、一个通道和三个 head，共享 parent。因此其抽象反事实工作是57/context。每条声明的在线动作路径分别为 gate-stop20 或 gate-query37；本轮没有执行抽样 lazy 推理，也没有把57报作实际单路径37。独立 static stop19 则真实执行了另一个 parent16和一个 head，没有 gate、K、child 或 cubic。

CPU环境是固定 CPython3.12.16 / NumPy2.3.5，四线程变量均1。科学入口墙钟为4.392021095998643s；外层记录的**归档前**耗时4.767591985000763s。后者不包含完成ZIP/Library的全部时间，不作为硬实时或硬件公平结论。

## 2. 四种数学评价的原始值

下表逐字读取本次保留的四个 `base_policy` 数组，没有再次运行模型。收费停止、固定查询和 gate 的端点值均由同一完整反事实图评价；另有真正 static19入口与共享图的 stop19进行一致性核验。

|策略合同|单路径抽象工作|NDU|外部 CE|
|---|---:|---:|---:|
|独立 static stop19|19|0.5069809708285984|0.5069809708285984|
|收费恒停止 stop20|20|0.5064809708285983|0.5064809708285983|
|固定 query37|37|0.4529730409828608|0.4980482225795244|
|事先给定的 sigmoid gate|20或37|0.48121970898338995|0.5026889099856506|

gate 比固定 query37 好，并不足以说明其有净收益：较强的 static19仍更好。这个表仅是资格夹具上的完整函数值，不是经过训练/选择后的独立验证，不推广到真实数据或自然四模态。

## 3. 完整导数与遗漏对照

七个预定方向涵盖 gate_w、gate_b、body+adapter、encoder、driver+belief_driver、head及可见输入；两步长为2e-5、1e-5。28项标量比较的最大缩放误差为：NDU `6.747461096801022e-12`，external CE `7.21478284830112e-12`，都低于冻结门3e-7。

原候选63f只要求坏梯度与好梯度不同。根在首次执行前指出这不足以独立验证遗漏链错误，因此另存r2。r2复用已经计算的14项 external FD，为每个坏梯度保存全部7方向×2步的 pairing和残差；至少一项必须超过 `max(10×对应good误差,1e-10)`。没有为此增加一个 forward或reverse。

|删除的路径|坏/好梯度最大差|坏梯度对FD最大缩放误差|超过固定门的见证数/14|
|---|---:|---:|---:|
|gate score|0.0020867842280191725|0.0020867842287497496|10|
|gate state/input|0.00046747769277008706|0.000060930627199842085|6|
|stop head|0.0036517917856972283|0.000058849372695311846|8|
|event probability|0.000020702213885447025|0.0000017196740389052452|6|
|posterior|0.00001966032182494786|0.000003802837001867794|6|
|posterior→child driver|0.00000025500822955245965|0.00000004653992421758485|6|

这些见证支持当前固定点、方向和表示下各链路的必要性，不是全863维所有方向或全部浮点边界的证明。

## 4. 停止、费用、完整概率和无信息消去

完整 action×event×target×token 表包含180原子。两context总质量分别为1.0；独立 `math.fsum/exp` 读出的 NDU、external CE 与实现值误差均0。固定query端点与原query算式两目标误差均0。

真实 static19 与完整图 stop端点的 parent400、42维head、归一化先验相同，价值误差0；参数与输入VJP最大差均0。baseline输入梯度范数为0.000768747694805022，明确不是因参数冻结而置零。收费恒停止相对bypass的CE差为0.000500000000000056，按冻结浮点门吻合一单位价格。若给停止插入dummy cubic，当前夹具价值改变0.04600115820100126，因此停止不能用“空节点”填图。

同一输出、不利用观察时，event与posterior两项通道梯度范数分别为0.0001526719341612268与0.00015267193416121616，合并后仅1.1781044339297242e-17；tower矩误差2.7755575615628914e-17。完整随机费用使两context的指数矩相对static19分别放大为1.0174181518322387、1.017463170578876，符合“没有利用信息仍支付gate/query就受损”的合同。这不是非熵H的一般平移结论。

目标支持扰动只重新评分同一图，实际仅调用3个terminal、2个implicit，未进入encoder/gate/通道或物理传播。18项拒绝都在对应operator调用前发生。

## 5. 完整实际计数

|实际调用类别|entered|completed|
|---|---:|---:|
|encoder / prior / initial|各30|各30|
|QVI step|1408|1408|
|gate / channel|29 / 29|29 / 29|
|head / terminal|88 / 93|88 / 93|
|implicit / implicit reverse|61 / 2|61 / 2|
|terminal reverse / QVI reverse|30 / 28|30 / 28|
|initial reverse|10|10|

共2816 forward tick-examples、896 reverse tick-examples。全部已声明前向反事实抽象工作为3344单位；offline评分/反向/哈希/保全另有真实调用和耗时，未称免费或由3344代表硬件成本。

## 6. 身份、原件与范围

科学manifest为 `a6f58cfcfa6cae7a6663eb0673320ed436f2b0d6927337d4ccb8229fec7859ba`，实际executor manifest为 `1f90c8de14e52d3e17fe0273985ebe6f8276b03705082fc331ff6a6a6af7d974`。此前未执行63f完整源与根指出的验收缺口均保留；原15f4核心24文件未改。

完整原档 `Hepta_Optional_Query_First_Qualification_ba1e0b5b_Original.zip` 为21,326,230B，SHA256 `82b7d14f56a9a3473bc66c3a13d10df6b6539f05c67478b14b68849b5376d29d`；3801 payload加manifest，共3802成员。全部本地/ZIP逐SHA、科学3742项清单及CRC已只读核验。原档已存Library，定位及属性见 `LIBRARY_RECEIPT.json` / `LIBRARY_BINDING.json`。

`RESULT.json` 的SHA为 `128dda045f2e62eca54e5f00fe19f3255d3f2fb4979e9a6ea2a75681ab6c208b`，完整good/bad梯度、中央差分两侧、状态轨迹、返回原件、拒绝、进程及费用记录都在原档。两个大FILE_MANIFEST为671682B和632317B，保留于Library，不为了Git单blob上限截断或重写。

仍未完成的内容是 gate/生成器训练、独立真实效果、β/K校准、实际lazy推理、原生/HIA可选owner以及更大动作/历史类的受约束最优性。该接口也没有证明自然四模态净收益、全局Merton解或连续FBSDE/PDE收敛。

