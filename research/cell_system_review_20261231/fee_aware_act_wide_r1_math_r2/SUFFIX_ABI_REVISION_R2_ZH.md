# Suffix R2：实际 borrowed ABI 的两项执行前修正

R1 后缀封套仍未执行，并保留原 Library。R0 超时和完整8436行原字节不变。本修订只更正尚未执行的三个 ABI-only 预期及唯一 alias 的可实现共同内存，不改 bigint、limb、oracle、panel 原源或 kernel。

固定官方来源：TrillionniumFoundation/Hepta@dc7c2d68440cc030426054e19665b6f20a85290a，hepta/hia_native_byte_abi.py，实际Git blob 1c5e935b9544f824b1f589c36d34c8bf8a3aadce，6602字节。该文件完整原文已读取；树闭包未截断。ABI_EXTENT=1、ABI_ALIAS=4，_reference_emit_wrapper 失败路径返回 status<<32，不进入 Core 或写 caller 字节。

因此两个 extent 行的完整原生返回字为0x0000000100000000，alias行为0x0000000400000000。成功96及Core拒绝0xffffffff/uncertain0xfffffffd仍在低32位、ABI status0。新证书分列abi_status、core_entered=false和完整u64十六进制，不把ABI错误统称1，不能忽略高32位。

原alias宣称source_offset0、output_offset8，source32/output96，重叠24字节。原独立生成的output_before前24字节与source[8:32]不相等，不能同时物化。R2只在input binding显式调整最后ordinal8632的output_before前24字节，使之等于source[8:32]；后72字节保持原pattern。完整104字节shared_before=source+output_before[24:]，两loan分别精确取[0:32]及[8:104]。输入magic/version/q/fee不变，所有指针均须在实际分配内；不用伪造地址。共同extent仍97，此alias在各loan合法长度下必须得到ABI_ALIAS=4。

末行origin保存104字节共同before的完整hex。独立merge检查两切片与source/output_before相等，并精确区分2个extent/1个alias返回字。其他8632行不改，尤其原8436 prefix仍从旧原件逐字保留。

新增后缀仍197行，194+194参考调用、3 ABI-only；CPU45/50、wall60、outer75、AS1GiB不扩。原32helper及CFG结果只读复用，旧8437 bigint/8437进入但8436完成limb成本仍保留。面板输入字节重建明确计一次，不算重新拟合或新数据。

这是执行前真实接口纠正，不将未执行R1称为失败或已通过。新的R2精确请求/环境绑定须冻结后一次执行；当前0dispatch。后续native仍全8633独立执行，不能继承数学结果。

R2协议以原R1协议8851字节/SHA256 1bdffd3e32e39d9f65d1a542cd685f16c9b6fb1999c66ed492c762f901d387cf为唯一父，只更新操作目录/身份、新driver与merge/plan/diff字节pin、协议schema，并显式加入这两项ABI约定；所有23个原输入中除新控制driver外的22件保持原字节。源原始11件完全不变。当前本地offline，完整字节材料已Git保管；恢复后将以原R1 Library为基底材料化并逐件核验后才构造实际请求。
