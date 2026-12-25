# E96 driver v2 独立限定静审

## 结论与范围

固定候选：/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/driver_review_v2。SOURCE_MANIFEST.json 为 1989 B / 59b426ee5b5586707eb485673d7203e92ca3977b97bfb6bf2d0cb7778cc40bbe。已完整读取全部16 payload及manifest，重新核各文本UTF-8长度/SHA；其中7 Python的唯一操作性变更是 e96_input_io.py。没有 import、AST、资格、模型、梯度、LP或科学数据解码执行。
在本次 v1→v2 修订及原交叉审阅范围内，F1/F2 已闭合，未发现新的确定 blocker。此结论不替代尚未完成的有限资格和独立 owner/运行时装配审阅，也不证明旧64字重放或新32列可在现场完成。

## F1：数据返回上界与一次EOF探针

e96_input_io.py 的 Lines.next 第154–171行：先要求首错为空，再检查当前状态和剩余数据额度。第159–161行以 cap−bytes 限制 readline 请求，remaining≤0 时在读取前失败；实际返回量先记账，再核非空、完整换行、131072行上界及JSON格式。失败被锁存，后续 next/finish 在调用gzip前拒绝，且不改首次失败。
Lines.finish 第173–190行：必须已返回完整行数且未关闭/EOF/探针；第178行先记录 attempted，再只调用一次 read(1)。返回1B会留计数并拒绝；成功必须0B，才标EOF并关闭。若footer/关闭失败则记录failure，不能据已返回数据声称整体通过。
因此九流原数据额度仍为176160768B；单独明确保留最多9B的EOF返回探针，总API返回硬界176160777B。成功时九探针均返回0B。此界仅是API交回的字节，不是zlib内部解压/缓冲或CPU费用上界；协议与BUDGET已准确区分。

## F2：主错、关闭错和计时

ReadSet.read 第66–76行的 close_once 在尝试前取走fd，只尝试一次；close_attempted和close_returned分别保留。关闭失败写close_failure后抛出，不把尝试误记为成功。
第105–118行：原读取/SHA/checkpoint错误先成为primary并写error_type/error；finally若又遇关闭错，只在没有primary时才让它成为主异常。内层finally无论关闭是否失败都写wall_ns/cpu_ns。正常路径也只有close返回和后置checkpoint都成功才complete=True。
仅关闭失败时它自身保留为主错；读错加关闭错时原读错继续抛出而关闭错独立留存。失败close不被重试，避免复用fd被误关闭；这项设计没有宣称失败close必然完成了内核关闭，owner仍须正常回收其所属进程。

## 字节差分与继承范围

已将 V1_TO_V2.patch 的每个 hunk 按实际旧全文、行坐标及旧/新长度检查并重建：e96_input_io.py与DRIVER_ZH.md均精确等于当前候选。patch 9180B / 178c8a591686798e4daed8ca76b9814e0a897054da3d1cc7ffdd43a8570ef6b8。
e96_arrays/e96_model_inputs/e96_work/e96_io/e96_fit/e96_driver六执行源和 INPUT_PLAN.json 与此前独立完整读取的v1逐字相同。NPZ门、旧切片/hidden/W绑定、实际模型恢复、科学计数及三seed输入没有因本修订改变。
修改后的report增加数据/探针/总返回字段，保留原 returned_decompressed_bytes、raw_cap、eof_verified、closed等消费者接口；主driver仍消费完整报告。四核数学没有重新运行或替换。
已有v1独审原件继续保留；其F1/F2是源码边界发现，不是已发生的E96模型运行失败。新60例资格与owner在本报告中仍为未审/未执行；后续按其最终冻结原件另审。
