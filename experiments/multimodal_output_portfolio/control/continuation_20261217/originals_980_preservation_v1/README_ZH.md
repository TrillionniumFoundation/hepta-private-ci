# 前两次训练的全部 980 个已保存原件

本目录保全 typed-v2 与 completion A+B 两次实际运行的全部已保存输出：每次 490 路径，共 149,903,260 字节。按 SHA256 与长度去重为 405 份内容、59,739,360 字节；12 个唯一后继 checkpoint 使用与同一初始 checkpoint 的逐字节 XOR 表示。没有 F32 解析或模型重跑。

完整归档 13,453,361 字节，SHA256 `da20a8e66c8512a5e637827971d8b79934a4c07ca865117ef386fce0e98301e9`。ROOT 通过正常 H 分块读取后核了完整 ZIP、408 成员的 CRC、全部对象和 980 路径的原始长度/SHA；3,240 项独立数据核对保存在报告中。完整 ZIP 也已保存到用户的文件库。恢复后的同一归档与原 SHA 完全一致。

## Git 中的表示与恢复

正常 Git 连接器拒绝单次超过 16 MiB 的请求正文，所以同一 ZIP 按连续字节拆成两个普通文件对象；没有更换身份或改计算限额。`PARTS.json` 给出每段 offset/size/SHA/Git 以及完整 ZIP 身份。按序拼接：

```bash
cat ndu_training_originals_980.zip.part-01-of-02 ndu_training_originals_980.zip.part-02-of-02 > ndu_training_originals_980.zip
sha256sum ndu_training_originals_980.zip
```

先核完整长度和上面的 SHA，再读取 `INDEX.json`。`entries` 为每个原路径给出 run/path/size/SHA/object_key；raw 对象直接恢复，xor-initial-v1 对象与 `base_sha256` 指定的 raw 初始对象做逐字节 XOR。每个恢复后的原件均须再次核其长度与 SHA。无需运行包内的 Python 源、解码器或模型。被科学运行保存之外的外部输入、soft checkpoint、未保存反事实 payload 不在这个包中。

## 原失败状态完整保留

远端原 pack-and-upload 阶段成功生成并完整验证了 ZIP，但其 gh 上传返回 HTTP 401，原作业 exit1。`actual/` 保留当时的 receipt、verification、upload_intent 和 stdout/stderr，未重写成上传成功。ROOT 后续通过已获授权的正常 Git 连接器发布这两个文件对象；这是独立成功路径。旧报告中的 `git_publication_confirmed=false` 是当时状态，不能误读成这里声称整 ZIP 的单个 blob 已发布；实际发布对象以 PARTS 为准。

`preparation/` 保留冻结源、资源合同、作者检查和独审。此归档只闭合两次运行的已保存输出保全问题，不证明自然总体改善、全部反事实独立重评分或全模态基础模型训练已经完成。最新 root-margin 运行的 490 原件另有独立归档。
