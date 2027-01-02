# 原 Copy5 上的可选精确前缀归约：预声明协议

## 1. 范围与原件

本轮在原四个 durable process（controller、decision、image、video）实现上增加独立的纯有理证明门。image 仍由原 ImageChoiceAdapter 在 learned/copy 之间切换。没有加入第五个 process，没有改原目录、费用、32 操作帽或任何旧实际执行源。原 Copy5 已完成的15→5支配、1次native、8次神经前向与23次owner操作均保持历史原件；本轮不重复它们。

原冻结165文件共1,200,597 B。SOURCE_FREEZE_V2原件42,621 B，SHA256=06ea3edd1f081ebec30244014a689cf8b5665cf7c2a1f51d9f369075d3c7ec1a；生产generation=66e07e276be6d8d93cf9979474d01056c0234a2180f5b539266de670caf3cd57。固定仓库ref=3513db35a4f91abf17fc1883e82f6083d9768e73，归档位于 research/ndu_portfolio_continuation_20261229/shared_capture_copy5_completed_actual_v1/actual_originals/science_repo/。

真实夹具来自原normal.sqlite3已提交decision snapshot的完整value和storage_proof_json，不是新的bank评分。原DB368,640 B，SHA256=a0514b23aa26b52b9f7af7c4df37df267ae5ffb113c58cfd4d22d2847e299871。只读提取输入29,753 B，SHA256=c2c9ef200562cc4182b4275462c2f221e825997e43397073333505eadfecc0f9；携带原value/payload/state/DB摘要。原DB提取前后hash不变。输入恢复阶段已单独调用一次旧validate_saved_cover；该纯读回不是本轮新门资格，0 owner实例、0模型、0 native。私有输入含配对行，不进入公开证据。

真实案例使用既有10原子、同cell、self-exclusion后的有限经验law。这里只核保存law的来源绑定和数学条件，不证明全21行银行由子集认证、不证明自然条件校准，也不把copy已知frame3称为未来内容生成。

## 2. 固定充分条件与回退

入口build_prefix_cover先执行原validate_cover，完整重建旧15→5 cover、原scope、15个计划和存储可行表，再验证新增源identity。传入15个计划须与原catalog的完整canonical字节一致。预算不再是原FULL_LIMITS、费用改变、原cover篡改、scope/proof/source不匹配，均拒绝，不授予删支资格。

原profile六个binary64 words、价格和delta=1继承。a=1+exactF64(rho)，并非先把十进制1.02舍入成一个F64系数。原fixed_problem给出d=1/(1+rho+lambda)、K=1/(1+rho-lambda)，0<d<=K<=1；beta*M<=1与R<=(rho-lambda)*M保证原合法盒内单调性、逆函数斜率界及盒不变性。同配对law、同计费时点、同8个generation slots；setup单独处理。

新增条件：每个配对video loss均<=1/32，不能用均值代替。k=0..3时delta_k=31(4-k)/256，预先固定一般时点界：
m_k = delta_k*d^8 - sum_{t=0..7} K^(t+1)*max(fee_full[t]-fee_k[t],0)/S，S=10^10。
此界来自同费用终值比较加逐槽费用扰动的hybrid比较，不要求中间差一直为正。四个m_k全部严格正才通过，不能事后换界。

旧图取floor(S*utility)。逐项核S*delta_k是整数，并直接核同配对原子整数终值差至少为该整数，故差值桥无需额外扣1/S。原native绝对值/未量化regret中的1/S项继续保留。

通过后，copy0..3→copy4为4条直接边；原learned5/absent5→同前缀copy接续到copy4，给出14条完整严格边。k=4接续增益为0，旧首段仍严格正。每边绑定原计划摘要；不计算或伪造被删候选值。

新增阈值、量化差或m门失败，返回KEEP_ORIGINAL_FIVE，保留原五个copy计划原顺序，dominance_edges为空。身份/原cover失败则拒绝；不能把不可信原件当有效五路回退。所有返回authority=DENY_ALL，live_owner_authority=false。

## 3. 图与未闭合执行路径

prefix_graph只复用原copy_graph.encode_group编码1或5计划，原native ABI、fees、profile、动作序列不变。新第四BIND绑定原状态图、旧cover、新prefix cover、scope、存储证明、完整catalog、evaluated keys和新source generation。1计划8个action records，5计划40个。图规模不等于实际native work或调用费。

不调用native，不按原55,810 work缩放，也不套未执行Decimal后端的9×283报价。单计划实际native work、outer setup root及proof-host定价仍空缺。旧tariff未对host证明构建/验证定价，本轮只报告host时长与明确工作计数。

真实owner接线还须同时派生审定：PrunedConditionalSelector/PrunedPaidDecisionAdapter的新value/schema/key规则、pruned_native的key/graph/interval检查、typed_wire payload schema白名单、source/objective/binding/storage producer资格、完整prefix proof持久化及恢复时同proof/graph/key集重建。旧nominal类/方法来源/source pins不能被新graph绕过。旧已提交owner状态只供只读资格，不回写。历史scope的重建不是fresh owner认证；图前三个BIND仍来自旧query/旧objective，旧scope还描述原five evaluated。因此本轮图只是新离线图资格；未来采用须新objective/execution generation及当前owner接线，不能只改第四BIND。8个action backup也不等于已发生8或9个scalar roots。

## 4. 22个固定资格案例与工作

执行顺序见prefix_cases.CASE_ORDER：
1. 原已提交law：新门成功且14边完整。
2. 同cover完整重建读回。
3. 成功图只编码copy_video4的8动作。
4. 合成边界：全部video atom=1/32，通过。
5. 合成边界：全部video atom=0，通过。
6. 合成边界：一个atom改为1/32下一binary64 word，保留五条。
7. 合成边界：全部video atom=1，保留五条。
8. 第7例回退图保留原五条、40动作。
9. 改新m记录，拒绝。
10. 改evaluated keys，拒绝。
11. 错误新source generation，拒绝。
12. 错误旧source generation，拒绝。
13. 真实预算轴减少1，拒绝原full-capacity前提。
14. maximum_operations=31，由原PaidQuery构造器拒绝。
15. storage_proof_json追加空格也拒绝，保留原精确表示合同。
16. 原full-copy slot0 fee加1，拒绝原catalog字节变化。
17. 少一个物理计划，拒绝。
18. 改旧15→5严格margin，拒绝。
19. 换law lineage但保留原cover，拒绝。
20. 纯kernel假设fee翻转：full每槽R帽、其余0，至少一个m非正；不是原catalog，不产生执行cover。
21. kernel负费用拒绝。
22. kernel反向d/K界拒绝。

第4–7例是合成纯数值边界：原类、合法F64 losses、新有限law、重建旧base cover；不声称来自自然媒体/原bank。第20例只验证有理费用界失败分支，不把价格篡改变成合法任务。原query/catalog在所有例后再次核摘要不变。

预声明工作：22 cases；新cover尝试18，旧cover验证尝试17/完成13；另有4次合成fixture旧cover构建尝试/完成。新cover完成10，certified7/fallback3（含重建及篡改拒绝时的重复证明）；400个video阈值比较、400个量化配对比较、98条严格边。kernel尝试13/完成11，352个fee terms，44个margins。新runtime identity读取13次、52文件，字节数=13×四runtime源总字节。图编码2次、48个action records、60个terminal atoms。计数不符即失败，不改expected后重跑。

这些计数是明示调用/循环数，不是CPU指令数，也不穷尽旧函数内source read、catalog枚举和有理基本运算。host时间包含前后身份核验及全部旧/新证明。0新inverse、0native、0神经前向/反向、0owner实例；audit hook禁止进程/网络/SQLite/ctypes加载，导入guard禁止模型及数值包。

## 5. 冻结、资源与保存

新SOURCE_FREEZE绑定10文件：4runtime、cases、driver、wrapper、协议、BASIS、原freeze原件。runtime_generation由4runtime文件及固定原来源身份导出。运行前后核全部新文件、165旧源和原输入完全相同SHA。新目录create-only，ONCE先写，不自动重试。

候选与原science依赖导入前将pycache_prefix设为本次新目录内的不存在路径，并禁止写bytecode，避免读取旧源码目录的缓存pyc；身份仍以原.py字节为准。

run_once.py唯一发起一个-I -B Python子进程。1CPU affinity、线程环境1、RLIMIT_AS=512MiB；这不是aggregate cgroup RSS硬帽。driver60秒alarm；wrapper最多等65秒、含subreaper清理总窗口70秒并报告ECHILD。无静止证明不宣称执行完整闭合。stdout/stderr/EXIT、case事件、失败/未完成工作、前后identity全部保留；拒绝或deadline不改门后重跑。

原输入、scope字符串及含绝对locator的REQUEST.private.json留私有Library包。公开科学结果不含law rows、storage proof正文或raw graph，只含摘要、固定非私有费用、有理边、编码计数和有限资格断言；公开包仍独立检查。模型/权重、媒体及旧SQLite不复制进新公开包。

命令模板：
python -I -B run_once.py --source NEW_SOURCE_DIR --basis-root EXACT_ORIGINAL_SCIENCE_REPO --input ORIGINAL_COMMITTED_INPUT.private.json --freeze-sha256 EXACT_NEW_FREEZE_SHA --output CREATE_ONLY_NEW_RUN_DIR

本轮只授权预声明的纯有理/编码资格，不升级真实native/owner资格。
