# 全部九份已验证训练报告的部署选择

本片为独立方法。原joint commit69dc71ead822d48c82151f353f67f1a420b070d4、训练checkpoint和原菜单结果均保持。核心源码blob8291eaaaa263c42af40d29202b1f7998be407e07在作者读取本次joint任何结果前保全。0模型/指标重算/银行/eval读取。

## 1. 固定输入

九行原序：0历史B；1 incumbent-static；2 incumbent-dynamic；3/4 trial0 static/dynamic；5/6 trial1；7/8 trial2。

报告含实际硬payload对应的CE点值C_i、递归NDU点值V_i、完整generator identity、mode、payload identity和固定kernel。原返回binary64精确转Fraction，并核canonical hex一致。训练合同、费用、数据顺序和bank SHA同源；每个static/dynamic对共享整个owner。

纯选择器核字段/相互一致性；caller另须从已准入原结果、payload和checkpoint认证来源。公开dict和owner字符串不是不可伪造凭据。本模块不生成或评分。

## 2. 原硬门不变

B=C_0，δ=2^-24。a_0=1；incumbent只在C_i≥B时可部署。

每个trial使用同mode incumbent。若incumbent C<B，原Phase I要求严格CE改善且改善≥δ，允许仍低于B的训练进展；否则原Phase II要求C_i≥B、严格NDU改善≥δ、CE不降。原hard_acceptance逐字复用，feasibility margin仍0。

令a_i为原mode门结果，E={i:a_i=1且C_i≥B}。B自身在E。未通过mode门的trial，即使超过B也不因扩大菜单而部署；Phase I低于B的进展也不进入E。

## 3. checkpoint和部署分别处理

原T不变：有accepted动态trial时按当前动态phase目标选（恢复CE、可行NDU）；否则选accepted静态trial最大NDU；都无则保留incumbent。各处原序最早tie。

选择器重算该规则，要求原checkpoint tuple=(原training-menu-index,原owner identity)相同。没有参数数组或写入接口。

旧J(T)={0,1,2}加training-final trial两mode，至多5行。原源码同时要求allowed、historical_feasible、accepted，所以E_old=E∩J(T)，不是只对final pair核CE。

新选择为argmax_{i∈E}(V_i,−i)。不增加质量、平均费用或eval次序。

## 4. 有限菜单定理

假设caller正确认证全部报告/owner，且其由同一预定训练合同产生，则：

- 0∈E，选择总存在。
- 新选择CE≥B，由E定义直接成立。
- E_old⊆E，所以max_E V≥max_E_old V。固定tie只决定identity，不改不等式。
- 原checkpoint输入已核为原T，原tuple返回且无参数写入，训练状态不变。
- 0在E，故新选择V≥V_0。

这是集合包含的完整证明，不需NDU凸性、树内随机混合或连续优化条件。源码返回E/E_old、两赢家和精确差供复核。

范围只限原mode门和CE共同筛选后的九个返回点值。不能说全部CE合格九行的无条件最优，不能称连续全局/理想实数或IEEE-outward/人口风险/泛化保证，也不保证严格改善。新owner若非原training-final，原eval不自动覆盖它；后续独立评估须另有固定协议。

## 5. 实现保全

select_all_nine(reports_tuple9, owners_tuple9, training_checkpoint_tuple2)不接eval、不导入模型/NumPy，不调用exp/C0或指标评价；六mode门沿原hard_acceptance，排序用精确Fraction。

caller先保存完整输入和源身份，再调用；完整返回先保存再检查/发表。新选择另存，不能覆写旧joint菜单/失败/成本。若部署，须引用所选owner真实保存checkpoint，不能误用训练checkpoint。纯选择算术不抵扣原模型成本。

## 6. 八项固定纯资格草案

五个成功fixture：非final静态优胜（旧3→新5，T仍4，差3/16）；同trial两mode均合格；高NDU但低于B的Phase I只保训练而部署B；精确tie取早序3；无trial通过时B回退。

三拒绝：一对mode owner不一致；eval合同；将新部署索引冒作旧训练checkpoint。

8调用、5返回、3拒绝；每次至多9报告/6mode门，0exp/codec/模型/新指标。全是synthetic二进制有理标量，不能声称真实自然图产生这些数。高NDU低CE故意检查抽象门，不证明这种差距实际存在。请求/返回或异常先保全再断言。尚未执行。

## 7. 源码依据

原joint packet6cf915bfae1b11905febb8907138763e649f71d9：
ntrain_menu.py SHA0193bf0ec8c9fb62d5945c1d8f91efd1e04f19f2a5ebdedd97e4ae2990094034；
hard_acceptance.py SHA922b5a24a5777ca690b2a76aebcc2db21b7e1b7c533028b20e241634c3cbcf12。
本包分别保存为只读参考和逐字依赖。差别仅是通过原门后的部署候选集合。
