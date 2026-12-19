"""Verify saved WAV arithmetic for one fixed residual; no model or search."""
import argparse
from fractions import Fraction as F
import hashlib
import io
import json
import lzma
from pathlib import Path
import struct
import zipfile

CHECKS = []


def check(label, value):
    CHECKS.append({'name': label, 'passed': bool(value)})
    if not value:
        raise AssertionError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rational(q):
    return F(int(q[0]), int(q[1]))


def pair(q):
    return [str(q.numerator), str(q.denominator)]


def pcm(raw):
    header = b'RIFF'+struct.pack('<I',32036)+b'WAVEfmt '+struct.pack('<IHHIIHH',16,1,1,16000,32000,2,16)+b'data'+struct.pack('<I',32000)
    check('exact mono16000 PCM16 WAV', len(raw)==32044 and raw[:44]==header)
    return struct.unpack('<16000h',raw[44:])


def feedback(words):
    return struct.pack('<16d',*(sum(words[16000*k//15:16000*(k+1)//15])/32768.0/(16000*(k+1)//15-16000*k//15) for k in range(15)),1.0).hex()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('source-archive','proposal-archive','targets-directory','output'):
        ap.add_argument('--'+name,type=Path,required=True)
    a=ap.parse_args()
    xz=a.source_archive.read_bytes()
    check('original59 XZ pinned',len(xz)==3961184 and sha(xz)=='27a5632dddea320ed38e48bc64d1fa57162f48482e750319930e97e25a82b130')
    dec=lzma.LZMADecompressor(memlimit=128*1024*1024)
    source_zip=dec.decompress(xz,max_length=23360176)
    check('single bounded original59 stream',dec.eof and not dec.unused_data and len(source_zip)==23360175 and sha(source_zip)=='ea21a3415ab3f1cc78d07f63101a8b8bb55ff1d90848827b5dfaca737b10dc67')
    proposed=a.proposal_archive.read_bytes()
    check('proposal archive pinned',len(proposed)==3710303 and sha(proposed)=='e035c1757cb048adcffbba279ad98b3836d4ca529d180b457b3b1dfb9b97d42f')
    with zipfile.ZipFile(io.BytesIO(proposed)) as z,zipfile.ZipFile(io.BytesIO(source_zip)) as old:
        problem=json.loads(z.read('run_01/PROBLEM.json'))
        candidate=json.loads(z.read('run_01/CANDIDATE.json'))
        inp=json.loads(z.read('run_01/input.original.json'))
        rb=z.read('run_01/RESIDUAL.i16le'); residual=struct.unpack('<16000h',rb)
        check('fixed checkpoint',sha(old.read('checkpoints/proposed.f32le'))==problem['baseline_checkpoint']==candidate['baseline_checkpoint']=='677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8')
        check('fixed data commit',inp['data_commit']=='fe66932432d7967e2e50e3b19487f3f2a215a502')
        check('fixed dimensions',len(problem['observations'])==len(candidate['occurrences'])==152 and len(problem['pairs'])==len(candidate['d'])==64 and len(problem['contexts'])==8)
        check('residual identity',sha(rb)==candidate['PCM_residual_sha256'])
        reconstructed=[0]*16000;used=set()
        for p,d in zip(problem['pairs'],candidate['d']):
            i,j=p['i'],p['j']
            check('unique same-bin pair',i<j and i not in used and j not in used and any(16000*k//15<=i<j<16000*(k+1)//15 for k in range(15)))
            check('signed frozen coefficient',type(d) is int and -1024<=d<=1024)
            reconstructed[i],reconstructed[j]=d,-d;used.update((i,j))
        check('complete residual from64 coefficients',tuple(reconstructed)==residual)
        check('15 exact integer zero sums',all(sum(residual[16000*k//15:16000*(k+1)//15])==0 for k in range(15)))
        norm=sum(x*x for x in residual);K=16000*65535**2
        check('norm and denominator',norm==candidate['PCM_residual_norm_squared']==6247648 and K==problem['quality_denominator'])
        rows=[];contexts=[];targets=[];oi=0
        for ci,context in enumerate(problem['contexts']):
            tr=inp['roles'][f'target_{ci:02d}'];tb=(a.targets_directory/f'target_{ci:02d}.wav').read_bytes()
            check('full target pin',len(tb)==tr['bytes'] and sha(tb)==tr['sha256'])
            targets.append({k:tr[k] for k in ('relative','bytes','sha256')});target=pcm(tb)
            tj=old.read(f'train_candidate/tree_{ci:02d}.json');bundle=old.read(f'train_candidate/tree_{ci:02d}.payloads.bin')
            tp,bp=inp['roles'][f'tree_{ci:02d}'],inp['roles'][f'bundle_{ci:02d}']
            check('full tree/bundle pins',len(tj)==tp['bytes'] and sha(tj)==tp['sha256'] and len(bundle)==bp['bytes'] and sha(bundle)==bp['sha256'])
            tree=json.loads(tj)
            check('complete tree and fixed law',tree['video_id']==context['video_id'] and tree['payloads_fully_saved'] is True and len(tree['payloads'])==len(tree['payload_storage']['offsets'])==76 and len(tree['leaves'])==73 and sum(l['count'] for l in tree['leaves'])==1024)
            cursor=mass=0;qold=qnew=F(0);gbar=[0]*64
            for pi,(payload,offset) in enumerate(zip(tree['payloads'],tree['payload_storage']['offsets'])):
                raw=bundle[cursor:cursor+payload['bytes']]
                check('complete608 raw payload identities',cursor==offset and len(raw)==payload['bytes'] and sha(raw)==payload['sha256'])
                cursor+=payload['bytes']
                if payload['mode']!='audio':continue
                obs,row=problem['observations'][oi],candidate['occurrences'][oi]
                check('audio order and identity',obs['context']==ci and obs['payload_id']==row['payload_id']==pi and obs['video_id']==row['video_id']==context['video_id'] and row['occurrence']==oi and obs['wav_sha256']==sha(raw) and obs['target_sha256']==sha(tb))
                words=pcm(raw);changed=tuple(y+r for y,r in zip(words,residual))
                check('all152 original and residual PCM unclipped',all(-32767<=y<=32767 for y in words) and all(-32767<=y<=32767 for y in changed))
                error=tuple(t-y for t,y in zip(target,words));s0=sum(e*e for e in error);s1=sum((t-y)**2 for t,y in zip(target,changed))
                g=[error[p['i']]-error[p['j']] for p in problem['pairs']]
                check('raw64 G coefficients',g==obs['G'])
                check('raw baseline SSE',s0==obs['SSE0']==row['SSE_before'])
                check('raw proposed SSE/gain',s1==row['SSE_after'] and s0-s1==row['SSE_gain'])
                check('full sum equals quadratic identity',s1==s0-2*sum(v*d for v,d in zip(g,candidate['d']))+norm)
                q0,q1=1-F(s0,K),1-F(s1,K)
                check('exact rational qualities',q0==rational(obs['quality0'])==rational(payload['quality'])==rational(row['quality_before']) and q1==rational(row['quality_after']))
                check('all original and proposed F64 feedback words',feedback(words)==feedback(changed)==payload['feedback_f64_hex']==obs['feedback_f64_hex'])
                count=sum(l['count'] for l in tree['leaves'] if l['payload_ids'][2]==pi)
                check('physical counts from original leaves',count==obs['count'])
                mass+=count;qold+=count*q0/1024;qnew+=count*q1/1024;gbar=[a+count*b for a,b in zip(gbar,g)]
                rows.append({'occurrence':oi,'video_id':context['video_id'],'payload_id':pi,'SSE_before':s0,'SSE_after_fixed_residual':s1,'SSE_gain':s0-s1,'physical_count':count});oi+=1
            check('complete bundle and mass',cursor==len(bundle) and mass==1024)
            check('raw Gbar and current mean',gbar==context['Gbar_integer'] and qold==rational(context['means'][2]))
            floor=rational(context['thresholds'][2]);published=next(r for r in candidate['same_law32_floors'] if r['video_id']==context['video_id'] and r['modality']==2)
            check('raw original floor and positive slack',qnew==rational(published['mean']) and floor==rational(published['original_floor']) and qnew-floor==rational(published['slack']) and qnew>floor)
            contexts.append({'video_id':context['video_id'],'old_mean':pair(qold),'new_mean':pair(qnew),'change':pair(qnew-qold),'original_floor':pair(floor),'slack':pair(qnew-floor)})
        negative=[r for r in rows if r['SSE_gain']<0]
        check('all152 and19 losses',oi==152 and len(negative)==candidate['occurrences_with_negative_gain']==19 and {r['video_id'] for r in negative}=={'P06_02'} and min(r['SSE_gain'] for r in rows)==candidate['D_min']==-1897038)
    report={'schema':'hepta.shared-audio-raw-pcm-independent-audit.v1','passed':True,'scope':'Raw saved WAV/targets and already-fixed analytic residual; no edited model execution. Non-audio raw hashes verified; their scores not recomputed.','source_archive_sha256':sha(xz),'proposal_archive_sha256':sha(proposed),'data_commit':inp['data_commit'],'target_identities':targets,'raw_audio_occurrences':152,'raw_sample_pairs_recomputed':2432000,'fixed_residual_sample_pairs_recomputed':2432000,'G_entries_recomputed':9728,'whole_payload_SHA_bindings':608,'PCM_norm_squared':norm,'contexts':contexts,'negative_rows':negative,'minimum_SSE_gain':min(r['SSE_gain'] for r in rows),'exp_log_calls':0,'model_calls':0,'new_candidate_searches':0,'F32_weight_realization':None,'adoption':False,'assertions':len(CHECKS),'checks':CHECKS}
    a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ('checks','contexts','negative_rows','target_identities')},ensure_ascii=False))
    print(json.dumps({'report':str(a.output),'bytes':a.output.stat().st_size,'sha256':sha(a.output.read_bytes())}))


if __name__=='__main__':main()
