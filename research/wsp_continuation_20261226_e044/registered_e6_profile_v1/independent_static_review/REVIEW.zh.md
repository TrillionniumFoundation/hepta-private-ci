# 注册 E6 host codec：独立静态复核

结论：PASS_WITH_SCOPE。codec、资格源、设计与协议未见阻断首次固定资格的错误。本次只读源码，0模块导入、0checkpoint读取、0Actor/world/fit/native、0资格执行，未修改科学源。

## 字级与版本合同

布局索引为w1[0..4079]、b1[4080..4127]、w2[4128..4319]、b2[4320..4323]。可改4128..4271与4320..4322共147词，其他4177词按u64精确比较，包括符号零。预算为Fraction(saved F64)−Fraction(original F64)的平方和，不是请求步长。

profile_id绑定完整gzip、显式revision、完整网络、受保护字段、支持与exact radius。_bound从原字节重建注册，排除内部不一致；stale revision/profile拒绝。身份不是授权，也不证明同维模型有相同Actor语义。changed为空时原gzip逐字直通；非零时只改支持内词，重新解码要求全部4324词等于returned buffer；其余JSON语义受保护。

## 解析、恢复与环境范围

bounded zlib单member核eof、unused_data、unconsumed_tail，拒绝CRC损坏、截断和尾随成员/字节。重复键、NaN/Infinity、溢出数字、超界结构、错误维度/矩阵/偏置、bool与非有限网络值均有明确门。文件extent上限不等于任何输入都能在资源限额内成功。

恢复核当前完整候选SHA，重新物化并逐bytes比较，核预期receipt，要求inverse精确等于全部原网络，最后返回原gzip。错receipt/inverse/跨base/stale均拒绝。返回原gzip字节不靠重压缩，但候选验收仍依赖重编码；不同zlib/codec可能fail-closed拒绝合法候选。本资格只覆盖同一环境materialize/restore。已确认DESIGN按此限定；代码没有为放宽门而改动。

## 32项资格静审

手工计数为注册1、双向物化和独立P641解码2、零修改1、身份/支持/非有限/预算拒绝8、实际一ULP等号与半半径2、恢复错误4、容器/JSON/形状负控14，共32。

两个fixture是172222B完整原E6与161927B既有v6 direct_wait fit-only容器。A→B只取B网络写入A自己的metadata，反向亦然；不能称metadata可互换。独立保护检查删除editable字段，不照抄codec的哨兵方式；P641用struct独立解析并核preimage后作用于bytearray。ULP边界用math.nextafter和Fraction真实差，R/2拒绝同词。没有读取旧收益或调选择。

协议固定一次、单核nice19、CPU12/13秒、inner wall20秒、AS256MiB、FSIZE1MiB；outer25秒须宿主落实。源码先核pin后导入，fixture前后核身份。资格失败可能没有RESULT，宿主必须保存原exit/stdout/stderr并核source前后身份，不能偷偷重试。

## 未覆盖

未证明第二base真实native owned transaction、returned buffer来源、model revision CAS、多个布局、实际Actor或模型质量。不能用host receipt替代这些门，也不改变此前REJECT结果。本审查支持固定host资格的预注册与首次执行，不授权生产采用。
