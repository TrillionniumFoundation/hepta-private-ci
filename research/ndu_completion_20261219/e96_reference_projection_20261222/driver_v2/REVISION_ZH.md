# E96 driver v2：两处失败边界修订（SOURCE ONLY）

## 原件与改变范围

已发表 driver v1（8b90aaf74189fd984b40d1b2180ca60c366df0bf）及其缺陷原件完整保留。此目录是 create-only 后继；四核不变，七个 Python 模块仅 e96_input_io.py 改变。NPZ逻辑、旧64逐字重放、实际 hidden/W 绑定、32列数学、科学计数、三seed输入和输出形成均不改。DEPENDENCIES 继续绑定原源及 v1 manifest。

## F1：返回的解压字节

旧 next 固定请求131073 B，可能在 cap附近返回超出剩余数据预算的字节后才拒绝。v2 先算 remaining=cap−data_bytes；remaining≤0则拒绝，否则请求 min(131073,remaining)。每次实际返回先登记再判行完整性。单行131073探测仍在原数据 cap之内，不是额外配额。

finish 的至多1 B EOF探针单独预留、单独报告 attempted/returned；在调用前标记attempted。成功必须 returned=0。若返回1 B即拒绝并保留该字节计数；若gzip/footer异常，保留失败和attempted，未返回给调用者的内部字节不虚计为API返回值。

next/finish 首次异常写入failure；以后调用直接拒绝且不读取、不替换首错。9流数据总 cap仍176,160,768 B；EOF探针合计最多9 B；实际API总返回上界176,160,777 B。未增原数据额度，未声称限制zlib内部缓冲或全部解压计算。

## F2：原错误、关闭错误与计时

关闭函数先将fd从持有状态取走，再尝试一次close；任何close错误单独记 close_failure，不通过重试冒险关闭已复用fd。正常读取只有close返回且后置checkpoint通过才complete。

若读取或SHA检查先失败，再关闭失败，原错误继续抛出，event.error_type/error保持原错，close_failure保持关闭错。仅关闭失败时它自身是主错。无论哪条路径，嵌套finally记录wall_ns/cpu_ns。记录不把close_attempted等同close_returned。

## 有限资格计划与未闭合项

未执行的后继资格将显式覆盖 cap=1 的失败返回量、数据恰好cap时的额外EOF字节、失败流禁止再次读，以及“坏SHA主错 + 已实际关闭后抛出合成close错”的两错保存。只使用新合成fixture，不改真实原件；本修订没有运行这些例子。

AST/全文回读只能确认源码形式与身份；不等于资格通过、原64值可重现、E96新列已计算或全局NDU已改善。后继owner仍须独立冻结并经Root审核、发布及授权。原科学总预算、原始五门与first-feasible记录保持各自原契约。
