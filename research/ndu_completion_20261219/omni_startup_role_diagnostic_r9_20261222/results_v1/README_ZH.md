# R9 启动来源观察：原失败和正常释放
固定源码发布 64a549e870526c4ee5cad937ce6beb2349357e2a；payload 17992 B / SHA256 8551c21976b17d59da17f336eefe073900a1201e555910f7ee1fa0a3bd7fa266。
唯一 provider job 8b63d016-6fd1-4ae6-bed3-545d08a6a3f8 实际 failed/exit1，run 控制命令实际 exit0。provider 收据区间 0.516901969909668 s，候选自计 0.28036937199999556 s；二者不是模型或内核性能数据。
## 已观察的首错
/usr/bin/python3 的 root-owned symlink 文本为 /etc/alternatives/python3。预声明解释器节点仅含 /usr/bin/python3、/usr/bin/python3.13，故有限链门抛出 ValueError: bounded_declared_link_chain。
保存了初始链接及父目录的 stat/readlink；未检查 alternatives 节点，更不能推断后续 target。
候选普通文件正文计数 read_bytes=0；这不包含 Python 启动、payload 载入、stat/readlink 或运行时内部工作，不能说系统零读取。
启动快照显示 sitecustomize 已存在，file 为 /usr/lib/python3.13/sitecustomize.py；本候选尚未采集正文/SHA、完整链接链、OS release 或包元数据，不能补填 R7/R8 的来源证明。
collection_complete、provenance_verified、production_admission 均为 false。候选模型/网络调用、依赖安装和安装树写入为 0；启动副作用未完整测量。
## 采回和收尾
三份声明 JSON 与 stdout/stderr 共五文件，均从同一 provider job verified fetch，长度/SHA 与原 run 表一致。正常 release H1a2a2587752-d253-11fef 实际 exit0、phase=released，1511/0 B 双 EOF。
前两次 fetch 的 ROG 目标父目录尚不存在，各实际 exit2/FileNotFoundError，原失败保留。独立元数据观察确认 absent 后只创建 owned 目录、取回同一 job 已有文件，没有再次执行观察或 allocate。
原 H 完整终态、双流、请求及私有字段保留在私有材料；本投影不含账户邮箱、endpoint、nonce 或能力值。
## 后继边界
下一源码可将已观察的精确 alternatives 节点纳入有限链，但仍逐层核实际身份，不推测终点。
完整有限计划应分别记录各声明角色的成功/拒绝，避免独立解释器假设阻断其他启动角色采集；期限、总读取量与来源门保持有效。
此处未执行修后版本，未授予模型加载或生产来源准入。
