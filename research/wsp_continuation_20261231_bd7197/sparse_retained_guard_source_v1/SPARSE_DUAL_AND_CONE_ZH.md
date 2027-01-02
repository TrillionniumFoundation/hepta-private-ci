# TRAIN30：释放错误保护后的稀疏负上界与非负锥

## 1. 已观察结果与本稿范围

原 v1 在独立输入角色校验处拒绝：实际三类是 8 条 selected_static_truth、90 条 correct_static_old_sign、256 条 dynamic_old_sign，当次没有 baseline KKT 重核或新 LP。v2 仅修正角色及新执行身份，保留原输入、目标与求解器。Root 已核 H 作业 1a2d6850b64-2493-1e81 为 exit 0、完整持久及最终控制门通过。

新结果是 hepta-private-ci blob 2ba88780bc43ec8d7e2636b5020178366939ea99，24970 B，SHA256 1d6fc80f1351ea7306fb45d02ae5b2f63c40e2725f6bcf7099cf2228cdc76a55。PAIR_RELEASE375 释放固定四条近镜像 wrong guards，共405个LP行；WRONG22_RELAX357 释放既定全部22条 wrong guards，共387行。两臂仍只优化原30条未保护 TRAIN truth；释放行的标签没有加入目标。

本稿作者只对保存 JSON 做结构及字面相等检查：两臂上下界的规范有理数字符串完全相同，去掉变更域中的局部索引后，13项正支持的 origin、原索引和乘子也逐字相同。每臂20次迭代、16个完成步；原379行中仅157、158、215、216负。两次新LP、两次独立KKT、一次原baseline保存KKT重核已由Root执行，本稿没有重跑。

共同最优值的近似显示为 −0.02317554797483379990…；正式证明使用完整分子分母。独立小检查器只重核加权恒等式和预算上界，不求解LP，也不重复完整primal KKT。实际binary64后端资格仍为false；不得据理想仿射界声称C.score、ACT或完整轨迹NDU已被排除。

## 2. 稀疏支持的正确身份

原约束使用 c_i+A_i·a≥0，a∈R^12；truth行使用 m_r(a)−δ≥0。原索引400是TRAIN index109、row_id24020109、label−1，其乘子精确为1。

| 原索引 | 身份 | TRAIN index | 原角色与动作符号 |
|---|---|---:|---|
| 1,2,3,6,7,8,11 | a_j≥0 | 不适用 | 七个非负系数 |
| 27 | protected_24020014 | 14 | selected_static_truth，+1 |
| 173 | protected_24220062 | 190 | dynamic_old_sign，−1 |
| 177 | protected_24220066 | 194 | dynamic_old_sign，−1 |
| 190 | protected_24220079 | 207 | dynamic_old_sign，+1 |
| 233 | protected_24220122 | 250 | dynamic_old_sign，−1 |
| 400 | truth_24020109 | 109 | TRAIN label−1 |

五条保护按已有TRAIN分组均为正确保护，不在固定wrong22中。证明只使用其原c/A和固定符号，不再次选择或读取标签。预算行12、其余保护及全部finite-halfword-hull行的乘子均为零。

这些行构成充分排除支持，不是IIS、最小支持、必要解除集合或最大可纠正子集。正乘子不意味着每条行分别必要。局部index随删除集合变化，必须使用original_index映射。

## 3. 无预算单样本恒等式

设J={1,2,3,6,7,8,11}。五条保护为g_i(a)=c_i+A_i·a，乘子λ_i>0；非负行乘子η_j>0。写m109(a)=b+v·a，保存共同上界U<0。需要独立核验：

v+Σ_i λ_i A_i+Σ_{j∈J}η_j e_j=0，
b+Σ_i λ_i c_i=U。

所以对所有实向量a恒有

m109(a)+Σ_i λ_i g_i(a)+Σ_{j∈J}η_j a_j=U。  (1)

只要五条保护和这七条非负约束成立，m109(a)≤U<0。原全部非负域满足它，因此错误22保护并非全部障碍。该上界不需要预算和finite hull；单独增大母锚预算、删除其他无支持错误保护或放宽幅值上界，不能解除109的排除。

“单独”要求old48字、固定表示、五条c/A、共享12系数参数化及这七个符号约束不变。改变old48或五条保护margin会改变(1)，属于新域。

已有完整primal/dual KKT还给出δ=U；已验证primal点的m109≥δ，与(1)合起来给m109=U。小检查器不读这个primal点，因此单独验证的是上界，不重新签primal可达性。

## 4. index108的预算传递

保存的108与109不是精确镜像，不能把差异置零。令
m108−m109=d0+d·a，B=4−old_cost，w_h>0，
且a≥0、Σw_h a_h≤B。则

m108(a)≤U+d0+B max(0,max_h d_h/w_h)。  (2)

这是原非负预算的支持函数上界。检查器从已保存TRUTH解出两个signed affine行，保存d0、全部d_h/w_h和达到最大值的坐标。只有本次核出(2)严格负，才能把新的109上界传递到108；旧baseline的转移运行不是新U的执行记录。

(2)依赖原预算，(1)不依赖。扩大预算不能救109，但可能使此108界变松，这不证明108可纠正。原规则score>0判+1，否则−1：109的label−1允许margin0正确，108的label+1需要margin>0。严格负都足以排除；零界的解释不同。实际binary64还需另证全域误差，当前不签。

## 5. signed12必须使用真实绝对成本

不能删除a≥0后仍把Σw_h a_h当物理成本。canonical两行成对头的实际成本是

old_cost+Σ_h w_h|a_h|≤4。

原q非负。写d_ih=q_ih,+−q_ih,−，m_ih=q_ih,++q_ih,−≥0，Γ=99/(2^53−99)；将固定old24误差和required margin合入c_i。原非负域行与真实signed保护分别为

g_i^+(a)=c_i+(s_i d_i−Γm_i)·a，
g_i^abs(a)=c_i+s_i d_i·a−Γm_i·|a|。

有g_i^+−g_i^abs=Γm_i·(|a|−a)≥0。因此真实signed保护g_i^abs≥0蕴含g_i^+≥0。由(1)：

m109(a)≤U−Σ_{j∈J}η_j a_j
        ≤U+Σ_{j∈J}η_j a_j^-
        ≤U+B max_{j∈J}(η_j/w_j)。  (3)

a_j^-=max(−a_j,0)。若(3)严格负，可以在相同五条真实signed保护与绝对成本预算下排除整个signed12域。若非负，只表示该廉价界未排除，不能宣布存在可行点。

欲达margin ε≥0，必须Ση_j a_j^-≥ε−U。设M=max_jη_j/w_j>0，支持坐标的负部物理成本至少为(ε−U)/M。因此理想纠正109至少需要这七个坐标中的一个负；仅让其他五个系数负而维持这七个非负仍被(1)排除。这是必要条件，不是充分条件。

该结论来自已审原primary12_algebra的物理接线：old_cost以current与zero-q parent的old24有效差计算，w_h为该q对的两个正RMS之和；保护误差在signed域使用|a|。本小检查器不重建raw features，也不验证真实backend。完整来源引自原blob4e4436e3fc6d43cd90cf13d5e58c44da827592e9。

## 6. 最有区分度的下一修改

先运行廉价恒等式及(2)(3)，不增加优化。若(3)仍负，无需先训练便可排signed12。若它非负，下一新协议可保持old48、原表示、全部332正确保护、绝对parent预算和原30truth目标，只放开paired12非负锥。

精确线性化引入t_h≥a_h、t_h≥−a_h：
Σw_h t_h≤B，
c_i+s_i d_i·a−Γm_i·t≥0。
truth继续使用signed affine readout。该存在性与绝对值形式等价：正向取t=|a|；反向由t≥|a|及m,w非负得到真实约束。有限幅值应约束|a_h|，不能沿用只限上侧的旧hull。

此为25变量（12a+12t+δ），超出已审13变量LP合同，需要独立源/可行起点或Phase-I/对偶检查/资源审查。不能用原求解器偶然返回冒充。固定单一正交区虽可保持13变量，但只覆盖该区，且原a0未必可行；无计账遍历2^12个区不获授权。

若signed12成功而nonnegative12失败，可在这个固定目标/约束下归因于非负锥；仍需F32/实际readout验证。若signed12失败，只能说该域不可达，不能宣布belief/encoder信息不足。后续另冻24个自由posterior有效系数可区别paired readout限制，这改变readout容量，仍不是更换状态表示。硬正确保护、margin强度与预算也可能是障碍。

本次不添加22个释放标签到30truth目标，不用exposed64选择修改，不新生成样本/权重。理想有理可行、F32可实现、实际binary64分类、完整轨迹NDU四层分开。每正dual行不被称为必要/IIS。源码/协议完成不等于实际检查运行。
