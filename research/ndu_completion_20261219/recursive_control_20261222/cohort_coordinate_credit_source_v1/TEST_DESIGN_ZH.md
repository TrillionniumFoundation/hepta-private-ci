# 有意义回归源码与执行边界

状态：20个新Rust测试仅authored，0执行；492e两个原pure-helper测试原字复制，0重跑；75b原27个valuation回归保持原字。原41dd的38设计项仍是设计，不能与这里的测试数或实际通过数混同。

测试通过原公共API构造新私有Episode和completed primal；这属于将来正常门的fixture设置。新pullback测试不导入伪receipt、不改数值helper、不运行替代任意weighted primal。只有失效注入测试在cfg(test)可进入原private operation；所有positive charge仍交给原独占meter。

## 数值、身份、公开结构（10）

1. 原source/assessment canonical bytes、original value、forward调用计数不变；新费用进入同counter，只有1 issued counter。
2. y=0终点：F_m=E，对原Q48区间作独立2^16换算；所有logE credit为0，成本是相反区间。
3. y=-4终点：F_m=1/E，以独立整数乘法交叉验证倒数包含；logE为0。
4. post duration=0：原E=1但y=-2的B=-1，不能漏掉连续logE偏导。
5. 原行program顺序0,1,0：按原顺序保留per-row负成本、每组fee和C0前缀，公费只一次。
6. D1/D3：中间zero-hazard tick仍存在；root两条1/2边用独立整除比较，post/incoming对原边接合；1/1 Still边不改变传递量。
7. 两hidden outcome/next labels共一个公共Done key：同program与相同单位credit，不把hidden标签切成公开可选节点。
8. mass65、不整除均值：原额外均值宽度保留，unit credit用真实1/65 floor/ceil；没有Q32概率tick替代。
9. 新reference总量N+2K+4G+A+1逐项接合；units/scope/authority保留。
10. 当前合法11tick窗口可用，不错将单post的9tick门扩大为整个cohort门。

## 原owner/预算/失败保留（10）

11. 未prepared source：NotPrepared，credit不启动、无数值、账户拒绝。
12. source已有但primal未完成：ValuationIncomplete，source保留、credit无receipt。
13. 成功pullback不可重入/重置，旧成功历史保留但原owner吸收新错误。
14. 私有reference帽注入：整体预检在binding/数组复制前拒绝，原primal不改。
15. 原账户额度只剩1：entry准入但1024 binding收费拒绝，未新建额度，首次rejected_units准确、再次调用零新增费。
16. 首个local返回后的normal checkpoint Err：完整原arithmetic、A/B、mean/logE留存，complete=false、无receipt。
17. 同位置panic被catch：同一完整前缀保留，credit/owner Unwound，账户OperationGuard首错封闭，再调用无工作增长。
18. edge返回后checkpoint拒绝：exact ratio、contribution/after保留，后续terminal尚未运行。
19. 最后checkpoint拒绝：所有行均可complete但成功receipt仍None。
20. terminal返回后checkpoint拒绝：net/gross/负成本、fee和C0两部分和全保留，行complete=false。

测试中的reference-budget重复fixture只在将来测试进程中建立两个独立测试账户来定位边界，不是production新预算或旧episode重启。不存在本轮实际测试结果文件；STATIC_REVIEW.json仅文本/pin/patch/模块接合，不是Rust编译、类型检查或数值资格。
