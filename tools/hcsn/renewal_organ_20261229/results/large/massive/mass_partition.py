"""Project private MASSIVE 1.0 working files to separate inputs and answers."""
from mass_fetch import need,sha,LOCALES
from clock_draw import save
from pathlib import Path
import json,unicodedata
ARCHIVE={"url":"https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.0.tar.gz","size":39500415,"sha256":"7df623fd2d300a4d235d6ee5bd396c9a28258d3a0ccb29abdb054506eba153f8","members":{"en-US.jsonl":["1.0/data/en-US.jsonl","c70f75c6a543a26e249ec383df67733ad9b1066f6c0406c2e04a3f03356e407e",3904197],"zh-CN.jsonl":["1.0/data/zh-CN.jsonl","992bf0bef3d678f08c27e514739bc851163e8f40f530bfb4d5970a2c24408ace",11818747]}}
LABELS=["alarm_query","alarm_remove","alarm_set","audio_volume_down","audio_volume_mute","audio_volume_other","audio_volume_up","calendar_query","calendar_remove","calendar_set","cooking_query","cooking_recipe","datetime_convert","datetime_query","email_addcontact","email_query","email_querycontact","email_sendemail","general_greet","general_joke","general_quirky","iot_cleaning","iot_coffee","iot_hue_lightchange","iot_hue_lightdim","iot_hue_lightoff","iot_hue_lighton","iot_hue_lightup","iot_wemo_off","iot_wemo_on","lists_createoradd","lists_query","lists_remove","music_dislikeness","music_likeness","music_query","music_settings","news_query","play_audiobook","play_game","play_music","play_podcasts","play_radio","qa_currency","qa_definition","qa_factoid","qa_maths","qa_stock","recommendation_events","recommendation_locations","recommendation_movies","social_post","social_query","takeaway_order","takeaway_query","transport_query","transport_taxi","transport_ticket","transport_traffic","weather_query"]
def norm(x):
    return ''.join(c for c in unicodedata.normalize('NFKC',x).casefold() if c.isalnum())
def dump(d,name,obj):
    b=json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()
    (d/name).open('xb').write(b)
    return sha(b)
def run(d,source):
    receipt={'source':ARCHIVE,'labels':LABELS,'seals':{}}
    lanes=[]
    for loc in LOCALES:
        tag=loc+'.jsonl'
        b=(source/tag).read_bytes()
        need(sha(b)==ARCHIVE['members'][tag][1],'member identity')
        groups={k:{}for k in ('train','dev','test')}
        for line in b.splitlines():
            row=json.loads(line)
            group=groups[row['partition']]
            i=int(row['id'])
            need(i not in group and row['locale']==loc,'identity')
            group[i]=(row['utt'],LABELS.index(row['intent']))
        need(list(map(len,groups.values()))==[11514,2033,2974]and
             len(set().union(*groups.values()))==16521,'split')
        lanes.append(groups)
    prior=[set(),set()]
    for part in ('train','dev','test'):
        a,b=(g[part]for g in lanes)
        need(a.keys()==b.keys(),'alignment')
        ids=sorted(a)
        x=[[a[i][0],b[i][0]]for i in ids]
        y=[[a[i][1],b[i][1]]for i in ids]
        keep=[]
        for pair in x:
            key=list(map(norm,pair))
            good=all(s and s not in m for s,m in zip(key,prior))
            keep.append(bool(good))
            for s,m in zip(key,prior):m.add(s)
        rec=dict(ids=sha(json.dumps(ids).encode()),n=len(ids),strict=sum(keep))
        for name,obj in [('x',x),('y',y),('keep',keep)]:
            rec[name]=dump(d,part+'_'+name+'.json',obj)
        receipt['seals'][part]=rec
    save(d,'mass_partition.json',receipt)
