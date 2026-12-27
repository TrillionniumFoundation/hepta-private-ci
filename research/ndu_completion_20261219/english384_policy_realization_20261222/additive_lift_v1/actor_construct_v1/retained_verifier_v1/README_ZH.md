# joint96 actor 原件：独立 retained-byte 精确核验器（未执行）

## 本件状态与调用

本交付只有源码，作者没有编译或调用这个新核验入口。原 actor 科学 H 已由 Root 执行；本核验器不重新 fit、LU/Gram 求解、export、原 Reader/selector、图构造、DP、flow 或模型。它只消费已经保留的一份原 UTF-8 capture，输出一个独立核验结果。源审原件 3fb351a01c248906f3674f8cbbedb28d0a6b7198 保留预执行措辞，不因新实际而回写。

Root 全文审阅后预定唯一调用：

```javascript
const {verifyRetainedActor} = Function(sourceUtf8)();
const result = verifyRetainedActor(originalCaptureUtf8);
```

这里只调用新核验函数一次。源码内嵌已有的纯 UTF-8/SHA 工具，另写 duplicate-key-rejecting/lossless JSON parser；归档 helper 中未使用的 gunzip/unwrap 不会被调用。没有网络、文件、H、import、候选源码执行或隐藏模型入口。作者在准备时只做原件读取、字段/源码检查与源码字节 pin，没有运行新 checker 或提前计算其 verdict。

唯一输入：
- normal commit 141ef93d7742f34a92db9a636e9dda423acf0128；
- research/ndu_completion_20261219/english384_policy_realization_20261222/additive_lift_v1/actor_construct_v1/actual_v1/ORIGINAL_CAPTURE_BUNDLE.json；
- blob 9f4a41275fab7d02623a9f528f8c259b4f941171；
- 4136837 B / SHA256 1bfd0b1c178e35e4c26930a1a8960558f0e2f70d7bacac2b420a6e3793db5a14。

capture 包含40个原输出 UTF-8（合计2323413 B）、原 request/start/status/read、每文件的原运输版本观察，以及已接受的 SHARED_PUBLIC_POLICY 和 GEOMETRY 全文。不需要再读宿主或 Git；不重序列化这些原字。顶层 SHA 必须先通过，才检查其中对象。

## 独立核验路径

1. 完整输入/40原文件/39-member MF/两份 reference 全 SHA；原 H 的同一 job、request digest、原 key、无复用、H0/full/durable、双 EOF/hex/text；wide fingerprint 和所有 ns 保留十进制字符串。
2. 所有18源、freeze、三件旧物理输入前后 pin 和九字段 metadata；runtime-before 与合并观察完全接合，按原 same 字段核前后模块/映射/文件身份，并核记录中的 isolated/no-site/no-bytecode、资源数目与无模型模块。这里比较 retained observations，不声称重新观察当前宿主。
3. 从原 public key 直接恢复800个 Q24 words、legal4、目标槽；与geometry逐行及48/48/5分组相接。字典ID只用于恢复原矩阵，不作为新的推理坐标。没有更改label/target或引用新数据。
4. 只折叠已保存 UPDATE_INTENTS 的确定性 deltas，核记录的当时势分数、竞争者/tie与顺序，接合最终三个势表、pass统计和最后240行margin。没有扫描原训练的无更新行，也没有选择新的更新、开启新pass或寻找另一套参数。它是489等实际已记录事件的账本验算，不是再运行感知机。
5. 三个已保存整数 Gram 用原行做直接整数点积核对；不重新 LU/求解。不以数值 pivot 证明精确 rank。实际存储 F64 words 被逐位解码为精确 dyadic，404个 predictor 残差及1/64门独立重算；再验证实际合成列和未缩放29/32间隔。
6. 所选实际 F64 master 与原列逐系数交叉乘验证唯一公共2^-k。k之前的正尺度记录按精确有理数核几何、clip和整数参数帽；接受的 binary64 公共比例也保证这些更大、但不超过原值的前缀尺度可精确表示。此处不是跑新的 Reader 搜索。所有存储 C分子/分母、N/D、共同尺度和首个合格项相接。
7. 四列实际master、control/bias精确RNE；8组 MASTER/HEAD/EXPORT 的真实原字、role/cell、encoder六身份、当前构造provenance、每个系数量化误差和整数帽。实际导出 HEAD.value/local 等参数作为随后独立运算输入，而非mock或理想 αW。
8. 自写整数ties-to-even对240行执行8个侧点积、control+bias第三次RNE和共同clip；比较全部实际projection、四分数、mask、unique-max/otherwise3、target/margin及960条量化误差记录。bias保持在第三RNE分子内。Q24 tick和最终Q32×64返回严格区分。
9. 结果/SCIENCE_STATE内重复记录、原重要算术计数、导出 returns 与 persisted_triplets、40文件、已写前缀字节、5个原逻辑解压、FD及读写帽全部相接。

原Python head每次真的做四类384循环，因此原 projection_multiplies 为2949120；本独立核验已验证query/key全0且value=local，数学上只需一个侧点积，独立侧乘项737280。两种计数分别输出，绝不声称它们是同一种工作。原实际8次export/1920 head returns不变，新checker中的 original_Reader_calls/new_exports 均为0。

## 精确性与界

二进制64只经16hex原词拆分：正规数 m·2^(e−1075)，非正规数 fraction·2^-1074；NaN/Inf拒绝，零有理值归为0/1，原词仍由字节比较保留。用除2约分得到与 as_integer_ratio 相同的 dyadic；运算不通过 Number/f64 round。所有最终整数RNE对绝对值做商余数及偶数tie，再恢复符号。

公共2^-k比例、C边界、残差和模型读出误差均为整数交叉乘，不调用 exp、sqrt、浮点求解或旧科学核。原 JSON 中非整数的耗时/部分LU浮点只作保留/字段比较，不作为本核验的数值正确性依据。整数token超过2^53−1保留原十进制字符串；不把 ns/fingerprint 经过 JSON Number。

固定硬帽见 BUDGET.json，源码内同值：输入≤5MiB、累计哈希≤32MiB、JSON字符≤20MiB、JSON节点≤3000000/深度64、wrapped BigInt arithmetic≤16000000、循环计量≤8000000、guards≤40000000、F64词≤20000、整数中间位≤8192、RNE≤207936、结构比较节点≤8000000、总时间≤90000ms、结果≤2MiB。它们是该纯JS实现的逻辑界和协作式时间门，不是OS硬超时或真实峰值RAM测量。

固定主要点积乘项为903663（Gram）+148116（残差）+768000（未缩放仿射）+737280（独立侧投影）+30720（独立control）=2587779。其余范数、交叉乘、量化、日志和解码另计wrapped arithmetic；简单索引、受固定字段/循环界限制的位拆分、UTF-8/SHA循环不冒称也计入该算术数。所有大整数输入和wrapped运算结果均检查8192位，固定维数、文件和字节帽另约束其余工作。

## 输出与失败前缀

函数返回完整 JSON-safe 对象。正常包含40pin、H/来源接合、原事件账本摘要、三个Gram及404条独立残差、所有已存scale项的独立结论、8组typed身份、240行独立projection/control/分数/selector/margin，以及实际checker计数。不会在源码中预填4093、21pass或scale12为“计算结果”；这些需唯一实际核验得出。

首个异常立即停止，complete=false，并保留phase/current、已完成Gram/scale/export/行前缀和真实work计数；已开始的Reader核验行先登记，再逐步填字段。代码不会修改原件、补造失败行或重试。若结果超过输出硬帽，返回明确 full_result_not_returned 和已完成计数，不能冒完整验收。若外部运行时在返回前被杀，则没有完整新结果可声称通过。

结果支持本冻结240公开键上的实际存储/量化参数与原共享target相同。全图不在本capture中重读，已经接受的原公共表与来源pin是本次前提；本checker不重建原图、不重算风险/NDU、不证明总体泛化，也不授予Rust/Cell或生产采用。H原事实和源审仍分别保留，新的核验是独立算术验证，不能覆盖旧失败或替代其他实验。
