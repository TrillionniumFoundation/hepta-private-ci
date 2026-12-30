# 四模态 NDU + WAIT 尾段的实际 joint 接线（源码候选）

状态：本目录是独立的新 controller 候选；没有导入候选、构建图、调用 native、运行模型或训练。原 four_modal_joint_v1 的四个核心文件与全部冻结依赖保留原字节。未来实际运行必须先通过本源码独审，并绑定 progress-tail 的真实构建和39+24资格结果；当前不填造未来 binary 身份。

## 固定问题与实际身份

复用 FourRegistry、JointForward、JointOwner 和原四个真实 adapter。四个请求仍彼此独立：文本、图像、语音及视频，未建立共同语义上下文。预算采用实际四轴全容量 4,726,272 dense MAC / 28 neural calls / 619 events / 68,688新输出字节；owner quota80，H=36。视频0.5 CU与其它完成损失均为预声明偏好，不能当成质量标定。完整完成需要44个服务动作，因此本期限不保证四项都完成。

新图使用 actual registry.generation、实际输入support、真实资源digest、controller/source身份、法定动作及全部状态/费用/后继的摘要。四个BIND按宏核规范依次为 model、state map、objective、graph context。数学fixture中的 numerical_only 或伪造generation不进入此应用。

固定profile为delta=1、rho=0.02、lambda=0.005、beta=0.1、M=4、R=0.02的真实binary64位模式。每项费用先用整数ticks定义，holding继续采用ceil(exact binary64 rho × 每阶段资源费)+256。图仅评价成功执行条件下的完成偏好与报价；尽管真实生成内容可随机，这一已声明商状态目标的条件方差为0。本接线不把随机核的独立数学资格冒充真实质量风险模型。

## 计划与一次setup

只建立未WAIT的服务前缀图，2478状态、7844服务边、2415尾段宏、37层、最大层宽81。每条service进入下一层；TAIL表示剩余所有WAIT及deadline cleanup的已定义终端损失，禁止再次套一层g。每条费用同时使用原four_contract函数，并检查真实adapter的阶段和报价。

setup通过JointForward.execute的setup coordinator admission后才执行一次已资格native；费用不反馈到本次generation图。完整输入、原输出、退出/时限/工作计数和失败回执均保留。只有整表每个STATE、ACTION、TAIL、全部绑定/计数/数值域/选择/独立policy区间、DENY_ALL和root gap<=1e-8都通过，才将完整原TSV策略表与实际W及setup_fee=10000000+W ticks一起提交。成功退出不是接受条件。

复用已审tail_codec的原字节作为独立依赖；本应用不改其数学核或输出比较。固定图的完整表按规范长度小于2MiB；应用拒绝超界表，并将表存为UTF-8字符串。这样原state codec不接触Python float，恢复也可再次完整解析原表。owner只替换当前controller snapshot；历史计费与真实模型/输出仍按原owner规则保存。序列化、读取、图构造及摘要属于额外host成本，不能计入native work或四轴MAC。

原子setup失败时owner保留已准入operation并将controller标失败，不允许恢复或免费重试；没有已提交计划就没有合法fallback。失败记录不能把未知工作量或尚未确认的模型成本填为零。

## 服务前缀、WAIT尾段及deadline

每个服务slot通过一个controller dispatch ticket与一个真实模型ticket共同准入、执行和提交。模型只在initialize读取固定原输入；advance/readout只用已提交内部状态。Controller更新、模型状态和输出outbox属于同一次owner transaction。

选择TAIL的第一个slot仍实际执行WAIT：只用一个coordinator ticket，持久tail_mode=true与剩余slot数，并收费dispatch+当前holding。随后每个slot都实际WAIT、准入、收费和提交；不再次求计划，不把宏当作免费提前终止。恢复后尾段仍固定，不能选择其它服务。

slot=36时，把全部unfinished模型的stop与coordinator cleanup放在一批，最多5tickets；随后单独close。cleanup coordinator的utility fee为0，unfinished stop与close各收原声明费用；close的费用只在close实际提交时加入，CLEANED阶段不提前计为已付。成功owner操作数为1+36+服务数+unfinished+1+1，统一上界79<=80。实际四轴reservation必须始终等于已提交服务progress的原报价；cleanup的adapter停止cost为0。保留reservation与确认物理执行的区别。

## 持久恢复与失败边界

使用原JointForward.restore一次fence全部五成员，恢复同一模型generation、请求support、目标、资源、完整计划、slot、progress、tail_mode、剩余尾段、费用和每成员state digest。既有计划不得重新求解，native executable甚至不必再次打开；其已资格身份仍由绑定和原表echo核对。

恢复要逐项重建历史策略选择，核每个slot的真实阶段、费用、owner operation与四轴余额；cleanup后的模型action_index等于服务progress加unfinished stop的一次动作。所有统计float只进入明确的有限JSON字符串或原TSV字符串，不能直接放进clone_tree。

未来fresh-process资格可预声明在已选完整路径中最后一个initialize提交后崩溃，再移除原raw文件。这样之后服务确实只需内部状态；未被选择初始化的成员可以保持NEW直到deadline stop。此条件不声称缺少raw输入仍能恢复一个尚需initialize的新请求。已关闭、pending或failed的portfolio仍由原owner拒绝恢复。

## 资格边界

本阶段先做设计和源码，不启动native或模型。后续功能资格将独立冻结：一次实际setup、完整36slot与cleanup、commit后/bridge返回前退出的fresh恢复、完整五成员fence与旧worker拒绝、TAIL恢复、整表坏输出拒绝、已准入失败不退费。任何真实负结果保留；不把W下降、相对baseline收益或自然质量提高设为必过门。完整setup费用的离线效用审计必须独立计成本，不能再次反馈本计划。
