# Q1 policy→generator 候选交付
本包从实际已选完整ef11 checkpoint继续一条joint-gated generator提案，冻结460 B策略词；旧920选择不变。按ROOT决定保存32树/2432份canonical媒体原字，115 child/120总文件，cap94123928含父保留小于原96MiB。
主要审阅入口 METHOD_AND_CONTRACT_ZH.md、BUDGET.json、SOURCE_CLOSURE.json、三个完整源码及正逆差。原tree/codec/core/admission/phase逐字不变。SOURCE_REVIEW_PACKAGE为234e3b081e783b33088e31290e1ac64ed53abd72；该初包不含后加的物化元数据，科学源未因此变化。
STATIC_DATA_CHECKS 268项全为纯字符串/JSON/字节/整数算术，不是候选运行。LOCAL_INPUT_DATA_CHECK.py只是已经执行的受限本地原件读取/IEEE F32范围检查，其原结果已附；不得把它改称科学新执行。
18输入物化为10新TASK文件和8原件，原字362219 B、stdin487903 B；同50/60s/128MiB。它不加载科学模块，不新建九件policy continuation原件。正常PROCESS使用600s/1GiB/CPU100/nice15；所有实际新运行字段仍待ROOT。
不存在本包自启、Git ref变更、科学结果或部署授权。外层collector必须按新120文件/96MiB总界另审，禁止沿旧16MiB reader。
