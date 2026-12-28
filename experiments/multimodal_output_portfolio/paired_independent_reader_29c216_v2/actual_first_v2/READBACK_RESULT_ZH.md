# 独立读回的实际结果

读取器 job `1a2ba4ef22c-49c7-2695` 在 rog 完成，normal exit 0、完整持久化 stdout/stderr、结果、封口 receipt 与全 ZIP 通过。读取器只消费已保存的原实验，不重新执行模型、native、codec、score 或 target。

核验 4,732 对 Recorder 请求/返回、640 hard payload、40 lower provider 与200 lower inner返回、42 native commands与167 callbacks、32 LINEARIZE与8 VJP、58初始数组与128初始静态payload。11,031完整typed graphs共134,912,200次graph visits，38,938行审计journal。原科学job为 `1a2b9edeecc-49c7-1bbb`。

读取器耗时290.31941906386055秒，user CPU177.659513秒、system CPU3.185228秒、最大RSS458388 KiB；没有新子进程或科学调用。

同一外部hard指标 Joint−Direct 为 **−0.007299285314207538**。递归Joint目标与静态Direct目标差−0.06478642133768309，因目标不同不能作同指标质量比较。固定static-15开发诊断差+0.000012661930113178066，不能替代真实动态策略收益。两条暴露开发样本的负结果完整保留；独立读回通过不等于净收益或泛化通过。

完整ZIP：6,646,411 B，SHA256 `831a5c177b7689fd082e206ff52f806125f14503445324916ec99f9c8fa40569`，Git blob `685acca173482bc5ed520e7a8c526495e2b7d250`。根实际读109连续块，核版本/偏移/EOF/逐块SHA，再核整档SHA、全部52成员CRC及索引中51成员完整SHA；成员总计25,500,440 B。详见 ARCHIVE_COMPLETE_CHECK.json。

读取器MF为 `5549e845f2f5412df7a31febaf9aa2dc4fc85bc5a72a1229c461062e63184414`。归档含源码、原科学normal、输入绑定、所有关系和前后身份；读取器自己的start/status/logs与ROOT_BINDING另行保留。
