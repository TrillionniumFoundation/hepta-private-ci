# 原379整字段 Core：固定普通 SDK VM fuel 阻断

## 结论和范围

固定 Core 449248 B / SHA256 671d8b2aa779b0eb3e794e567949a519250e72071a8b6568374c57a5f9bae4c8 在固定 Hepta 329f2fa161091262ae6f24bff91256a66047e4f5 的普通 borrowed-byte reference 路线中，不能在单次10000000 VM tick上限内完成全部354个保护行。仅计一部分无条件子调用，成功路径下界已为10250070；尚未计字段结构、48列解析、绝大部分移位、外围记录、预算和清零。

这是源码成本证明，不是VM执行测量。原21例中10个完整字段预期status0，不能在这个门下完成既定资格；首例budget_equal_four已属于该范围。reference批次遇到budget_exceeded即停止，不能据计划推断其他病例已运行或填42VM/42native完成计数。source-generation成功不等于VM资格。

## 固定来源

- Core：CI blob f639256ac57c064268362f8798e5070fe464d56a，为原v1保存的完整Core；本次逐字SHA与Root报告R2成功生成的身份相同，没有再次生成或H读取。
- 官方service：Hepta blob b08b506ba8ddb2cdadba24597d446c55dcb52e9f，243296B，SHA14f626182dc44715b00cb706a48e9ece25ab54d93c146916ebbaf6988928c621。
- 官方runtime：Hepta blob fc63fc236a4cbf56e4445c6b7e14ffc5e08feae4，30899B，SHAdb118314608168799a0d2c1210cec04ba38981a329e8da6cf4debcd07b267aa0。
- 同commit hepta/hia_agent_buffers.py。
- source tree737f0360e7e8015210ec6e7d5e54a9c22af0de2b；author ce5df517ad20b47e12e1d4046c4333dc9e8c9b59；21-case plan4a5714eb17bf7cf3ca9b887205fa9914af0dad39。

Root的R2实际外部exit0在此仅作为parent-reported历史，不伪造完整原始返回。

## 原计步规则

service._vm_observation对foreign_buffer_exports入口直接传steps=10000000给reference_observation，context/workload没有可调此值的字段。reference_observation创建_Machine(checked,steps,heap,None,256)，再machine.invoke。

_Machine.invoke：每次函数入口1tick，每个operation1tick，每个terminator1tick。call的调用方operation已计一次，被调用函数再计入口及内部成本。tick先steps+=1；超过max_steps抛HIAProgramBudgetExceeded("steps",...)。以下按这份原实现计账，不把调用方和被调用方混为同一tick。

## 小函数成本

get32只有entry的14ops及ret，故1+14+1=16。

put32只有entry的21ops及ret，故1+21+1=23。

zero_words(456)：函数入口1；entry为1op+jump；每次loop为1op+branch、write为7ops+jump；最后loop再判断一次，done为1op+ret。因此：
    1+(1+1)+456*((1+1)+(7+1))+(1+1)+(1+1)=4567.
456是protected_row2432原entry实际传入的word_count。

mul2432_u64成功路径：入口6ops+jump；loop2ops+branch；step22ops+branch，其中调用get32；write6ops+jump，其中调用put32；done5ops+ret。循环固定76个base-2^32 digits。提前overflow不能用于证明完整字段status0成功。成本：
    1+(6+1)+76*((2+1)+(22+1)+16+(6+1)+23)+(2+1)+(5+1)
    =5489.
原helper没有零值提前返回；零乘数也不会省略该成功循环。调用方的call op包含在其块ops中，被调用函数入口等另加，二者不重复。

## 每行不可省略的子调用

protected_row2432返回status0时必包含：
1. entry的zero_words(456)，4567ticks。
2. finish四次mul2432_u64，乘D、D、99、196，共4*5489。
3. margin与finish各一次shl2432；成功shift固定76digits。仅计每个digit里的get32内部16ticks，共2*76*16。这里故意忽略shift自己的调用op、其他ops、分支、清零、copy。

三项无重叠，给出
    L_row=4567+4*5489+2*76*16=28955.
两个shift分别处理margin的2^-1223对齐和完整TINY，均非可选分支。即使margin=0，现有shift仍遍历76digits。

guard379_field_u2432_v1的rows必须完成ordinal0..353，每行protected_row2432 status0后保存比较。保护数学不满足只改变math_pass，不提前跳过其他行。因此完整status0至少需要
    354*28955=10250070 > 10000000.
余下所有工作都为非负成本，无法抵消。程序可能因其他错误更早停止；那同样不是该完整资格成功。zero_RMS例在预算阶段才检查RMS，也需先走354行，但本结论不依赖这一附加例。

## 不能据此升级或绕过

这不反驳原2432-bit算术/无溢出证明、原父预算或379行语义，也不说明native一定慢。native耗时未知，没有执行。延长provider wall不会改变逐调用tick门。不得删完整病例、用单行替代whole-field、把budget_exceeded当通过、修改SDK/profile/selector放大门。

此次仅源读取、保存JSON结构解析、块长度和小整数成本记账；author/fixture/独立参考/Core verifier/compiler/VM/native/SDK/H调用均0。旧失败、R2生成成功身份和原21例不改。

## 后续源码接口

当前complete21资格admission必须保持false。可继续准备Session.verify/emit/encoding/evaluate的严格接口和4runner返回保管，但不能声称这份Core可完整执行。若Root另授等语义成本修订，必须使用新author/source/generation/Core身份，保留21例、原parent!=current正例、完整TINY、原379语义和全部正常门，重做等价与derived Core审查。改变指令数后不得仍声称与当前449248B逐字相同。

完整runner return JSON不等于raw child stdout，更不等于每个native buffer。后续如保全raw backing bytes，需单独绑定原runner/stable_read帧和每个固定case/argument；不能改SDK或增加native调用。
