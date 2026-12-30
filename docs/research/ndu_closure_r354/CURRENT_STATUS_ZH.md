# NDU 输出组合：当前闭合账

本账以已发布研究提交 fc1eace83d378bed66a7258ec59dfc91b5dba84d 为证据基准。整体原目标仍有未闭合项；各行只按明确范围报告。

## 已完成并有原件的工作

| 事项 | 已完成范围 | 实际证据 |
|---|---|---|
| 生产 owner/manifest/pipeline/Bellman 修复 | 七文件生产分支完成 scoped gate、fix/fmt 和最终源捕获；PR8844 ready，尚未合并 | head8b7ff5a6054a2468959df9dde3993e998a56d948；Bellman120通过；历史304通过/2跳过与其重叠，不能相加 |
| R350等真实半径比较 | 完整80参数encoder、五根、全20控制支持差距的固定16提议 | 64 NN/forward、320根；32 context/16 split joint相对遗漏分母全部严格正；负的旧训练排序仍保留 |
| R353真正初态基线 | 8个原theta0直接初态，复用同q并计算完整Gamma | 正常Colab已收集释放；64 context中32严格正/32未决，32 split中16严格正/16未决；18880项独立保存检查 |
| R349 V4及原E0负例 | 归一化、矩形权重与同law配对界；原E0下可实现负角点 | root.1共有图可转移正下界；四组root.0鲁棒下界仍负；完整88调用和10221项保存有理检查 |
| HIA risk_weight7 | 新直接除法组合叶实际进入原same-forward/pullback | 43 raw＋22 live，560 RNE；独立16092项保存检查；全部原值、拒绝、页与MXCSR保留 |
| 四模态content→初态入口 | 默认分支与新初态分支全输出一致 | 26对输出逐字相同，85原参数＋8初始化器参数不变 |
| image/speech内容NDU梯度 | 真实重建损失经原NDU到新W/bias和原input/body/decoder | 317 Tensor完整回收，4836项独审；4个新增梯度Tensor有限非零；私有原件Library版本0 |

## 当前阻塞与下一次可验证闭合

| 标识 | 仍未闭合的具体问题 | 当前动作及闭合条件 |
|---|---|---|
| R353-CLOUD | 新重新居中任务的云执行状态未知 | 唯一normal execute/inspect均RECONCILIATION_REQUIRED/FileNotFoundError；查原phase、原worker和同一remote_dir，取得科学终态或严格未进入证明；不重派未知执行 |
| R353-RECENTER | 初态包围中心偏移是否造成32/16未决 | 原P160/Gamma保持；40根×64步、8 forward源码和normal plan已封存；待上述原执行状态与完整结果回收 |
| R349-EPLUS | 原E0不足以证明三个真正正的root.0差值 | 新E+=E0∩24指标事件；联合失败界624e^-10<1/32；32根端点＋52配对传播源码已审，正常Colab owner正在接合，尚无新数值 |
| HIA-ERROR | 内部异常的str失败可能替换主异常 | native.py/node.py最小保首错修补及固定纯异常检查菜单正在制作；不重跑已通过数值菜单 |
| MEDIA-UPDATE | 新初态尚未经过真实参数更新 | 当前W=0、state=0.5、raw-input初态分支Jacobian=0；需固定更新菜单验证同内容NDU变化和内容敏感初态 |
| MEDIA-TEXT-VIDEO | text/video只完成前向一致性 | 需明确合法内容损失/公开信息边界，固定同图反向与后续质量菜单 |
| JOINT-OBJECTIVE | 四个旧独立请求未组成共同多模态目标 | 冻结共同条件law、语义任务、质量单位、状态、deadline/STOP、完整费用；真实质量接入动态控制器 |
| PHYSICAL-COST | 声明tariff尚未对应实际物理成本 | 独立测量生成/采样/采用成本并绑定目标；不能拿structural Work当CPU价格 |
| HIA-ADOPTION | 有限叶资格尚非生产全节点/训练采用 | 保持同tape/同Work/真实source及profile身份，验证下一请求消费；主机transcendental、矩和Torch仍在 |
| REPO-COVERAGE | 全仓当前语义覆盖未完成 | 固定85f378d快照审计所有剩余canonical代码；按SHA继承确已全文读项，并独立列后续main漂移 |

## 路由和保存边界

Colab最近一次readiness三账户可用，Kaggle三账户HTTP_ERROR。R353新任务已获得并使用正常tomas CPU600私有plan，随后返回未知执行状态；不能将本地H0当科学H0。当前retire-private-stage-absent只支持旧60秒profile，未调用，也未修改profile绕过此限制。

R354完整私有档案为 R354_Observed_Content_Initial_Actual.private.tar.gz，15,474,555 B，SHA256 0f4de7d3c552f45597f68abc161c5b1ddda890d8b5853055670330bfa3f7bb72；Library ID libfile_fde3_f-e8d8c8cb973481919c25fb13297039aa_8da960a3c0b48191a74898256d846263。Git包含非私有审阅、源码、汇总与身份。

PR8832保留draft；PR8844实际open、draft=false、merged=false，最近API mergeable=null。没有把无workflow或未知mergeability写成绿CI。研究与修复各自原件继续保留，未安排小时续研或凑时长实验。
