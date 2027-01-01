# 旧Python Gate重放接口独立静态审阅

完整读取固定 tree aab0aade760a2b5c6bbf1597a103d2bf862bb3dd 的四原件，未import、未执行：
cell_gate_core.py 12894 B/6f4698b89b4c859c2e3a31027198be0b4c9619aa8f0d3527cb74ee5d5309e7bb；
cell_gate_replay.py 7812 B/fcdc0516ef8c4acf8b33705393a18f399a0cc59c59650c0cc0b220080532c8c8；
construct_gate.py 14029 B/71704de19007dd70cdc08864463cc4aa9885be3f0834e8f0cfb08362a88b760d；
DRAFT_STATUS_V1.json 1174 B/c3cf811384a23e6c1056bcda638e87a31d6a983abe08cb5759e489ec4cd31d70。

## 数学/字节结论

量化针对有限且绝对值≤256的F32词：正常数significand·2^(exponent−134)，负shift ties-even；shift≤−25时小于半格，subnormal同为0；signedzero均得0。符号最后施加，与旧V8规则一致。每坐标在±2^24，距离≤128·(2^25)^2=2^57，radius≤2^55。闭球 distance≤R_i 的方向正确。

load_gate只读取已给body、pin和已完成构造minimum/radius；它不重新构造或求距离。6144B centers、96B radius、1536B绝对W1的边界正确。route每个有效query完整计算12个距离，任何命中只选一次同一W1；无命中或不合法query选父行。

replay_raw_pairs要求64个有序绑定、每对四份原字节、全部rowSHA、同hidden与非编辑坐标逐字一致。选parent时写原parent完整row；选candidate时写原candidate完整row。candidate统计沿用原measurements并明确不是新数值测量。输出32+32完整logits及64hidden；partial trace保存已进入query、计算和选择记录。未见该有限输入合同内必须修改的数学错误。

## 必须完成的外部接线，已在新driver显式实现

1. 旧load_gate的schema不能直接接V8实际结果；新driver固定完整V8原件和7776B体，记录六字段schema projection。它不伪称Python构造执行，原两核心源码不改。
2. capsule不含全部logits，不能以三个编辑坐标重建。新driver从原完整ZIP四个固定NPZ中读取全词表payload、核CRC/NPY/array/row身份，再调用纯API。
3. 原纯API不认证旧归档；新driver核OP/OUTER/science/source/token/capsule链，报告外部准入已完成，保留纯API原本的作用范围文本。
4. 保持原negative64；同时引用旧独立实际teacher12route1、开发64route0，不以新64全parent选择单独声称编辑成功。

该审阅是完整源码静态判断，不是新的控制或实际重放结果。driver/API一次执行后须另留所有完整原输出、partial失败和真实成本。native gated forward、总体泛化、HIA编译均为0或未建立。
