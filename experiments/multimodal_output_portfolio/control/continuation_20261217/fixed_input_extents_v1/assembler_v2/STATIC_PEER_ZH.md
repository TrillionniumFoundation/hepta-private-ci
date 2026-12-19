# Assembly V2 显式 e052 恢复映射：独立静态审阅

结论：PASS_STATIC_WITH_ALL_ACTUAL_INPUTS_PENDING；本增量未见静态阻断，当前模板仍不可派发。
只进行原字阅读、文本双向差分、JSON与hash核对；0候选执行、AST/import、H、网络传输、模型或ref操作。

## 1. 精确原件与差分

| 原件 | Git blob | 已读范围 |
|---|---|---|
| assembler V2 | 6f37bcaa341c9bfe331e215e1336d821410cb1b3 | 全文564行/34666 B |
| protocol | 5ee6af80bad66f58a2d3927808ed8b6c293e68d6 | 全文68行/7099 B |
| exact delta | 6ecc5a4d5b98d96a6446d850d3f2e6d2ec646e02 | 全14替换与67行新增函数 |
| model binding | 60ecd2ad8d442049d5a9006305230965c395bf3c | 全字段106行 |
| EPIC binding | 92ff5f4684f9b2713f29434554b5e4b7d0d23751 | 全字段118行 |
| process template | 65a933a1bc8d51b3eb9875dacc9d0bf9a6ac4b2a | 全字段28行 |
| create-only input | 735a77cf7543117ee7fe2ff70ee14e44dd523898 | 全content、path |

源SHA256 f155d061a70a993ce2f3d045bb626ff611276671fe5659e3d101647d4e616e89，与argv和create.content逐字匹配。
从本轮前已完整审的eed59原字独立逐项替换，再插函数，得到V2全字节；按实际位置逆操作也逐字恢复eed59。
14项各有唯一原匹配；删除旧check_http行后在非e052分支原位置恢复调用，没有移除其他块的HTTP门。
源本体由27812增至34666 B，读取自身bound由32768改65536是必要输入容量修正；未改全文件FSIZE、内存或时间限额。
旧peer538617与旧source保持历史身份；本peer仅覆盖本次明确映射及其在原完整组装路径的接线。

## 2. 原失败被保留，唯一来源替换闭合

已实际重新核model binding中phase4的status原text逐字等4cc2d15961151aea4ff1517a108fbb1873466d6b。
此前已完整读取的原receipt422616efeeeaadcdf25929e670e2baa51a190b0d，其40425 B/SHA3669d01d…与本次硬编码和binding三元组完全相符。
旧e052完整spec、15个其他完成row、7MiB写入/未盘验及failed/2不被改写；旧partial只在审计字段保路径，绝不开它作输入。
load_phases只有该固定e052可离开原check_http：还须固定phase4/实际status/receipt、complete=false和7340032/partial未核。
任一另一缺块或失败row仍被原完整门拒绝；model选中集合必须精确为原133个canonical extent减e052。
EPIC集合仍是原173个、phase10–20且recovery=null；没有把模型恢复规则泛化为视频失败容忍。

新增load_e052_recovery要求新job与九原phase job不同，实际正常H succeeded/0且完整durable、不cancel/timeout。
恢复source固定1bf7fc3aad9ee72195bfeea95262d04b06e2fed4及d609a9…；本轮重读其完整172行来核字段真实产生路径。
source/producer/helper/plan/prefix/binding以及旧failed三原件逐个实际read_small/hash；原旧status/receipt/record身份须与missing链相等。
实际rec必须单块e052、完整8388608 B、无旧partial读取/复用/修改、无自动下一阶段/重试；这些声明不是孤立授权。
新HEAD、selected spec、独立record与receipt/evidence同时核等，再使用原check_http约束206、Range、强ETag/If-Match和完整长度。
新etag还必须与其他模型块同对象etag相等；随后原stream_input按新record.stat/SHA完整独立盘读，不能只凭complete=true。
ROOT仍需在派发前认证真实H原text与具体job来源；本地JSON/hash不是控制面数字签名验证。

## 3. 完整文件、原件和资源

chosen仅e052换成新恢复目录；canonical区间和总模型字节不增减；恢复额外8MiB尝试与旧7MiB失败成本分别保留。
新ordered_provenance将该块标recovered_extent并带原失败/新成功receipt/status/record；producer_phases仍保存phase4失败。
全15模型或全16视频继续精确首尾连续组装、真实os.write计数、fsync→rename立即保真路径→完整再读最终hash/stat。
完整1488915288 B权重仍必须通过原LFS SHA；不以块完整或路径拼接替代最终全部资产身份。
metadata和helper末尾重读未减；只读旧源，不改旧phase4、旧assembly目录或任一旧partial。
900外层/840合作检查/1GiB/cgroup/CPU100/nice5、单件metadata256KiB和总1MiB均不变；未来能否在这些界内完成未知。
新增恢复metadata会增加实际占用，源不足即失败保全，没有截断、删原件或静默扩容。
硬取消仍可能缺最终receipt；最终对象record和所有原receipt都必须实际收齐才可接受。

## 4. 当前未闭合输入

request.stdin逐字等model模板，dispatchable=false；model phase6–9的receipt/终态和新恢复成功原件仍是显式缺项。
这只是候选冻结时模板缺项，不把后续未观察的H状态猜为失败或成功；当前peer没有重新查询H。
EPIC十一阶段也仍待全部真实原件；两种模板都不能直接作为实际process请求。
全源逻辑成立不等于assembly完成、模型加载、first12、64 encoder bank或自然训练通过，相关false字段保持。
后续自然bank必须另行适配assembly.v2真实16对象来源，不能伪装成旧单次GET成功回执。
