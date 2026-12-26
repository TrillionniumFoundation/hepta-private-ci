# Credit-g 单fold1 capture-first 实际结果

## 已证明的这一次差异

新独立请求完成一次官方 fold1 run_build，先保存完整模型、canonical pre和全部权重字，再加载原固定历史reference_fold_1比较。过程exit0，entry/body完成，errors与audit denials均空；这表示诊断完整，**不表示原复现相等门通过**。

238个成对pre节点恰一处不同：

| 项目 | 值 |
|---|---|
| JSON路径 | /0/table/>= 200 DM ~1 salary assignments for >= 1 year/0 |
| 新保存值 | 0.48835948847723076 |
| 新F64 little-endian字 | 1addec274841df3f |
| 历史参考值 | 0.48835948847723054 |
| 参考F64 little-endian字 | 16ddec274841df3f |
| 已保存ordered-word distance | 4 |

这是完整字段/字比较取得的具体观察，不能缩写成“1 ULP”。全部46个权重词和四个数组形状完全一致（W0为1×43、b0为1、W1为1×1、b1为1）。当前canonical pre与reference各3597B，完整原字已保存。原pre相等谓词为false，没有容差放宽。

旧失败请求当时未保存其fold1 pre；因此这一次观测不能证明旧缺失对象恰为同一字段、同一字，也不能单独归因于库版本、缓存或舍入实现。新进程没有先执行历史fold0，历史进程状态不相同。

## 实际工作与费用

原数据667行，固定fold1训练子集533行。唯一task load、program load、run_build各1；network.check在官方run_build内1次；完整新模型存储读回1次；历史参考读取1次；238 pre节点和46权重槽位全部比较。新增Gfit、Adam、gradient、forward、AUC、其他fold build均0。

本次build CPU0.015468028秒、wall0.015868904秒；官方内部wall0.015586282002914231秒。worker总CPU0.461223074秒、wall0.478992701秒。entry CPU5.757064863秒；wait4 user3.732264/sys2.280505秒；parent自身CPU0.107030883秒、wall6.166871797002386秒。包含关系不同，不相加冒充独立费用。

原Credit失败2次build永久保留；本次独立观察新增1次，Credit诊断链累计3次。真实新模型工件1份，优化/部署候选0；不把后者误写为0新checkpoint文件。

## 全原件保全与范围

完整23件原件464535B，归档473739B，SHA256 2c40c20001a64ff1748cb6877b9585f06336f62377ba6514d5c26b317f163563。父PROCESS2786B，SHA256 3a972f6566f63aa8b12a729c1467554c95cba2200032e87a61363a3adbd1ad6b；两件已立即Library保存，完整ID见LIBRARY_RETENTION_VERIFIED.json。独立逐字closeout通过，BYTE_REVIEW6844B/dd0ce21adc94735667565e5066021e3f379236e0cb1bc7a63d015f2908e2982d。

本次没有任何预测质量结论。若下一步研究同current-pre下的公平W/G比较，必须新冻结五折合同：每fold同一个训练子集构造的current pre共同供两臂，完整记录与历史pre/weights差异，先捕获模型，保留旧逐字门拒绝，沿原seed/步数/结构，不把新问题叫历史复现通过。此后继在本报告时尚未执行。

