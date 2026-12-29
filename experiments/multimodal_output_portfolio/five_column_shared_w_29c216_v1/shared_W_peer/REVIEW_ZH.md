# shared-W V1R2：Desktop V4 身份适配独立审阅

## 结论

**ADMIT_SOURCE_ONLY_IDENTITY_DELTA。** 在已审 V1R1 的条件和实际来源门保持不变的前提下，V1R2 可作为后续根唯一执行的固定候选源码。没有发现本次身份适配引入的确定阻断。本审阅未执行 candidate、F/R、projection、NDU、梯度、数值资格、模型、native、目标、H 或 Git refs。

新源 MF 130,862 B / `334e3bde1326d3943d03fbef432062ac596a80763f3e4e5deff4e95c3cb1e116`；源 ZIP 4,086,778 B / `a92abac15af9f5d8062909bd5d633ef5c523f60cd5c91bdf6ece57e19c501790`，571 成员/570 payload。原 V1R1 MF `acb8cb6e16585595c6d1ebcb738e98731ecc907f53331158763b44b505e7099d` 的553 payload全部仍在：541原字、12改变、17新增、0移除。源/ZIP原字、全成员CRC/EOF/SHA与264AST/compile-only共1,444项独立metadata检查通过。AST没有导入或执行候选函数。

## 唯一运行差分

完整 source/sw_contract.py 2,842 B 的新 SHA 为 `206a4312d86f523a77072d3b0a62a0586b65a4b26d1193b83fd17eeb25e382d3`。独立字节替换核验表明，仅有两个赋值变化：

| 字段 | 原 V1R1 | 新 V1R2 |
|---|---|---|
| KEY | ndu-shared-projection-endpoint-29c21622-v1r1 | ndu-shared-projection-endpoint-29c21622-v1r2 |
| PROVIDER_SOURCE | a7f14550caacade28d595f61086588a58fcf5461bd1381b9a3fa17781d4cf314 | 026960b99e20e2b119a199a05901fd688774eaf6765454339e42415f5801c145 |

其余11个运行模块逐字相同。SAME_POINT_SOURCE仍为58b6；完整505件继承（504 payload及其MF）均与真实 `ndu_encoder_gc_same_point_v1r1` 原字一致。FIXED_CALLS、RESOURCES、IMPLEMENTATION、RESOURCE_BOUNDS也同字，未改变1/16、equal-five归一列混合、F32实际位移或最终J/四H门。新共同上升方向研究不在本修版内。

12个改变文件是3正文、8元数据/模板及上述1运行模块；新增17件是V4来源、旧R1来源和修版说明/差分。完整独立差分保存在 originals/INDEPENDENT_COMPLETE_DELTA.patch，旧原件及新源码均未修改。

## V4 准入是真正可消费的来源变化

独立读取V4完整48payload及MF `026960b99e20e2b119a199a05901fd688774eaf6765454339e42415f5801c145`，全部符合原清单。再逐字核19个实际门：原7算法、9 helper、NDU boundary pins，以及Desktop ep_environment/ep_entry两边界件。它们与58b6继承参考完全一致。

复读 sw_sources.configure 与 sw_environment：configure明确把实际 provider_root 与本版 PROVIDER_SOURCE传给原eg_sources；原参考MF字样不强制整个provider仍为V2。cached_environment动态加载真实V4 controls，要求根等于dc.SOURCE，再全核实际 preparation normal/whole小档、当前完整环境库存、Python/39包/11源。不是只替换文档中的名称，更不是用旧F/R成功旗标放行新profile。

project模板使用V4真实prepared Python，独立新root、key和cwd；trial模板的executable及source/binding SHA仍为null，必须由根从真实当时环境填充，不能直接提交未填模板。旧V3准备失败和布局诊断保留，没有追认为成功。

## 原科学范围没有扩大

project仍消费两个真实原F、一次同点N2及十个真正R完整来源，再逐列把两行共享W cotangent相加。缺少某个H列不能补零；不能拿元数据生成或J两R完成代替全部十R。只提出一个固定1/16 F32候选，再按真实cached tower输出作新票据。

trial仍为独立新进程和一次完整新N2：18 bundles/72 payload先封存，再读取原已曝光targets，重新计算完整raw J和四normalized hard H。原实数/IEEE差异、hard词条件梯度、shared-W并非encoder/tower全网络训练等范围全部保留。固定候选接受门是实际返回字J严格高于baseline且四H不低；它不是全域实数区间认证、共同上升保证、heldout泛化或预先已成功更新。

资源保持project work2400+close600/normal3300、CPU2700/3000、AS16GiB；trial3600+900/normal4800、CPU4200/4500、AS3GiB；完整保全/归档上限与64GiB磁盘门原字不变。这是固定上限，实际容量和normal仍由根单独准入，不能从V4准备成功推断project/trial资源一定足够。

## 读取与证据界限

本次完整语义读新sw_contract、修版正文、完整差分、provider兼容清单及两normal模板，并复读sw_sources/sw_environment接线；所有其余同字运行源码沿前次完整V1R1同行报告，不把264AST或571ZIP字节核验冒称再次全文语义审。READ_SCOPE.json列出确切路径和SHA，checks/DELTA_METADATA.json给全部实际字节/AST/ZIP范围。

源中actual preparation/F/point/R/project/trial仍为null；这是冻结时的正确边界。之后根已完成的V4准备或正在运行F应追加到实际绑定和账本，不回写此冻结源。本 peer 仅给身份适配准入，最终科学/质量结果尚由真实执行决定。

