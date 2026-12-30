# 从浏览器控件转到 Android 帮助指令

[协议](PIXEL_PROTOCOL_ZH.md)于 63ca9be 固定。[权重与入口摘要](PIXEL_FROZEN.sha256)的模型版本为 [b4e817d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b4e817d74069e52bf91852bfb8467397f29054a6)。[数据说明](pixel_data_zh.md)和[汇总](pixel_comparison.json)给出了原件、校验方式、决策日志摘要和分项结果。原记录由标注者在模拟器上操作得到，使用的是公开重制版。开发分片的 18 个题面均未在九个验收分片中逐字出现，验收分片共 169 个不同字符串。模板、应用和控件词语会重复。

## 先看完整任务

| 读出 | 169 条整段全对 | 702 步联合正确 | 错提案 | 拒答 |
|---|---:|---:|---:|---:|
| HCSN 双状态及 θ 模态 | 108 | 625 | 34 | 43 |
| 精确记录已用短句编号的集合 | 108 | 625 | 34 | 43 |
| 同一分句规则，只知道步号 | 96 | 616 | 63 | 23 |
| 全文与控件的单词集合交并比 | 35 | 454 | 248 | 0 |
| 第一个可点控件 | 0 | 35 | 667 | 0 |

整条任务全对率 63.9%，每步联合正确率 89.0%。每一步都接收示范者走到的真实屏幕，错误不会改变下一个屏幕。首步 159/169，后续 466/533。61 条失败任务的首个错误中有 32 次拒答和 29 次错误提案。全部 702 个参考动作均为点击且目标可见。未检验输入文本、手势、出现操作错误后能否恢复、第三方授权或真机执行。

完整模型与集合的每一个决定均相同。与重置组相比，任务级两组都对 95 条，只有完整模型对 13 条，只有重置组对 1 条。对不一致任务做双侧精确二项检验得 0.00183，未做多重校正且模板并非独立抽样。**历史信息有价值，这次没有观察到使用 HCSN 和 θ 取代集合的额外收益。** 

## 权重从何而来

复用网页 Cell 的双通道递推、HIA Q24 算子和 HIA Core v9 评分函数。新增 [Android 读出](pixel_policy.py)，直接写入动词分段、常见菜单同义词和 14 个权重。前四项奖励规范化标签完全相同、两种词覆盖率和连续词组。其余项使用可点击标记、控件类别、菜单位置、短句相对步号、近期访问与原槽位。每个候选只保留得分最高的短句，宿主先剪枝，最终由 HIA 核验整数得分、唯一性与下限。历史重放只按过去屏幕推测已执行的短句，不能读标注动作。程序不含外部执行入口。

开发分片第一版 77/78，整段 17/18。唯一错误是同名的图标与文字位置不一致，保留该版未补丁。首次验收时评测器使用与策略相同的内部模块名，两个对照在导入前失败。提交 [091496f](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/091496f67bfbdd5aeed94fd2ebd19a17005ffc81) 只改内部模块名、文件显示名称及评测器摘要，三套权重不变。重跑后主模型 702 条日志逐字节相同，摘要为 52f13a6f72f19df129e59486d9322e27b32dcf15d1ab921f6704ca0b456f97e6。

事后按解析短句数是否等于参考步数分层，仅用于诊断。相等时整段全对 105/141、联合 527/566。不相等时降为 3/28 和 98/136。后续应检查隐含动作、多次点击与短句边界。不得把参考步数提供给推理程序，也不能把用这些错误修改的版本继续当成独立验收。

## 运行

在本目录按 [VM 安装说明](interfaces.md)设置 vm，令 data 指向十个原始 TFRecord 所在目录，logs 指向空目录。仅需要 CPU、Python、NumPy、固定的 HIA 依赖和 Linux x86-64 运行时。一次只使用一个策略进程内的 θ 实例。

~~~bash
sha256sum -c PIXEL_FROZEN.sha256
python -m unittest test_pixel_data
for m in policy set reset
do
  model=pixel_$m.py
  fingerprint=$(awk -v f="$model" '$2==f {print $1}' PIXEL_FROZEN.sha256)
  python pixel_eval.py test "$data" "$model" "$logs/$m" --sha256 "$fingerprint" --module-dir "$PWD" --module-dir "$vm"
done
PYTHONPATH="$vm" python pixel_compare.py "$data" "$logs" > "$logs/pair.json"
cmp pixel_comparison.json "$logs/pair.json"
~~~
