# 固定 Z3 依赖的独立字节物化 v1
1. 这是新 SOURCE ONLY 步骤；Root 审阅、发布后唯一派发 REQUEST.json。当前未下载 wheel、未导入 Z3、未执行 materializer、probe、HIA、Core、Native、solver、linker 或测试。现装 x230、原 negative_u64 incorrect、19 件 workflow、原 UNKNOWN 都不改。
2. 仅固定 z3-solver==4.15.4.0 的 Linux x86_64 wheel：29,268,352 B，SHA256 7e103a6f203f505b8b8b8e5c931cc407c95b61556512d4921c1ddc0b3f41b08e；完整 URL 及原站 https://pypi.org/project/z3-solver/4.15.4.0/ 证据在 WHEEL_SPEC/PROVENANCE。
3. 当前网页已实际确认官方文件名、SHA、平台、29.3 MB 显示值与 BLAKE2b；精确 URL/长度另由公开 lock 与保留的旧完整传输身份交叉确认。网页工具未取得官方原 JSON，不能写成已有本次 JSON receipt。执行先且仅一次 GET 官方版本 JSON（最多1MiB），唯一同名 wheel 的 URL/size/SHA/packagetype/py3/not-yanked 必须全等预声明值，才允许第二个、唯一的 wheel GET；无重试、redirect、镜像、版本替代。
4. 两个 GET 只固定 HTTPS 官方 URL；默认 TLS 校验，不接受重定向或内容编码，wheel Content-Length 必须精确；每次读前后检查期限，完整到 EOF，单GET至多4096次 read。HTTP body 总上限30,316,928B；不把该数称含 TLS/header 的全链路费用。原始版本 JSON、选中行、完整下载 wheel、实际请求日志均保存。
5. 六源+真实 Python3.14.4 /usr/bin/python3.14 字节以 SOURCE_FREEZE 绑定，entry 自身包含在六源；-I -S -B，标准库先加载再导入已绑定两 helper。源/Python 首末逐字核验，源目录恰3py；没有 pip、setup、安装脚本、自动依赖或子进程。
6. 新 owned run_v1 必须不存在；初始空闲>=512MiB。setup/网络/解包/校验窗口180s，最终身份/RESULT fsync/stdout flush/pre-return总窗口200s，H210s/512MiB/CPU100%；I/O返回后的期限拒绝不宣称能抢占任意内核阻塞。H非0不准入，即使过早 RESULT 已写 passed。总输出最多128MiB，失败保留 partial，不覆盖/删旧件或换key重试。
7. ZIP完整SHA先通过才解析；恰44名、展开68,906,482B、每成员<=32MiB；ASCII canonical 相对路径、同名/逃逸/反斜线/NUL截断/links/目录项/特殊文件/encryption/异常mode/启动pth或pyc均拒绝。所有原始成员独立SHA与固定历史全清单相等，完整外层RECORD44行全量校验，只有RECORD自身hash/size按wheel规范为空；独立Name/Version、两个平台Tag、top_level与无Requires-Dist门。
8. 归档正常mode为0644/0755，唯一官方RECORD原mode0664明确单项允许；不泛化组写。全部落盘普通文件统一0600、目录0700、无hardlink/symlink，逐文件readback与末次完整库存复核。原 .data/data/bin/z3 仅保留在 site 原相对位置，不安装到bin、不执行、不加入PATH。
9. 历史清单恰44件并无独立 LICENSE/NOTICE 文件；不伪造缺失license文本。原完整wheel、44成员、METADATA License字段、源内版权注记原样保留，实际 license-file字段另报；历史清单只是额外字节pin，不能代替新官方整包/RECORD验证，也不证明当前ABI或Native成功。
10. RESULT保存首错、次错、HTTP实际、源/runtime首末、全部44成员/权限、真实字节和时间；最终RESULT前快照与H总时限分开。若源/解包/网络失败，passed=false；最终证据写失败或超时由实际H非0/完整双流补充，不伪造完整收尾。没有child，故不制造wait/ECHILD字段。
11. 成功仅表示官方固定字节在新的独立site中完整物化，绝不表示可用ABI、solver正确、HIA12+4通过或全局NDU。Root须同时核实际H0/三终态/双EOF、RESULT.passed、官方receipt、44成员/SHA、首末身份后，才能把 run_v1/RUNTIME_SELECTION.json 的 extra_site_root 填入原workflow选择文件；失败partial中的选择文件没有准入效力。
12. 下一步仍执行原未改 runtime_probe 的只读合同。probe不会安装；其实际依赖/ld/完整源树admission通过后，Root另行派发既定12+4。不得把本步骤绕过probe、复用旧x230context、启动旧flow17+或对USPS/模型另作计算。
13. 打包全48原始证据的独立六件源码另在 /home/qian-qi/.cache/ndu-hia-v3-complete-evidence-publication-282018167c22-v1；其request未由本agent执行，与新依赖步骤分离。
