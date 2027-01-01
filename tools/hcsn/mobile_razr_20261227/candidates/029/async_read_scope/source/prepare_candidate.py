#!/usr/bin/env python3
"""Prepare a version-changing HCSN read-scope fix; never modify a baseline."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES = Path('/workspace/scratch/daf91a501abb/continuation028/hcsn-candidate-r1/edit1-routes-r1/sources')
PINS = {
    'GeneralAppHcsnSearchProposal.java': '20981464d144077344c6708ab9d6c0f8e491109d815658a745a9f9b0d6b79d1b',
    'GeneralAppSearchOrigin.java': '7df1c28a531e4cc6813ee6e24eb228ee939fbc97e0e8562a29eedbf4dd08de6a',
}

def replace_once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError('Expected one exact source block: ' + old[:100])
    return text.replace(old, new)

def main():
    index = []
    for name, expected in PINS.items():
        original = (SOURCES / name).read_bytes()
        if hashlib.sha256(original).hexdigest() != expected:
            raise RuntimeError('Baseline source changed: ' + name)
        (ROOT / 'baseline' / name).write_bytes(original)
        text = original.decode('utf-8')
        if name == 'GeneralAppHcsnSearchProposal.java':
            text = replace_once(text, 'owner.getBytes(StandardCharsets.UTF_8),this::requireScope);',
                                'owner.getBytes(StandardCharsets.UTF_8),this::requireReadScope);')
            text = replace_once(text,
                '        void requireScope()throws Exception{\n            need(!cancelled&&Thread.currentThread()==thread&&run.hcsnSearchRequest==this&&run.hcsnNoteRequest==null',
                '        // Mutation authority remains on the original Run owner thread.\n'
                '        void requireScope()throws Exception{\n'
                '            need(Thread.currentThread()==thread,"REQUEST_RETIRED_OR_CHANGED");\n'
                '            requireReadScope();\n'
                '        }\n'
                '        // CurrentTask and immutable provenance may be checked by the bounded\n'
                '        // screenshot queue. This grants no claim, forward, input or commit.\n'
                '        void requireReadScope()throws Exception{\n'
                '            need(!cancelled&&run.hcsnSearchRequest==this&&run.hcsnNoteRequest==null')
            needle = '        JSONObject fields()throws Exception{requireCurrent(request.originalTask,request);return spec.parseProposal(rawText);}'
            existing = ('        void requireCurrent(LocalInference.CurrentTask task,Request r)throws Exception{\n'
                '            need(r==request&&task==request.originalTask&&request.accepted==this&&request.macroIssued\n'
                '                    &&request.run.hcsnSearchProposal==this,"ORIGINAL_RETAINED_PROPOSAL");request.requireScope();\n'
                '        }\n')
            if text.count(existing) != 1:
                raise RuntimeError('Exact retained proposal invariants changed')
            replacement = existing.replace('void requireCurrent(', 'void requireReadCurrent(').replace(
                'request.requireScope();', 'request.requireReadScope();') + needle
            text = replace_once(text, needle, replacement)
        else:
            text = replace_once(text, '            hcsnProposal.requireCurrent(originalTask,hcsnRequest);',
                                '            hcsnProposal.requireReadCurrent(originalTask,hcsnRequest);')
            text = replace_once(text, '            value.requireSource();run.searchOrigin=value;value.requireCurrent();return value;',
                                '            value.requireOwnerThread();value.requireSource();run.searchOrigin=value;value.requireCurrent();return value;')
            text = replace_once(text, '    synchronized void claimCalendar()throws Exception {',
                '    private void requireOwnerThread()throws Exception {\n'
                '        if(hcsnRequest!=null)hcsnRequest.requireScope();\n'
                '    }\n'
                '    synchronized void claimCalendar()throws Exception {')
            for old in [
                '        requireCurrent();need(!calendarClaimed,"CALENDAR_ORIGIN_ALREADY_CONSUMED");calendarClaimed=true;',
                '        requireCurrent();need(!arrivalCityClaimed&&!calendarClaimed&&!flightQueryClaimed,"ONE_ARRIVAL_BEFORE_CALENDAR");',
                '        requireCurrent();need(calendarClaimed&&!flightQueryClaimed,"ONE_QUERY_AFTER_ORIGINAL_CALENDAR");',
            ]:
                text = replace_once(text, old, old.replace('requireCurrent();', 'requireOwnerThread();requireCurrent();', 1))
        target = ROOT / 'candidate/org/trillionnium/hepta/local' / name
        target.write_text(text, encoding='utf-8')
        index.append({'file': name, 'baseline_sha256': expected, 'candidate_bytes': target.stat().st_size,
                      'candidate_sha256': hashlib.sha256(target.read_bytes()).hexdigest()})
    (ROOT / 'SOURCE-PINS.json').write_text(json.dumps({'schema': 'hepta.hcsn-read-scope-candidate.v1',
        'scope': 'FUNCTIONAL_CHANGE_REQUIRES_NEW_VERSION', 'phone_qualified': False,
        'sources': index}, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(index))

if __name__ == '__main__':
    main()
