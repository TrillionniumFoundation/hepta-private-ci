# Startup V3 根审阅

日期：2026-12-22（America/New_York）。
本稿发布有限只读观察器；发布不代表它已经执行或来源已经验证。

根已完整审阅343行观察器、60行构建器、两份协议、来源绑定及原 V2→V3 diff。
固定30角色、声明路径集合、有限链接链、root所有权、不可组/其它用户写入、单硬链接及读取长度约束保留。
sitecustomize优先，python解释器最后；普通角色错误不会阻断其它独立角色，首错不能被后继成功覆盖。
deadline或总正文预算错误停止后续读取；可选角色只在初次lstat缺失时记missing。
原R9实际 failed/1 与已release/0不作更改；V3不能为R7/R8/R9补造其未保存的启动字节。
source provenance与production admission四个字段始终false。
观察器没有模型、安装、ABI、网络或显式执行sitecustomize的功能；预载Python副作用的完整性仍不由本观察器保证。

## 本次文档校正

原候选观察器与构建器的字节未修改。
PROTOCOL与EXECUTION_PROTOCOL明确了内部35秒从第一次观察器START起计、穿过cache exec共享；它不覆盖进入观察器以前的所有启动时间。
外层provider保持60秒wall限制；实际终态另核。
资源限额采用原合同字段max_artifact_bytes=134217728、max_output_bytes=8388608，不推断后者是三件artifact合计上限。
review/ORIGINAL_CANDIDATE_MANIFEST.json保留文档校正前候选的原身份；PUBLICATION_MANIFEST.json绑定校正后的5件正式源。
恢复说明保留：早期V3临时稿没有恢复其确切字节，本候选由精确V2与R9证据重新构建。

## 下一步执行出口

只有实际Git全文回读一致与ls-remote核对后，才运行固定builder生成一次payload。
builder只解析AST并封装源，不执行候选；随后独立解码核对源长度、SHA、全文和publication，再重建模板核对payload。
使用已声明的正常官方resource select/create/bind/submit/run/fetch/release路径。
新版本的provider key和UUID由原工具返回绑定；UNKNOWN只观察原身份，科学失败不通过换key重跑。
观察结果用于明确新profile的启动边界，不能称四模态模型训练、GPU kernel兼容或生产就绪。
