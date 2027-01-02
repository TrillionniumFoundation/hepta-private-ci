# 临时工作区重置与原件恢复记录

本轮本地执行环境先报告 reconnecting/offline；恢复后原 `/tmp` 内容不存在，持久 workspace 仍有历史文件。新的 `/tmp` 可用约5 GiB；持久盘剩余容量不足一次3.5 MB转移，故未继续向其写大文件。

## 已精确恢复

- 32条待发布路径元数据、16份新文件全文及各自创建Git blob回执从会话持久缓存恢复；全部长度、SHA256、Git blob身份相同。结果和脚本在重置前已创建远端对象。
- ACT R1路径更正完整原Library ZIP，3,518,598 B，SHA256 `c3aaed90f5a413994422b283c8be6a9145c395e962094481b79033d7ffb7a7d4`，87成员，完整CRC通过。
- artifact-selection20 R1完整原Library ZIP，279,486 B，SHA256 `6feeeb7c0b4d8b366ece611cfde90368cdae91cd024c5aa2e5a67dd65d0dff94`，68成员，完整CRC通过。
- native78原失败ZIP由GitHub原artifact重新取回，31,660,167 B，SHA256 `0a04c4e99a698e9a0f7eee2724f99a78811fc0a816a439d7d438229d3e6fa817`；830成员逐项CRC/长度/SHA检查。它是原run53306869636的已上传字节，不是新运行。
- 前述Library文件的返回版本属性与library-file-id已应用并读回。

## 未恢复的临时原件

根端selection capture九场景的原fixture目录、独立工具start/terminal本地JSON，以及根source-review R0/R1的独立工具回执文件，尚未在重置后的磁盘恢复。其原脚本、已生成完整结果、窄差分及原对话工具返回仍有记录；不能将恢复的结果文件描述成完整执行原件归档。

没有重跑原机械检查、科学实验、native或CI来填补这个保管缺口。新ACT发布绑定尚未执行，可以使用已恢复的同一冻结输入生成新的发布元数据。旧R0失败、旧未执行R1和已发布R66身份保持。
