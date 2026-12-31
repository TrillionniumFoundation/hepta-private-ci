"""Score the blind order on the host, after decoding. Outputs aggregate counts only."""
import collections,sys,re,json,hashlib
from pathlib import Path

def require(ok,what):
    if not ok:raise ValueError(what)
def evaluate(key,codes,stats):
    rows=key['rows'];m=len(rows)
    require(m==key['groups'] and re.fullmatch('[0-3x]{%d}'%(4*m),codes),'prediction length or alphabet')
    require(re.fullmatch(r'\d+_\d+_\d+_\d+',stats),'stats')
    totals=collections.Counter()
    sides=[0]*4;groups={};neg=collections.Counter()
    direct=[[0]*5 for _ in range(4)]
    for k,row in enumerate(rows):
        family,i,ref=row['group'],row['event'],row['values']
        digits=[int(v) if v!='x' else -1 for v in codes[4*k:4*k+4]]
        agreed=min(digits)>=0 and len(set(digits))==1
        refused=-1 in digits
        good=digits==[i]*4
        sub=groups.setdefault(family,collections.Counter())
        for q in (sub,totals):
            q['n']+=1
            q['agreed']+=int(agreed)
            q['rejected']+=int(refused)
            q['all_match_event']+=int(good)
            q['agreed_but_wrong']+=int(agreed and not good)
            q['matches_reference_vector']+=int(digits==ref)
        for j,(a,b)in enumerate(zip(digits,ref)):
            sides[j]+=int(a==b)
            if b==-1:
                neg['negative_components']+=1
                neg['negative_rejections']+=int(a==-1)
            elif a==-1:neg['rejected_reference_accepted']+=1
            elif a!=b:neg['misread_reference_accepted']+=1
        if family=='direct':
            for j,v in enumerate(digits):
                direct[j][v if v>=0 else 4]+=1
    require(list(map(int,stats.split('_')))==[key['unique'],m,totals['agreed'],totals['rejected']],'summary mismatch')
    return dict(summary=dict(totals),groups=groups,reference_matches_per_field=sides,
        reference_disagreement=dict(neg),direct_decoded_value_counts_0123x=direct,
        all_reference_equal=sum(sides)==4*m,code_sha256=hashlib.sha256(codes.encode('ascii')).hexdigest())

def parse(text):
    if text.strip().startswith('{'):
        data=json.loads(text)
        require(isinstance(data,dict),'flat receipt');return {k:str(v)for k,v in data.items()}
    require(re.search(r'(?m)^INSTRUMENTATION_CODE:\s*-1\s*$',text),'instrument failed')
    d={}
    for k,v in re.findall(r'(?m)^INSTRUMENTATION_RESULT:\s*([a-z_]+)=([a-zA-Z0-9_]+)\s*$',text):
        require(k not in d,'duplicate output');d[k]=v
    return d

def android(key,out):
    require(out['status']=='VERIFIED','consumer status')
    result={'packet_sha256':key['packet'],'software_avc_available':int(out['software'])}
    for prefix,name in [('','media_codec'),('alt_','retriever')]:
        require(out[prefix+'packet']==key['packet'],'input digest mismatch')
        metrics=evaluate(key,out[prefix+'decoded'],out[prefix+'stats'])
        labels='png_decoded streams frames_examined full_accepted container_refusals timing_refusals geometry_refusals decoder_exceptions'.split()
        nums=list(map(int,out[prefix+'media'].split('_')))
        require(len(labels)==len(nums) and min(nums)>=0,'media counters')
        require(nums[1]==sum(nums[3:]),'video disposition')
        metrics['media']=dict(zip(labels,nums))
        metrics['ms']=int(out[prefix+'ms'])
        result[name]=metrics
    result['identical_routes']=out['decoded']==out['alt_decoded']
    result['primary_matched']=bool(result['software_avc_available'] and result['media_codec']['all_reference_equal'])
    return result
if __name__=='__main__':
    blind,receipt=map(Path,sys.argv[1:])
    print(json.dumps(android(json.loads(blind.read_bytes()),parse(receipt.read_text())),sort_keys=True,indent=1))
