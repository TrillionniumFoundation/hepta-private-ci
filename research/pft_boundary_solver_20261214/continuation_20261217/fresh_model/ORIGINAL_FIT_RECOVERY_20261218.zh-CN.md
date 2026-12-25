# 原 Pythia-14M fit 已恢复：18 项完成并通过独立封存审计

该更新取代此前“9/18、终态未知”的当前状态。此前失联记录保留为当时观察，不改写成未发生。

原 ROG job 1a287af7ccf-774e-464e 和原 key pft66c-natural14m-scientific-fit-ad34f475-20261217-v1 现已返回 succeeded、exit_code=0、output_complete=true、terminal_publication_confirmed=true。没有重新提交该 fit。

根代理把先前1534字节前缀与同一job从1534起的新字节拼接为完整6559字节日志；每段hex与UTF-8逐字相符，candidate_complete恰为1至18。完整job日志SHA256为de3ef98171f81060ec83e8592d5c8e89658fe9960143ed1a626984227ece49c8。该job日志还含外层执行回执，与child stdout的摘要属于不同文件，不混用。

## 实际结果

| 项目 | 恢复的结果 |
|---|---|
| 真实前向 | 2944个训练/校准输入，376832个输入token访问 |
| D九组二次目标候选 | 9/9收敛，6项通过原校准资格 |
| B九组完整词表CE候选 | 0/9通过原1e-7收敛门，失败及成本全部保留 |
| 原冻结选择 | D_rho1e-06_beta16；B回退parent |
| 原selection SHA256 | b903770e3d9222eb1700563d1f2c2380af3c85a6741f57f65997953ee6cf7ad8 |
| 外层fit执行墙钟 | 756.572633423144秒 |
| 原v5七源 | 运行前后逐字SHA不变 |
| 最终测试 | 此更新时尚未加载、执行 |

独立原审计器核对18份候选工件、原训练缓存、来源、两目标/两梯度及选择规则，实际passed=true。回执SHA256为c581e783745f207d29c3d5dc966894c16d65acb7eec6f614a04614726e8e6007；独立计算用时4.68134108511731秒，另记在fit之外。根代理已直接读取该原回执。

完整格成本比较仍不合格，因为九项B都未通过原收敛门，且B选择为parent。D/B的目标不同；不能把快速解出二次目标和未收敛CE直接比较为同质量训练加速。最终评估可以按原协议报告D对parent及C数值对照，但不会自动修复该成本门。

## 接续的具体门

独立审计完成后，Newton补充已在原冻结环境实际通过16项兼容资格（Python3.14.4、NumPy2.5.2、Torch2.13.0+rocm10.0.0），四源前后SHA不变；原九超参的训练缓存补充随后接续。最终测试继续保持未观察，直到新的独立安装/校准/选择及评估入口冻结。新补充不会覆盖原失败、selection、成本和原v5源码。

HIA两条原分页请求在同次检查仍为HIA_OPERATION_UNKNOWN；ROG fit恢复并不表示HIA全artifact恢复完成。

## 原件

- [原job最终读回](../recovery/ORIGINAL_JOBS_FINAL_READBACK_20261218.json)
- [完整job stdout](../recovery/ORIGINAL_FIT_STDOUT_COMPLETE.jsonl)
- [根代理终态核对](../recovery/ORIGINAL_FIT_TERMINAL_ROOT_READBACK.json)
- [独立selection审计](selection_audit/SELECTION_INDEPENDENT_AUDIT.json)

目标16资格原件见[newton_supplement/target_qualification/QUALIFICATION.json](newton_supplement/target_qualification/QUALIFICATION.json)，SHA256为2a437f88bf17527f9c88762c9966121495d6157c211bf22721a431df760d5b21。
