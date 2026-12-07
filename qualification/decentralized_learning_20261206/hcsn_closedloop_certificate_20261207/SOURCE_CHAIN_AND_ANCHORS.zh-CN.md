# 原始 NPZ、预先协议、capture anchors 与执行收据的来源链

## 这次补充解决什么

CAPTURE_RESULT.json 的输出 SHA 只能承诺已产生的字节，不能自行证明其参数/输入确实来自历史训练 parent，更不能倒称为预先冻结的输出承诺。本补充用另一份只依赖 Python 标准库的程序，从历史 NPZ 原始 NPY member 字节独立解码，精确执行 RN32，直接核对捕获的参数/输入 bits。它不导入 NumPy、模型或主区间 checker；不执行 forward、拟合或标签解码。

实际 job 1a24ed04094-e37d-165dd exit 0。18 个 NPY member 的原始字节已核验；795 个 selected 参数、2400 个 train_x[:4] 输入分量全部相等；2688 个最终状态 bits 与既有实际 native trace 相等。11 个 signed zero、normal/subnormal、ties-to-even 边界控件通过。内部 0.088021958 秒，外层 0.124982792 秒。

## 不同承诺的先后与作用

| 对象 | 精确绑定 | 作用与限制 |
|---|---|---|
| 历史 parent / data NPZ | commit 951e6f06b6b5a0595a3714df7767426f8e71c546 下的原 Git blob、原字节 SHA | 固定原 selected 参数和原 train_x。不能用新 capture 自报的 seed 替代这些字节。 |
| INPUT_MANIFEST.json | SHA be0f310e09a4e0b6056870dacfb83425162cef8830e1d62f082fe3f78660d99b；已在原 native 103 成员包和此前本地 delivery 中保留 | 枚举原始源、6 个 NPZ、TABLES、旧 kernel 协议；capture 和新独立检查均重新核对实际文件内容。 |
| CLOSEDLOOP_PROTOCOL.json | SHA 95d932d0f684718705ca74d831f4536d61edf01e9044ce5c638ec2da09eecf04 | 在本轮 forward 之前冻结12条原序列、6次plain/observed调用、参考模型、旧 frame SHA、检查规则及数值阈值。不是预知输出的哈希。 |
| capture.py | SHA 7b4875fdacb7c5271a037ebd24c62573eb9af21a96f6f8576f17a6614066d14b | 未修改原 forward/rate32/step32/solve32 算术；先验证 INPUT_MANIFEST，再读取 selected 参数和 train_x[:4]，复制 anchors。 |
| capture EXECUTION.json | SHA 42db1600eac58f8cf6d6d81720f54bb86abf2c3bb09444cb4453396d4a99fade | 原样保留 argv、returncode=0、source SHA 和新 CLOSEDLOOP_PROTOCOL SHA，建立协议→执行源→实际运行的记录关系。属于执行收据，不是硬件远程证明。 |
| 旧/新原 frame | SHA 都为 34277247af37732fdcf637e6671d46c9be00e0692918cdfdc579176d46353230 | 新的 3840 步必须逐字节重现旧 frame 文件；plain/observed 的最终 features/prediction/state bits 也必须相等。 |
| 新 CAPTURE_RESULT.json | SHA 747740bda2a0640c96d708fabb901215c79ec00091ed7eb9d6982d4a18c27fc5 | 运行后产生并冻结的 anchors / 原输出字节；主 certificate 与独立 interval replay 都重新核对该 SHA。 |
| 原生实际 trace | SHA ae97efda5ef180e907ea7d376d7b15331f8bdba3ebb5e12c1fce1f5e54d34b0c | 实际 Rust kernel 产生，之前已与原 Python source steps 逐位匹配。新锚点检查另核对全部 final_state bits。 |
| 独立原始字节锚点检查 | source SHA bede069b1fd706510098a4cee113d137f4bc08f76afdf6e7db560a45b7402866；result SHA 8040fb4c9fa972f71f2a3f7d95f423b4a3b552373adc9a907e9aa897a1db1c39 | 不信任 capture 自报的参数/输入，直接比较历史 NPZ 的精确 RN32 值与每一 captured bit。 |

特别说明：CAPTURE_RESULT.json 复用原 capture schema，其 protocol_sha256 字段仍指向旧 population kernel 的 PROTOCOL.json（SHA08fd1a72...）。新的闭环协议95d932...由外层 closedloop-capture-source01/EXECUTION.json 明确绑定。两个协议负责不同范围；没有把这两个字段说成同一文件。

## 精确 NPY → FP32 核对方法

检查器直接用 zipfile 读取指定 member，校验 NPY magic/version/header、dtype、shape、payload 长度及 C/Fortran 布局。实际18个 member 全为 little-endian binary64、C order。只选择 selected_input、selected_bias、selected_recurrent、selected_readout、selected_offset、train_x。没有读取 target member。

每个 finite IEEE binary64 word 解码成有理数 m·2^e。转换到 binary32 时，先按正数指数确定 normal 或 subnormal 格点，再对整数除法的商和余数执行 nearest/ties-to-even：

- 2r<d 取 q；
- 2r>d 取 q+1；
- 2r=d 仅在 q 为奇数时加一。

normal 的尾数进位、subnormal→minimum-normal 进位、正负零均显式处理；NaN/Inf 与向 binary32 溢出拒绝。整数不限宽，因此没有依赖宿主 FP64 cast 的舍入模式。实际795参数+2400选定输入全部对应；每个 member 的 dtype、shape、原压缩归档 SHA、Git blob、解压后的 member SHA和字节数保留在结果里。

final_state 比较只读取原 native trace 的 tick39，每个 seed / episode / cell 分量顺序明确。它不再执行已有 Thomas/interval 试验。

## 仍需明确的可信边界

本补充把原参数/输入/最终状态来源从自描述元数据升级为可回放的字节相等关系。最终 prediction 与 features 的原始执行身份仍由保留的原 capture 执行和 plain/observed parity 提供；本检查不谎称重新运行或另行生成这些输出。

哈希、Git object、命令收据、两实现对照都不等于硬件 attestation，也不能单独证明恶意远端主机诚实、编译器无缺陷或链上 PoUW 授权。本任务采用记录的执行环境作为可信计算基；原生与闭环候选均不授予 authority。新 root review 对这个范围作了独立审查。

本补充不改变原主/独立数值 checker、35成员闭环 archive、原103成员 native archive、任何模型参数、任何结果上界或受验 codex-rs tree。新增小型 archive 只保存来源补充的源、结果、原命令、stdout/stderr、收据及正式审查；原失败/修订历史不被覆盖。
