# Batch-slot V2 490 原件归档：独立窄审
## 身份与范围
审阅原包 0eb41dfdf54edc560213f39d237e0a967dfdd006：source 94136b3ab8dc6704c53c9e5c29c0c79c5ebc8f7b，373 行 / 18,703 B；父源 75cbc7443918b44b453accd63ffb87ddfd51e8f4。
完整读新源、合同、10 替换、PLAN、PROCESS、CREATE；独立读取原 manifest 27b09acbe7b081dee23363a7f89d95c3af121646。仅纯文本/JSON/hash，不执行候选、AST、H 或 ref。
ROOT 后继 source 32732f72780e4a64da25660e4e08310cb3e8d550，18,706 B，SHA256 c2a9f988c49aa2d5973de26e53b2b5a8b4a7c9a5b255814b0c8fc90bbb72f864；单 TASK 差 cf64adac3c131005f7431e1ee55b278104003a9e 另核。
## 结论
本次精确增量范围未发现静态阻断。10 处前后替换双向逐字一致，15 个原函数及两个类不变；ROOT 后继仅 TASK 改名，单替换正反恢复同一原 source。
489 manifest 项加 manifest 自身为 490 原路径、76,134,957 B；按完整 SHA256 与 bytes 去重为 271 对象 / 40,538,762 B。17 checkpoint 路径有 9 个唯一内容，initial 原字加 8 XOR；263 raw + 8 XOR + 3 元数据成员 = 274 ZIP 成员。
PLAN 全部 271 对象逐项映射到原 manifest，490 路径恰各一次；每件 bytes、SHA、representation、base 身份及尚未知的 XOR encoded hash 与源规则一致。以上是输入清单核验，不是 490 实体内容接收。
读取仍逐组件 NOFOLLOW、regular/nlink1、精确 size/SHA、stat7 前后核；去重发生在每条原路径完整读取后。ZIP 逐成员 CRC/encoded SHA、XOR 原 SHA 复原及全部路径映射均沿旧核，不解析 checkpoint 浮点、不调用模型或网络。
失败保留 partial ZIP/可出版的 partial index；只有完整 ZIP 复核后改为最终名字。170 秒协作检查/SIGALRM 与外层 180 秒、512 MiB、CPU100、nice5 保持本次明确合同；64 MiB ZIP、4 MiB 单件、2 MiB index 是独立文件门，不宣称整目录仅 64 MiB。
原 PROCESS 1a717010dd177e5e3095e99f801c9c7a1efe9808 的 SHA/path 与原 94136 源闭合；四字段 CREATE 的 base64 全字还原同源。后继 32732 的新 PROCESS/CREATE 不在本次已读原件内，不能把原 PROCESS 当成后继的正确请求。
## 实际状态边界
据 ROOT 与后继差分记录，原 job 1a28e91e229-774e-8c28 transport unknown，原请求的未来启动已 fenced；历史执行/费用/过去效果仍 unknown，当前 quiescence 未声称，未将 old V1 成功转写给本次。
本 peer 不替 ROOT 的实际归档/传输/复原验收，不签后继实际完成；无科学源码、四臂门或科学预算变化。
独立检查器曾以只含小写字母的名称正则漏掉 stat7，误计 14 个未改函数；改为完整标识符后确认 15。此是纯文本核工具的假阴性，候选源码未运行、未修改。
