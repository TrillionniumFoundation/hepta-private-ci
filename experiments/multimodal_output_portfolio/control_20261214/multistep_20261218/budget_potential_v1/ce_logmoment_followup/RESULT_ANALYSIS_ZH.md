# 直接CE／log-moment：872项冻结验证完成

2026-12-18 原协议实际执行一次，872/872通过。科学源码固定3ec75bf1bf7237bfc2be7708b7ca17eeff8a2a2b，protocol SHA256为482a63e46b53fe3a3660971c809698535d64ebfefc0f357408535c509f47bcac；全部科学source、reference、参数、计数和2e-12容差保持原样。

## 实际证据

- 64个profile：8个风险参数×2个价格×2个clock×2个coupling；每个profile含9个完整策略、34条完整路径。
- 合计872记录、3226数值比较、1788布尔检查、2176完整路径；失败列表为空。
- 原始与potential变换后的严格实际float argmax均匹配对应完整路径oracle；记录中的原始/变换后策略regret均为0。
- 科学reference使用独立70位mpmath；root完整读取2361161字节JSONL，用100位Decimal重核每个存储actual/reference差、计数、predicate、唯一身份、源码/协议/结果绑定，全部一致。
- 所有数值项的最大重核误差为3.913147706245233e-15；CE平移误差最大4.440892098500626e-16。前者由shifted log-moment项给出，不应把不同指标混作同一CE误差。

完整CASES.jsonl以311320字节gzip保全。压缩前后逐字节相等，原始SHA256为e44b33d7b823d8a85fe0e6c7217c0d462a20a6cfe9b85d42694ee3bc6c5b8d0a；gzip SHA256为78dc4e2607f974987f6e209b844d2d821d4f7d0316184ec5fa5275f47faf4573。ARCHIVE_MANIFEST.json列出全部原始小文件及完整压缩日志身份，ROOT_READBACK.json保留完整读回结果。

## 这次修复解决的数值问题

风险0使用精确有理均值后一次舍入；小风险用中心化expm1/log1p，较大跨度用最小支持点作pivot，直接保留CE与log-moment。因此可在U表示饱和时仍比较真实CE。

实际饱和例的potential为65，两个变换后CE为64.25和64.25000095367432，差为2^-20。风险1、2、16时两份U已分别同为1、0.5、0.0625，U反解各有两个定义域错误；风险16时普通moment也均浮点下溢到0。直接CE和log-moment仍保留差异与次序。这些不利的U表现是原始记录的一部分，没有删除或抹为0误差。

验证也覆盖精确概率归一化、total variation敏感度、非零terminal误差、有限时域传播，以及p=0/D=0原子仍须完成物理合法性检查和10种拒绝输入。当前结果对应已登记有限law；全admission域的统一libm包络和真实未知生成law误差仍由各自条件决定。

## 真实运行费用与环境选择

原科学执行于15:51:45.638712–15:51:49.407862 UTC（纽约10:51），外层墙钟3.772031秒；child user/system CPU为1.708376/0.251556秒，峰值RSS18512KiB，exit0，未超时，源前后相同。没有模型、内容、encoder或fit调用。

先实际优先使用了普通HeptaRuntime Colab CPU环境探测：真实Python3.13.18、mpmath1.3.0，CPU/AS约束读回正确，但原冻结科学版本要求Python3.12.16。恢复的primary恰好满足原版本和路径。f408ad6f在科学执行前保全这一fallback决定及完整Colab stdout；原科学协议不为迁就环境而修改。

Colab的collect内容哈希错误和release状态在独立runtime lane继续处理。它们不改写此一次primary科学运行，也不被当作872已在Colab执行。执行前旧工作目录缺文件的一次只读preflight失败亦单独保全；随后从已fetch的不可变对象在新稀疏worktree恢复并核对13项绑定后才启动科学进程。

## 接续训练与推理

该数值基础可支撑proper CE critic和按global risk clock的Bellman备份。下一阶段的小head解析gradient/Hessian拟合采用独立冻结协议；经验优化误差、统计law误差、状态覆盖与真实媒体质量分别计量。实际多模态训练和适应策略的质量/总成本收益继续依赖生成器、数据与decoder实测。
