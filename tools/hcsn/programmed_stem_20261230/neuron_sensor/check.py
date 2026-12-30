"""Check frozen receipts and independently reconstruct each observed QVI window."""
import json
from pathlib import Path
import reader as H
import score as V
import sensor as S
from calendar_form.contract import require,canonical


def main():
    lock=H.lock()
    root=S.ROOT
    prediction=json.loads((root/'PREDICTIONS.json').read_bytes())
    window=json.loads((root/'WINDOW.json').read_bytes())
    summary=json.loads((root/'RESULTS.json').read_bytes())
    sealed=H.save('PREDICTIONS',prediction)
    proof=H.save('WINDOW',window)
    require(prediction['lock']==window['lock']==lock and window['predictions']==sealed)
    counts=V.published(window)
    require(counts['role_commits']==counts['all_physical_steps']==12300)
    require(counts['total_eligible_records']==6)
    for i,case in enumerate(window['cases']):
        q=case['stream']
        source=case['source']
        require(q['lock']==lock and q['slot']==i%3 and q['source']==i//3)
        require(S.h(canonical(q)+b'\n')==prediction['files'][f'{source}_{q["slot"]}.json'])
        require(all(list(S.channels(scores))==c for scores,c in zip(case['host_scores'],case['codes'],strict=True)))
        require(all(list(e['current'])==case['codes'][e['n']-2042] for e in q['window'][:4]))
    for source in S.SOURCES:
        rows=[item for item in window['cases'] if item['source']==source]
        require(len(rows)==3 and V.group(rows)==summary['sources'][source]['formal'])
        for scope in ('all_rows','outside_formal','formal'):
            for phase in V.GROUPS:
                scores=summary['sources'][source][scope][phase]
                for method in V.METRICS:
                    v=scores[method]
                    require(v['n']==v['correct']+v['error']+v['refused'])
                    if method=='zero':
                        require(v['n']==v['refused'])
    H.save('RESULTS',V.summary_doc(summary['sources'],proof,sealed,counts))


if __name__=='__main__':
    main()
