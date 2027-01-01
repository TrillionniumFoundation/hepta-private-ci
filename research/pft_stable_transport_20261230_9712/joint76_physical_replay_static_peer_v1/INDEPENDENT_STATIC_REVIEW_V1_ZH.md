# 同版本四物理块重放 V1：独立静态审阅

## 结论与冻结对象

对未引用 tree **3b0d35d1fc30cc6f22d7b5dc3ee3e22d51bc4b5e** 的八文件已逐字读取；其中 physical_replay.py 的 415 个实质行、原 affine_actual_spec.py、协议及证据/身份/状态/两份清单均已审。未发现本轮必须修复的数学、字段接线或规范有理数门问题。可以继续由 Root 准备一次明确的实际准入；本结论不是资格通过或实际 replay 成功。

主源 blob b4839b25c26daea89af84f16ceab14c18b59ab2b，21338 B，SHA256 acc41f5d45c6f30ddbe2d49e7f1d385fb5bb76b4bed7bdce7b80174bb88540ae。原 spec blob d32c21060cf6156203ce9b8e3baa4404d955814a，6193 B，SHA256 1bfb7eef2eb77531b6650ba5bdd153fcee112e716df28ae1011b84d686feb0c2。freeze 六项和 delivery 七项 bytes/SHA 均与本次取回字节相符。

本轮 0 Python import/AST、0 qualification、0 prepare/generate/merge、0 F32 或有理矩阵数值解码、0 base64 capsule 解码、0 solver/model/H/CI/ref。仅做 Git 文本读取、UTF8/SHA/清单比较及 JSON metadata shell 检查。

[主源原件](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/b4839b25c26daea89af84f16ceab14c18b59ab2b) · [固定协议](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/d840e747815b6535e36191cb1f42ac6b9951c8bd)

## 1. 四原件接口和实际 producer 对得上

本轮重新取得并核完整 UTF8 identity 的 metadata 原件是：

| 原件 | Bytes | Blob | SHA256 |
| --- | ---: | --- | --- |
| AFFINE_INPUT_V1.json | 86463 | 2452d4ad33131196a4ec07ad93d9fdbd38faf1fa | 1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316 |
| SCHUR_SUMMARY.json | 8293 | 7c7abb6887acd57c202998074574536b609709ae | a1436bcc61852f468775cde188afd1c1f2a6388b8cf695fae5bbb7d3f2550c21 |
| OUTER_RUN_RECEIPT.json | 6414 | 4ef5cfe899afeea14faa02dada4608082db96eb1 | bc8f378e67c796da6ed0e6e8f3f494b57178e38fd8817d6021535c9c9f08fd0a |

witness 的完整原字节此前已回收为 blob6934367c8e3eef6d619513bc5095032826b6e3d8、2778927 B、SHA7dabb75f9ca4d16675b3b6fda055dc914668eedbdc5d1797c8dcabed1d4b3031；本轮不重新解析它的数值矩阵。当前 witness 消费接口另与原 producer a6ee5d65… 的实际 STATE/ExactJSON 写出逻辑逐项对照。原 source 已固定在7dd45d79122ae19cdd0793598ee369973e0c912a，没有新求解。

prepare 的 local terminal schema、route、accepted status、single child、raw_wait_status=0、returncode=0、source_before/after、archive_before/after、4696 B freeze，以及两层 output identity 链，与真实 outer 原件一致。summary 的 compatible/rank76/Schur32、errors=[]、witness pin 和 minimum_half_energy 的 numerator_hex/denominator_hex schema 也一致。共16项 metadata 链检查单独保存，不能叫16项数值资格。

producer 的 input_lineage 确实写 archive/input/capsule/segments/old_order/old_contract/exposed_new_call_ids；candidate 是 P 加更新；joint_dual 是旧44乘子与新增32乘子的行拼接；all_228_constraint_residuals 为3×76。它用同一 Fraction energy 写 witness、dual lower及summary，ExactJSON给出规范十六进制分子/分母。prepare 因而没有把 decimal projection 当原精确能量，也没有把旧Y当新的约束 RHS。

AFFINE_INPUT 的 44 列 metadata 顺序是 protect32→teacher12，三个行ID为[0,2502,4797]，完整 capsule 的第六段为原 PARENT_NEW32 hidden。旧Y那1536 B仍随完整 capsule做来源hash，但本新源不数值解码它。metadata shell 的读取不包含 base64解码或矩阵计算。实际 prepare 仍须真正读入四个精确原件并通过全部硬门；静态字段核对不替它填写成功。

[原 Schur producer](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7dd45d79122ae19cdd0793598ee369973e0c912a/research/pft_stable_transport_20261230_9712/joint_schur_actual_v1/run_schur_extension.py)

## 2. 分块计算、完整合并和最小能量

令X的列为protect32、teacher12、exposed32；Λ为同一3×76乘子。对物理坐标s，代码实际得到：

- U_s=ΛX_sᵀ，W_s=P_s+U_s；
- C_s=U_sX_s，e_s=||U_s||²_F/2；
- merge从收到的W_s减本块原P_s，重新计算C_s/e_s，再检查全部228残差和总半能量。

feature bytes先按76条128维向量重排，再切同一连续32维坐标，packet中的xcols为76×32；zip(*xcols)给32×76。因此generate的两次dot分别具有76项和32项，轴方向正确。3×32父行与候选切片同一范围，最终按block0..3拼回3×128，不按到达顺序拼接。

公共乘子的最低能量解释正确：U=ΛXᵀ，若UX=Q，则任何可行U+N满足NX=0，从而 <U,N>=<Λ,NX>=0。于是半范数差为||N||²/2。可加的e_s依赖物理坐标互不重叠；不能换成约束列分片后省略cross项。

本实现有两条互补核验：generate确实计算公共Λ的本块更新并与sealed候选块SHA相符；merge不信任回复声称的response/energy，而从candidate−parent重算。merge本身不重算ΛXᵀ，它依赖已固定sealed候选块身份及源/原求解证据；报告不能把这一步说成另一次独立全局优化或新独立对偶求解。

## 3. wire、完整集合与版本边界

Fraction门对分子/分母要求确切字典key、规范小写hex、正分母、无前导零、gcd=1；零必须0/1。负零的F32 raw位保留在packet hash内，转为实数Fraction时变成0并单独计数，符合精确实值重放而非存储位重放。

JSON拒绝duplicate key和NaN/Inf，跨节点输入再序列化要求字节恰为排序key、无空格、ASCII及单LF的规范形式。matrix shape固定。每包的block必须为真正int，四块固定互斥、完整。merge拒绝重复packet、重复reply、缺块、未知块、错context、错packet SHA、错坐标及篡改后的candidate/response/energy。4/4的到达次序可以不同，不影响数学和坐标归属。

expected_context必须来自可信且持久化的prepare输出；不能接收worker自己新造common的hash来替代它。source_freeze_sha256也是外层在import前验证的责任，源码只验证格式并把它绑定进common。本模块不证明恶意调用方诚实，不维护live owner epoch或持久CAS。文件已明确owner/native/多机/F32验证仍false，这个界线应原样保留。

## 4. 操作、位宽与通信计量

逐行手计与文档一致：

| 入口 | 受检有理操作 | 硬上限 |
| --- | ---: | ---: |
| prepare | 0个op调用；解析另计 | 1000 |
| 每个generate | 14592+96+14592+193=29473 | 31000 |
| 四个generate | 117892 | 每块分别限额 |
| merge | 4×(96+14785+228+1)+228=60668 | 65000 |
| 计划全部 | 178560 | 按入口分别约束 |

generate每块解码2432个feature+96个parent F32，共2528；merge再解10112；完整计划20224个F32 word。这不是新的模型前向、取整或旧solver。36个D只作固定hex dyadic解析，不通过float近似。

32768 bit是canonical Fraction分子/分母门；mul的未约分乘积可达65536 bit，加减交叉乘积相加可达65537 bit。gcd、解析、JSON、hash、临时整数和解释器成本不在op计数内，需完整外层wall/CPU/RSS。arithmetic_attempted在cap前增加，returned在位宽验证前增加，validated在验证后增加，失败保留已经发生的工作。

每包原始payload10112 B不是wire长度。prepare按len实际记录共同消息一份、四次单播以及四packet；merge记录实际收到common/packets/replies长度。共同dual不能因落盘去重而免除四次逻辑单播。raw reply未另给内嵌SHA，必须由外层持久化原字节并计算逐回复身份；失败/重复拒绝消息、实际网络/重传/运输封装和输入分发也由外层另记。当前代码没有物理网络，更没有通信speedup实测。

独一份wire留存上界4+4/32+4×8+8=44.125 MiB；加四原输入2880097 B、trace1 MiB、source/终态512 KiB，50 MiB总方案算术成立。此处50 MiB是尚未准入的新外层预算，不能无修改套进旧art32MiB云profile；真实入口应选择允许该留存范围的正常配置/本地资源，或另冻结合法更小caps，不能事后少留完整回复来宣称通过。源码本身不约束wall/CPU/AS。

## 5. 通过范围和下一步

没有请求修改这八个冻结文件。建议Root下一步只组装一次prepare→四块generate→一次完整merge的有界调用，记录全部caller-owned trace、实际wire及其SHA、source/input前后身份、完整wait4和输出保全；失败不重试。计划提出的负控制目前也未运行，本peer不把它们计为已资格。

这能验证同一精确候选的物理分块应用、完整合并及真实逻辑通信大小。它不生成新的F32候选，不运行原生模型，不接生产owner，不证明共享参数学习已去中心化，也不构成fresh holdout或全局知识保持。

EVIDENCE_AND_INTERFACE_REVIEW里的WSP/runtime接口属于作者列明的已有阅读范围。本peer全文读该报告但没有重新审它引用的整个runtime closure，更没有核部署、调用权限或外部owner状态。因此本结论只覆盖上述两份执行源、协议、来源链和计量合同。
