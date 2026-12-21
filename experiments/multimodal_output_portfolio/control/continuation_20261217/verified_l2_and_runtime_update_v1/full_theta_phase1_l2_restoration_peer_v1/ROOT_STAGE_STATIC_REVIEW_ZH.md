# 最终运输合同与 ROOT staging 补审

本件承接 CONTRACT_REVIEW_ZH.md（Git b4431857e724c9b3d2bb870b49a68a3f585d91bb），不修改已冻结正文和科学源。最终作者 DELIVERY 为 c9bbb3907802dc76da952b07d3b93a96d4613aec，24 件、765574 B；7d47a3 的120项元数据检查确认所有文件完整 size/SHA/Git blob 与清单相等。

## 最终合同

最终 PROCESS 为9744 B，SHA604ee7882aaa9e43a7d01aee694f08fb54baa58a698df15c443020083c9653e5，Git4bf16d5f50c34e04672a9705a1d64650107bf157；efb2ba已全文读。相比先前8678 B版，只增加 stage.preferred_metadata_transport。移除该字段后完整解析对象相等；INPUT、三源、科学argv、180/240工作与189/250发布预算、1 GiB cgroup、三λ及原96门不变。

传输六件原文共129079 B，其中三新源105350 B，其余为INPUT、binding和ROOT旧接收记录。九份依赖按完整pin从原task复制，旧338492 B结果从已正常接收任务的RESULT.json复制，48梯度只读原位置。科学stdin仍为空。

## staging 源与实际请求

ROOT_STAGE_ONLY.py 6723 B、SHA4e4d20dcacedb9976485c2700ff0909a8e1c0c06a9fabf43a44317673707b183、Git47f7badc80cc284b4b5d14eacc6b51fd27c78611，79306c已全文读。源码只读写和核对固定文件；唯一子进程是有8秒界的systemctl show以读新unit是否缺失，没有import科学模块或启动Torch、模型、VJP、求解器。

六个嵌入内容逐字等于已审文件。实际紧凑stdin为139842字符/字节，落盘pretty STAGE_INPUT为140459 B，两者完整解析对象相等。REQUEST与实际START里的python -c源码均逐字等于6723 B文件，86个真实LF保持不变；3bd547正常确认该关系。

stage验证BANK_MANIFEST声明的144件输入/target/embedding加manifest自身，共145件消费闭包；不把该数字当作整个物理bank目录文件数，也不删除其他文件。原48×3308492 B梯度各做完整SHA，独立于科学内部四轮635230464 B消费。新三源、旧九源、INPUT、binding、ROOT接收、旧RESULT总16件映射正确。

read_pin使用有界完整读取、regular-file、size/SHA和前后身份戳检查；目标文件独占创建，写后完整读回。只在新task下写入，不创建actual_one或修改原件。若staging中途失败，部分文件不能获得正常资格；ROOT须保留原终态，不能由本静态审阅自行推断成功或重放。

## 结论边界

所读START仅报告ROOT metadata job1a295ae3aef-d253-115c launched，digest d14c540f0596d6581fc27b78c7bfa6ceb793a6dad1702f496077d7ce12721d6b。本件未读其终态，也不由未读记录推断后续science未发起。

在这些精确字节的正常功能和数学合同范围内，未发现新增阻断。最终正常stage、唯一science请求及独立接收由ROOT控制；本peer的H、科学、接收器、项目测试及ref操作均为0。

