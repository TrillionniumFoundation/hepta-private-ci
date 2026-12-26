# 自然共享头 direct edit 与完整硬目标接受合同

## 1. 只更新 head 的明确边界

此文件是新算法合同与最小接口，不是已完成训练。固定原 input/readout/physics、driver、actor、visible kernel、C0 和目标 law。新自然 core 中 head 不回馈后继物理状态；因此在严格只更新 head 时，完整可见历史、readout16、路径概率和 C0 系数保持不变。若更新 encoder/body/actor，该性质不再成立，必须重新计算整个图，不能套用本节的固定特征线性关系。

每个历史的 head 输入是 readout16 加偏置，共17维；同一输出列共享一个17维参数向量，所有权重/偏置维持原 \([-4,4]\) 盒。原头共有812736个F64参数。文本原输出257维，仅ASCII33至126参与missing位置argmax，其余logit不能被误作合法字符。图像/视频为tanh后RGB整数round，PCM为tanh后round至\([-32767,32767]\)。目标PCM仍可含−32768。visible位置只复制原输入，不能作为可编辑坐标。

必须复用 core3 已准入的 composed readout→head ABI；旧generic head域交集不是该组合域的替代接口。owner/tree/head seals绑定全部参数。不能把新head直接插入旧owner并绕过验证；实现选择重新走合法core，或另行冻结一个验证全部不可变输入、重算新owner/head tapes的head-only factory。后者目前没有被本文当作已实现能力。

## 2. 从目标整数到共享参数约束

对一个selected missing数值输出，给定目标整数 \(k\)，先固定严格内部的量化区间，再映射到pre-tanh raw区间。RGB内阈值是
\((k\pm1/2)/127.5-1\)，PCM内阈值是\((k\pm1/2)/32767\)。
在边界码使用合法单边区间，不对±1直接调用atanh。取预注册正guard，离ties和饱和端点保持严格距离；不能以实数atanh的返回值冒充机器外包络。

若第h个历史的增广readout是 \(X_h\)，其充分内条件为
\[
\ell_h^{\rm inner}\le X_h\theta_j\le u_h^{\rm inner},
\qquad -4\le\theta_j\le4.
\]
文本指定字符j的充分条件为
\(X_h(\theta_j-\theta_k)\ge m>0\)，对全部其它93个合法字符同时成立。
不同历史的要求必须由同一共享参数满足；不能拼接自由叶oracle的独立见证。
tie、sigmoid/tanh反演误差、原机器dot的舍入必须在实际硬生成中再次检验。

内条件不可行只排除该充分内目标。必要外放松的严格分离也只排除指定有限目标配置；两者都不能证明整个CE可行类为空。满行秩只说明无盒线性插值可解，不说明原参数盒内可达。外放松可行更不等于实际integer payload已经生成。

候选可选有限列/有限历史，预注册每列工作上限、目标码/字符、guard、解法和编辑顺序。所有LP/QP算术、失败前缀、完整目标与返回都计费。本文不复制另行开发的direct-head求解器，也不运行全PCM阈值表。

## 3. 由局部候选到完整CE与NDU

使用同一冻结输入bank、固定联合目标law和原价格，先无扰动实际compose，再完整decode/quality；只有这份原硬payload进入接受判断。平滑/Rao–Blackwell估计、连续head损失和量化内guard只负责提出候选，不能替代最终硬评分。

固定目标law可能有多个原子。每叶分别保存：
\[
u_h=E[Q_h\mid h],\qquad
M_h=E[\exp(-\eta(Q_h-c_h))\mid h].
\]
这里的 \(u_h\) 是当前自然C0定义要求的gross；如果实验另定义为terminal CE，必须另列目标合同，不能静默替换。当前单目标情形 \(u_h=Q_h\)。
完整外部moment为
\[
Z=\sum_i\mu_i\sum_h p_{i,h}M_{i,h}.
\]
head-only更新时 \(p\) 固定，故
\[
\Delta Z=\sum_i\mu_i\sum_h p_{i,h}\Delta M_{i,h}.
\]
这不是忽略路径：所有合法终止路径都在该总和中。只评selected叶或平均quality不够。

C0备份必须调用冻结的真实rho/cubic/tanh²函数，在原ContinuationBox单调准入内，按原current_fees语义逐层扣18单位；不能移入反解、换成external CE或重新插driver节点。自然初始base为静态6/动态7，emit9，每继续18；setup/copy按输入在根扣一次，对应静态15与动态16/34/52。copy-only属于另一个明确收费入口。

**充分的局部改善定理。** 在固定physics/policy/C0/费用和共同单调盒内，若所有叶 \(u'_h\ge u_h\)，逐层正子导数、节点action CE和context CE的单调性推出 \(U'\ge U\)。若同时所有 \(M'_h\le M_h\)，则 \(Z'\le Z\)，故外部CE不降。无需把C0信用误作物理概率。严格改善还需变化叶获得正物理/递归权重；forced/zero-support分支不可虚构权重。

这只是充分条件，完整候选可允许局部取舍并直接核整体目标。对非退化目标law，仅 \(E Q\) 增加不够：常数质量0.4改为等概率0与1，均值从0.4变0.5，但η4下CE从0.4降至 \(-\log((1+e^{-4})/2)/4<0.4\)。因此完整joint law、费用及指数矩必须保留。

## 4. 可执行的两阶段接受规则

保存不可变历史阈值 \(B\)、原anchor、同一comparison合同及预注册容差。所有候选先持久化完整参数、硬payload、逐叶Q/M/C0、所有路径概率、费用、NDU/CE及工作，再决定是否接受。

Phase I：若incumbent尚未满足 \(C\ge B+\delta_F\)，只接受严格提高完整hard CE且达到固定改善margin的候选。允许已接受点仍不可行；不能把这种restore进步称为约束成功。达到绝对门才进入Phase II。

Phase II：只接受同时满足
\[
C_{\rm cand}\ge B+\delta_F,\quad
U_{\rm cand}>U_{\rm inc},\quad
U_{\rm cand}\ge U_{\rm inc}+\delta_U
\]
的候选。若预先选择CE单调版本，再加 \(C_{\rm cand}\ge C_{\rm inc}\)。
不以NDU方向、光滑代理或局部KKT替代这三个实际门。固定次数内全部失败即返回incumbent并保留成本，不宣称一般不可行或局部最优。

每次generator改变后，另构造同代静态候选 \(S(\theta)\)。完整比较表必须列历史B、同代static及匹配训练static三行；后两者不得用于降低B。动态超过历史门但输给同代static，不证明继续/查询价值。最终菜单要预先包含这些确切候选，不事后只报告有利一项。

支持两种显式数值语义：合法实数区间时用candidate下界对baseline/incumbent上界；普通binary64时只比较保留的返回词并声明是机器报告门，不称为严格原实数或IEEE全图外包络。独立的hard_acceptance.py只实现这份scalar决策；公开dict不是不可伪造owner，调用者仍须核source/参数/实际payload/同bank/law/tariff/全部路径。

这是有限已暴露bank上的算法，不给样本外保证。目标只进入离线编辑与生成后评分，不能泄入部署forward。无517或新数据读取，无新模型调用。实际部署时是否取消floor是另一个policy/profile，必须在该新合同下重评，不能借旧floor结果通过。
