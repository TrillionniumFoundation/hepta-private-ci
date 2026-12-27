# Fresh5 固定目标 Q147：首个 LP 点通过 exact，Actor 接口前拒绝

本次只进行一次冻结事件。唯一 LP 返回和唯一 RN-even Q147 候选已经保存；原36364项 exact约束以及新增10322项存储点 exact比较全部通过。但原 Actor context尚未加载完成，适配接口在首次源文件身份比较处拒绝。因此科学终态保持 accepted=false；没有新Actor预测或价值DP，576逐状态强门和根收益仍未验证，不能称模型能力改善。

## 实际新工作

|项目|实际值|
|---|---:|
|LP / 迭代|1 / 1376|
|LP wall|2.443254187秒|
|完整新候选 / Q RN字|1 / 147|
|新 witness key|4448|
|新比较 / 变量 / 常数|10322 / 4300 / 6022|
|原 exact / 新 exact|36364通过 / 10322通过|
|原 Actor / 候选DP|0 / 0|
|owner至完整child退出 wall|34.765419991秒|
|完整child user+system CPU|33.970952秒|
|worker报告峰值RSS|551,854,080 B|

候选完整gzip：939b31f355c84f9ec7ab25ab64572f0f62a2737e6295526b6e59968f9ef00aff，162027 B。它的147Q字可由F32精确表示，非Q字段和Belief49固定R3，尚无native F32前向资格。parent中心head范数约0.301824925、全网范数约0.577994276，属于事前允许的原半径4合同；额外reference范数帽未重新引入。以上显示平方根仅便于阅读，exact报告保存有理平方范数。

浮点LP报告仍有25条微小负tightened slack，最小约−1.4286e−15，在原2^-42数值容差内。这不是精确可行性证明；后续对实际存储候选的两套exact门全部通过才是相应有限数学结论。两套actual law、原Actor和hard576质量门仍独立且未完成。

## 拒绝原因与边界

新的适配层将原SOURCE_PINS中含bytes、sha256、locator的字典直接交给原common.read。原函数把读取字节的二字段identity与整个传入dict比较，因此多余locator导致整体不等。原历史replay本来显式投影为bytes/sha256；本次遗漏了这一步。第一次尝试读取的是checked_replay.py，异常发生在legacy源读取计数递增之前；原Actor实例仍为0。

只读事后核对确认12个源文件的bytes和SHA全部正确，候选没有修改。另复核29源码和528输入角色（420唯一source/input文件）以及18个选定运行库文件，字节仍相同。此事后纯I/O检查不能改写原worker缺失的terminal closure，也不能将accepted=false变为通过。

原RESULT为91d95e7eeccc4f7b7ff4a315715a4f3fcebb941656a374de6383e86765a52482，owner operational COMPLETE/exit0仅代表已完整收回失败，不代表科学准入。所有首次返回、负slack、候选、exact、异常栈、输入与阶段成本原样归档。若后续修复接口，只能另立同一点纯验收事件，固定上述完整候选，不重LP、不重比较编译、不再舍入、不换目标witness；其成本和终态分别保存。
