"""Frozen issue routing vocabulary. No repository, label or identifier input."""
from collections import Counter
import numpy as np

LABELS = ('fix','feat','docs','test')
# Semantic primitives. Weights encode hand-written evidence strengths, not frequencies.
# Complete words only. Longest matching phrase wins.
SENSES = [
 ('exception',(10,0,0,0),'error errors exception exceptions traceback typeerror keyerror valueerror memoryerror assertionerror importerror attributeerror crash crashed crashes crashing segfault panic panics hangs hang stuck freeze freezes freezing timeout timeouts deadlock leaks leak leaking'),
 ('incorrect',(10,0,0,0),'wrong incorrect unexpected unexpectedly inconsistent inconsistent mismatch mismatched broken breaks break broke breaking regressions regression stale invalid inaccurate faulty corrupt corrupted lost loses losing duplicates duplicate ignores ignored corruption corruption'),
 ('failure',(10,0,0,0),'fail fails failing failure failed failures abort aborts throws raised raises raising triggered unusable unable cannot unsupported impossible inaccessible hangs unreachable runtimeerror runtimewarning eoferror indexerror overflow underflow'),
 ('negative',(8,0,0,0),'not no never doesn doesn’t doesnt don dont isn isnt can’t cant outofmemory'),
 ('repair',(10,0,0,0),'bug bugs bugfix fix fixes fixed fixing repair repairs repaired correct resolve resolves troubleshoot problem problems issue issues defect defects workaround'),
 ('discrepancy',(7,1,0,0),'different difference discrepancy silently silent slow slowdown slower excessive high expensive performance degradation degraded confusing misleading unnecessarily unwanted inconsistent warning warnings extra unnecessary redundant removed duplicated absent missing'),
 ('capability',(0,10,0,0),'add adds adding added implement implements implementing introduce extend extension enable enables expose allow allows provide provides include permit support supports supporting provide allow accept expose new introduce feature features option optional configurable'),
 ('want',(0,10,0,0),'request requests enhancement enhancements proposal propose proposed wish want wants please wishlist idea suggestion suggest suggested would could ability possible possibility consider need needed needs require desire ergonomic ergonomics'),
 ('improve',(1,8,1,0),'improve improves improving enhance enhancements refactor modernize optimize optimisation optimization optimise simplify clean cleanup replace upgrade speed faster reduce expand increase migrate deprecate deprecation remove rename make align change changes better customizable customization customise customize switch prefer'),
 ('interface',(0,3,0,0),'api interface flag parameter parameters argument arguments configuration config mode setting settings keyword custom backend integration alias aliases implementable compatibility interoperable hook callbacks callback alternative method methods default defaults functionality'),
 ('reference',(0,0,10,0),'doc docs documentation document documents documented documenting docstring docstrings undocumented readme rst sphinx docset docsets javadoc manpage documentation markdown docs页面'),
 ('pedagogy',(0,0,10,0),'guide guides tutorial tutorials example examples explanation explain explains clarify clarification instructions manual glossary walkthrough howto faq reference references demonstration snippet snippets sample cookbook gettingstarted usage learn learning'),
 ('publishing',(0,1,9,0),'typo typos grammatical grammar spelling spell wording wordings phrasing hyperlink link links translation translations translate brokenlink webpage webpages website page pages rendering formatting rendered navigation section changelog heading headings footnote readability documentation'),
 ('description',(0,1,6,0),'description describe descriptions describes details detail mention mentions wording note notes clarify improveclarity misleadingly ambiguity confusingly outdated unclear difficult confuses explanation rationale'),
 ('assertion',(1,0,0,10),'test tests testing testcase testcases unittest unittests pytest tox doctest doctests testsuite fixture fixtures flaky flakiness assertion assertions xtest testflow regressiontest'),
 ('quality',(0,1,0,8),'coverage benchmark benchmarks benchmarking suite suites verify validates validation reliability integrationtest ci githubactions precommit buildkite codecov lint linter linting failuresinbuild stress xfail'),
 ('inquiry',(2,1,6,0),'how why where when question questions meaning understand understanding'),
 ('transition',(3,1,0,0),'after during since sometimes occasionally random intermittently intermittent sporadic sporadically repeatedly only always unexpectedly instead despite fails failsafe conflict conflicts conflicting incompatible unavailable'),
 ('toolchain',(3,1,0,1),'install installation installing compile compilation compiling importing import build building pip wheels wheel windows macos mac darwin arm linux environment conda environment package packaging dependency dependencies'),
 ('evolution',(1,4,2,1),'update updates updating version versions release releases upgrade latest bump pin relax migration'),
 ('absent_request',(1,9,0,0),'absence lacks lacking desired expected behaviorproposal'),
 ('performance',(2,6,0,0),'performance improvements efficient efficiency accelerate parallel parallelize parallelism concurrency speedup caching cache faster'),
 ('invalid_result',(10,0,0,0),'nan inf infinity overflow underflow zero empty blank none null infinite precision rounding truncated truncation truncate unsorted inconsistent'),
 ('docs_need',(0,0,10,0),'undocumented poorlydocumented missingdocs'),
 ('diagnostic',(8,0,0,1),'artifact artifacts invalidation traceback stacktrace stackoverflow violation segmentation signal fatal causes cause causing leads triggers anomalous'),
 ('proposal_phrase',(0,10,0,0),''),
 ('fault_phrase',(10,0,0,0),''),
 ('example_phrase',(0,0,10,0),''),
 ('qa_phrase',(0,0,0,10),''),
 ('metadata',(0,0,0,0),''),
 ('peer',(0,0,0,0),''),
 ('unknown',(0,0,0,0),''),
]
PHRASES = {
 'proposal_phrase':('it would be','would like','would be','can we','should be able','support for','add support','make it possible','is it possible','feature request','new feature','provide a way','allow users','ability to','option to','way to','please add','add an option','is there a way','could we','as an alternative','be possible'),
 'fault_phrase':('not working','does not','do not','did not','doesn t','don t','won t','doesnt work','is not','isn t','cannot be','can t','no longer','fails to','unable to','fails when','not respected','raises an','out of memory','missing values','wrong result','memory leak','infinite loop','stack trace','not possible','division by zero','not found','not supported','permission denied','inconsistent with'),
 'example_phrase':('code example','user guide','example of','how to','getting started','broken links','broken link','api reference','api docs','release notes','change log','quick start','missing documentation','documentation for','add documentation','dead link','read the docs','doc string','missing docstring','documentation issue','add example'),
 'qa_phrase':('test case','unit test','unit tests','test coverage','test suite','test failure','test failures','failing test','flaky test','testing for','continuous integration','github actions','add tests','add test','add a test','test for'),
}
assert len(SENSES)==32
ID={n:i for i,(n,_,_) in enumerate(SENSES)}
WEIGHT=np.array([v for _,v,_ in SENSES],dtype=np.float64)/10
LEX={}
for i,(name,v,raw) in enumerate(SENSES):
    for tok in raw.split():
        LEX.setdefault((tok,),i)
for name,phrases in PHRASES.items():
    for phrase in phrases:
        LEX[tuple(phrase.split())]=ID[name]
LENS=sorted(set(map(len,LEX)),reverse=True)


def encode(tokens):
    if not isinstance(tokens,list) or not all(isinstance(t,str) for t in tokens):
        raise ValueError('ordered normalized tokens required')
    out=[]
    i=0
    while i<len(tokens):
        for n in LENS:
            key=tuple(tokens[i:i+n])
            if len(key)==n and key in LEX:
                out.append(LEX[key])
                i+=n
                break
        else:
            i+=1
    # Ignore unrecognized tokens. Advance the semantic clock only on evidence.
    return out[:12] or [ID['unknown']]


def prior():
    # Moderate advantage to a substantive report over a context-free request.
    return np.array([.010,.005,.002,0])


def calibrate(values):
    # Prefer explicit document and test evidence to general change/failure verbs.
    return values*np.array([1.,1.,1.45,1.4])+prior()
