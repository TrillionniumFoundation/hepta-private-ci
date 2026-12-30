from pack_role import *
import os
orig="{\n  \"kit\": \"78665453829defb9a959235524dd8cccd77cbfe1d54ab11475225af31833af72\",\n  \"sample\": \"three English turns from ROLE_STREAM_ZH.md, example 1\",\n  \"reference\": {\n    \"admission\": false,\n    \"engine\": \"hia-asm.v1-locked-subset-interpreter\",\n    \"h_calls\": 126,\n    \"numeric\": {\n      \"comparisons\": 1008,\n      \"latent_symbols\": \"5db57aba10f94affd8b316868ef42c7d18d711de7fb9fbae9be20b7521c6bdb1\",\n      \"restart_bytes\": 163,\n      \"resumed\": 3,\n      \"symbols\": 168,\n      \"trajectory\": \"66bd45dbbac3dd8ea030082cca7e779b55e6583076cb98985481ab3df3351042\"\n    },\n    \"service_actions\": 0,\n    \"turns\": [\n      {\n        \"execution\": false,\n        \"field\": [\n          \"weather_relative\",\n          \"tomorrow\"\n        ],\n        \"matched\": [\n          true,\n          true\n        ],\n        \"proposals\": {\n          \"coupled\": [\n            \"GetWeather\",\n            \"weather_query\"\n          ],\n          \"current\": [\n            \"GetWeather\",\n            \"weather_query\"\n          ]\n        },\n        \"request_event\": false,\n        \"transition_rejected\": false\n      },\n      {\n        \"execution\": false,\n        \"field\": [\n          \"absent\"\n        ],\n        \"matched\": [\n          false,\n          false\n        ],\n        \"proposals\": {\n          \"coupled\": [\n            \"GetWeather\",\n            \"weather_query\"\n          ],\n          \"current\": [\n            \"SearchCreativeWork\",\n            \"qa_factoid\"\n          ]\n        },\n        \"request_event\": false,\n        \"transition_rejected\": false\n      },\n      {\n        \"execution\": false,\n        \"field\": [\n          \"absent\"\n        ],\n        \"matched\": [\n          false,\n          true\n        ],\n        \"proposals\": {\n          \"coupled\": [\n            \"SearchCreativeWork\",\n            \"recommendation_events\"\n          ],\n          \"current\": [\n            \"SearchCreativeWork\",\n            \"recommendation_events\"\n          ]\n        },\n        \"request_event\": true,\n        \"transition_rejected\": false\n      }\n    ]\n  },\n  \"source_cpu\": \"local\",\n  \"byte_equal_process_outputs\": [\n    \"linux_desktop\",\n    \"macos\",\n    \"linux_paired_host\"\n  ],\n  \"android_sqlite_used\": false,\n  \"external_services\": 0\n}\n"
reference=json.loads(orig)
def compare(folder):
    target=R/folder
    sys.path.insert(0,str(target))
    import role_stream as rs
    assert Path(rs.__file__).resolve().parent==target
    sample=rs.analyze(['weather in Austin tomorrow','how about Friday','find me a concert in town'])
    for row in sample['turns']:
        row['proposals']={k:v for k,v in row['proposals'].items() if k in ('current','coupled')}
    sample=json.loads(json.dumps(sample))
    result=dict(official_package=reference['kit'],source_commit='f6b3ec880ee28d03f1cff548384720665043e366',
                source_file='results/role_hosts.json',source_sha256=hashlib.sha256(orig.encode()).hexdigest(),
                source_fixture='ROLE_STREAM_ZH.md example 1',derived=sample,reference=reference['reference'],
                all_equal=sample==reference['reference'],turns_equal=sample['turns']==reference['reference']['turns'],
                equal={k:v==reference['reference']['numeric'][k] for k,v in sample['numeric'].items()})
    assert result['source_sha256']=='bf5332163e661d8fa282c5fab9ea2e56d020b742412afff4feea83320e9f74ea'
    (R/(folder+'_compare.json')).write_text(json.dumps(result,sort_keys=True,indent=1)+'\n')
    print(result['all_equal'],result['turns_equal'],result['equal'],flush=True)

if __name__=='__main__':
    folder='role_time_exact'
    candidate='round_384'
    receipt=json.loads((R/candidate/'proof.json').read_text())
    assert receipt['proof']['original_time_sha256']=='d8f68a60cdc7fdaab1d9c90ab322fae10614eb1ab102ae5c38196b70fa1d6e5d'
    assert receipt['proof']['split_time_sha256']=='66050d0bc42bd019cb1f23266daa206cce4e6750feee5b3f98044f727c57d8bc'
    assemble(folder,candidate)
    compare(folder)
