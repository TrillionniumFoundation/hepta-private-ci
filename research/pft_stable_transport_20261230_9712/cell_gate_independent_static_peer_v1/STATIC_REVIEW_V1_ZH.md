# Cell gate 独立静态审阅 V1

结论：固定规则、完整理论和347行constructor已全文审阅，无must-fix。本静态结论未运行factory、constructor或reference，未计算实际锚点/距离，未读新64输出。Root随后告知唯一构造成功；那是Root的实际记录，不是本报告的独立实测。

## 阅读身份

固定commit6b3a5c9a147a8da05e23883e0dad0291989ae8a4。RULES_V1.json：2391 B，blob de063625ffbbbb69d279c3b7f3ae7a1298d9a0cf，SHA4d408add4bf6764dd6daeea5272c6fe1ca68f3900f3ee6f39b815ea152acad01。THEORY_AND_SCOPE_V1_ZH.md：8179 B，blob15b7b14f1e9411ab54da78ab5db35f3b3eef8ceb，SHA4be7dcb5cf1671c0e8c0c339a79cd66575271053a2c1beaf2f7d8b82c4c38234。

生产source：blob a765da58cc439521b2a5a52e272480b09eb39406，20106 B，SHA9c68125df1d07df13be4d84ed168951abd0ed4f7048de03fb7176b0d71cd9301。已完整读回，未修改。作者prepared tree6638414b1b68ad8dd4ba9359265d28d754268b0d的其他未读文档不算本次全文范围。目录列出INPUT_IDENTITIES的blob b88e505930c92868205807307972c07cbf451df0；读取目录不等于重验实际capsule。

## 量化、值域和分离

正常F32乘2^16后为sign·M·2^(e−134)。先排非有限，再要求m≤0x43800000，故e≤135，e=135只允许f=0。左移0或1；右移n≥25时M≤2^24−1使绝对值严格小于1/2，舍0。n≤24的quotient/remainder/half和奇偶判断正确；n=24,M=2^23的0.5舍到偶数0。符号最后应用，负数对称，两种零归整数0。subnormal全部舍零。

因此每坐标|q|≤2^24；差≤2^25、平方≤2^50、128项和≤2^57，含等号仍适合signed64。生产使用BigInt，不把超过2^53的和转成Number。未来窄整数实现须先提升宽度再平方。

构造计算全部768距离和12个min；任意Di=0全局拒绝，不删除锚点。Di>0时0≤Ri=floor(Di/4)<Di，Ri≤2^55；Ri=0合法。teacher自身0≤Ri，所以12个teacher route1；每个protect对每球距离≥Di>Ri，所以64个protect route0。无需teacher互异、球不交，也没有实测76query的隐含主张。source明确说明这是从已算距离应用定理。

任意旧anchor的首个nonfinite/超域word使整个construction rejected。query非法fallback是未来query接口的规则，当前source尚未执行原生gate；来源/shape错误不能被当作合法fallback。

## 布局与原件

每个合法signed32中心先asUintN(32)再低byte写4字节，只编码二补码，不截断有效值。12×128×4=6144 B，12个u64半径96 B，总前缀6240 B；再复制固定1536 B得到7776 B/base6410368字符。半径8byte后余数0的门正确。

3b02…是已有候选绝对三行字节，应替换对应行形成完整W1，不能解释成再相加的增量。原capsule旧KL patch没有用于当前W1。三隐藏段次序teacher12、old protect32、已曝光parent_new32 32；全部capsule/段/76行SHA在实际构造中核。这里不重验原数组。

## 账本与失败范围

正常85次hash=3文本+capsule+patch+3段+76行+body；字节和86463+2391+14501+42008+1536+38912+38912+7776=232499。量化9728词；最复杂有效负数且向上舍入路径至多33 named qop/词，因此60×9728和600000门充分。普通检查、字节转换、branch、SHA/GCD之外的VM工作不计入named qop，不能称全机器操作。

距离三种算术各98304，共294912；min比较756，radius整除12，整数序列化6240字节及patch复制1536。source成功门一致。CPU/RSS仍需外部实际记录，Date.now不等于CPU。

最后JSON序列化/cap在try外；资源故障不能保证完整回执，caller须按实际返回判定。trace.calls_returned是准备返回时赋值。正常固定有界字段远低262144 B，不需要因此扩测试/改当前源。异常中保留已完成anchor、整行distance和计数，不保证未提交行内临时值都留下。全SHA固定文本不等于通用重复键拒绝器；本接口限可信同进程普通对象。

## 独立reference与native边界

独立reference将F32解为2^-149整数单位U，直接对U/2^133作divmod/ties-even，不复用生产指数分支和n≥25捷径。域内U≤2^157，最多158bit，接口/有限验收规范另附。该reference本报告时未执行。

旧native继承仍要求同body/state/cache、逐位h、完整W0/W1和求值图、同argmax/processor/stop。route0本身不保证非法NaN/Inf查询的有限输出或KL。7776B不含父head、完整W1、来源、IO和报告；离线构造/重放不等于原生gated模块、多机部署或总体保持。新64的选择/阈值不得因结果改变。
