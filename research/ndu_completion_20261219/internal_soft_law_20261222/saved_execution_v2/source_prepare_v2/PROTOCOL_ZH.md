# Saved consumer v2：固定32文件字节物化

唯一作用是把已停写 saved_execution_source_v2 的32个 UTF8 原文本按固定 map 创建到新目录。consumer 原 v1 的失败及所有旧目录保留；本 H 不执行8例、3234行、资格、LP或模型。Root 独占宿主/H/ref。

## 固定输入与目标

- PREP：/home/qian-qi/.cache/ndu-internal-soft-law-282018167c22-v1/saved_source_prepare_v2
- TARGET：/home/qian-qi/.cache/ndu-internal-soft-law-282018167c22-v1/saved_execution_source_v2
- OUTPUT：/home/qian-qi/.cache/ndu-internal-soft-law-282018167c22-v1/saved_source_prepare_result_v2
- PREP 仅两个文件：materialize_sources.py 与 SOURCE_BUNDLE.json。
- TARGET、OUTPUT 必须原先不存在；拒绝已有目标、非普通文件、任意链接或清单外名字。不得删旧目录/覆盖/自动换 key。

Bundle 458339 B 含完整 map 11174 B 和32原文本，总目标 416824 B。每项名字、顺序、目的路径、bytes/SHA/blob 均与 map 全等；JSON 重复键、缺项、额外可歧义字段继续拒绝。只解析 bundle/map 元数据，不解析候选源内容。读取输入 self/bundle/解释器首末身份，32文件即时/末次全读回，目录完整inventory仅允许这些单链接普通成员。

## 最小差分与预算

直接父为 saved_source_prepare_v1/materialize_sources.py，blob7ad5039ade5a5ace24098d6927be880b775309f3。新脚本3hunk +7/−7，双向精确重构：只换3路径、bundle/map完整pin、3处总字节。名字名单、create-only/write/read/cleanup/finalization 代码不改。

保留60/45/55秒、128 MiB、CPU100；固定 /usr/bin/python3.14 的7477160 B原SHA不变。read门80 opens/256 calls/32MiB，write门35 attempts/128 calls/2MiB，目录fsync8。唯一已准许源单件例外仍是原 CONDITIONAL_Q32_RESULT.json 恰80492 B，完整pin和固定目的路径约束不变；其余源65536 B，单报告1MiB。

正常read opens 72 = 3输入首读 +32即时读回 +32末读 +3输入末读 +2报告读回；另34次write-open、4目录fsync-open，总110个显式os.open。普通完整返回加EOF时144次read；实际短读仍在256调用硬门内。即时读回是原单独read fd；没有新增一轮中间读。

保守读预约/返回界：
2*(14752+458339+7477160)+2*416824+2097152+80 = 18831382 B < 32MiB。
正常源+RESULT上限+MANIFEST上限 = 1465656 B < 2MiB。相比v1只增加7550 B读上界、1805 B写上界，无帽或计数扩张。

## 失败边界

原部分文件、首错、final_errors、cleanup、读写预约和返回账完整保留；没有自动回滚、重放或删除。late FINALIZATION_FAILED 仍只在剩余原帽内尽力创建、全读回；不能保证资源完全耗尽时落盘，H必须非零。Root须核收本次真实RESULT/MANIFEST和32文件，才另派独立consumer请求。

新materialization、8例和saved-law实际槽均null。源-only交付不把字节物化或旧资格当本次数值通过。
