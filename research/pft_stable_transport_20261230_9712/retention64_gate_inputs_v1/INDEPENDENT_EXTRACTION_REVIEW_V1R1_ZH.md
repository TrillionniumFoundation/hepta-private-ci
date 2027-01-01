# 新64保持负结果与冻结Gate输入：独立只读审查 V1R1

## 已核事实

固定ZIP26850365 B/SHA1c908c6393934978ee0b18d0d3be9ee722f6442444a39f8ca2afed814f1db4c8及OP12988 B/SHA33aa1795d08f687c6b056c32c38ec416834d9148109ee60d9d7c1091c9fec3ce均完整匹配。两层manifest完整，原science为completed_negative，非运行失败。

128次forward全部attempted/invoked/returned/schema-validated，1792位置；原1/5000严格保持0/64、argmax保持63/64、联合保持0/64。不改门、不重选样本、不调候选。原科学RESULTS527506 B/SHAe9ece9e78939b55905f54350ec56ca53e97af23360a8889ff7d4cdce75fe482e；OUTER24566 B/SHAcd62cfd4262b95f2563a89def0ce39452bf8ae9b527104fff2fedbefa26dc0c7。

原whole-child wall25.21470742400004 s，wait4 CPU19.858634 s（user18.542102/system1.316532），RSS579588 KiB。父outer wall25.793539818 s、user1.29839/system0.264828另列。

原完整词表F64 KL方向parent||candidate、温度1：mean0.025261490567808347，max1.0175934332295307，min4.878811479327929e-7，median0.0009122714953327699。它们是已存近似测量；本reader不再次exp/log/sum，不称严格KL区间。

## 原逐样本精确误差范围

对原64个max_abs_difference_exact分数作交叉乘比较：
- min：ret64_06_01，5302037/8388608≈0.6320520639419556。
- max：ret64_01_07，46120997/4194304≈10.996102571487427。
- 唯一argmax改变：ret64_01_04，新argmax2502；max差5214687/524288≈9.946226119995117。

EXACT_METRIC_READOUT_V1.json保留64行。这仅比较已有分数，共64阈值比较、126范围比较、316整数乘法，没有重新计算logits。63/64argmax不能替代失败的严格门。

## 来源与提取

完整读取两层ZIP metadata、OUTER/RESULTS/token冻结/泄漏记录和源码身份。固定source freeze3431 B/SHA8c3bf01919004ae859b3d190ecc7acc236f7d66163768ccd0586fc2e2b19e1fe及23源+freeze逐SHA通过，不import模型。source/input前后身份、父恢复和既有候选3b02be7c...均一致。token冻结先于本轮model，泄漏报告passed/conflicts空。

四新NPZ各一次解析；12 NPY核magic/version、规范header、C-order/dtype/shape、大小，完整读各member触发CRC；全NPZ/NPY/payload/逐行SHA绑定capture、128forward和64metrics。不解析logit float值，不重做argmax/KL/margin，也不读旧NPZ。

父hidden按parent_a32后parent_b32，即tokens.prefixes顺序。64对candidate hidden逐字相同，共32768对比字节；父/候选16384个F32word仅检查有限，未做Gate量化。

Capsule197278 B/SHAef04ccb5591c9b0f78fcb48127303a2dca0f210b251604b0bd643fac3a66c6cd。父hidden32768 B/SHA989b2ad15f71bb45c96cbba3733e0495936811d71e84fffbbb18b794da0d7596。保留原base64、64行SHA、四NPZ/12NPY身份、tokens和64原metrics。规则/body/候选不改，new64_gate_replay_executed=false。64条现已曝光，不能再称未观测测试；有限冻结样本也不等于iid总体保证。

## 失败历史与提取成本

V1 source43b8fa65...、job1a2cf6aa15f-17916-a2权威exit1；把成功路径可省略的science["failure"]直接读取，KeyError发生于NPZ之前（NPZ/NPY/hidden检查0、模型0）。原780B失败stdout保留。wall0.05430874400008179 s，user0.05552/system0.019828，RSS74848 KiB。

R1唯一改成science.get("failure")，source17355 B/SHA0fe89445d2371b0e93dc8aaec6a6067aa84548d80108cd6efaca4c73f9082f65；新固定key pft971240-retention64-readonly-gate-inputs-v1r1，job1a2cf6b9aee-17916-aa权威succeeded/exit0。完整stdout865837 B/SHA434b6dc2ae8993d8f30e49225a210f40110a89c7705a6cd0ec41f095e0ffe31e，经53页bytes_hex无损收齐；stderr0。不是模型重试。

R1两文件返回26863353 B；62 ZIP member返回79550654 B；643 SHA处理238636526 B。4NPZ/12NPY、16384 hidden finite word、64对hidden相等。wall0.16585172499981127 s，user0.133943/system0.036983999999999996，RSS106264 KiB，截止terminal编码前。H确认退出，但未单列reader whole-process wait4费用；/usr/bin/python3具体版本未采集，均不补猜。

两个reader版本的失败/成功成本分列；重复仅为原归档metadata/hash读取。模型/tokenizer/solver/RNE/Gate/文件改写均0，没有重派原science，也未触碰其他UNKNOWN。

## 后续重放边界

已全文静态读Python draft四件。整数范围/闭球方向、全行选择及继承原指标的分工成立，但load_gate要求旧Python construction schema，实际来自V8：新adapter必须明确绑定并投影共同body格式，不冒称Python构造执行。

原replay_raw_pairs要完整父/候选logit原bytes。当前capsule只有hidden/原metrics，不能伪造完整logits。应复用runtime正在归档的唯一原ZIP四NPZ，逐行选择；parent路线须与父行全字节相同，candidate路线保持原行。这将是新独立有界离线byte replay，仍非native gated forward。本报告没有预写重放路线或保持结果。
