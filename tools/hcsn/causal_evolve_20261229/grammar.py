"""Direct authored clause events. Input only sanitized tokens. First rule wins."""
import numpy as np

def words(s):
    return frozenset(s.split())


DOC=words('doc documentation docs docstring docstrings readme changelog manual reference faq glossary guide guides tutorial tutorials documented undocumented migrationguide wiki webpage website cookbook cheatsheet manpage doxygen javadoc quickstart manpages')
EXAMPLE=words('example examples snippet snippets illustration sample samples demonstration recipe recipes')
DESCRIBE=words('document describe describes describing description detail details teach mention note mentions notes explain explains clarification clarify outline elaborate recommend highlight show shows warn indicate specify definition explicitly describe clarify corrects discusses explain explaination explanation')
TYPO=words('grammar grammatical typo typos grammatical misspelled spelling spell wording ambiguity ambiguous inaccurate misleading confusing unclear clarity inconsistency outdated stale sentence paragraph translation translations incorrectness inconsistent')
PAGE=words('hyperlink link links section url page pages navigation heading headings table footnote rendered rendering markdown sphinx html sidebar screenshot online site lang language localized')
TEST=words('test tests testing testcase testcases junit pytest unittest doctest fixtures fixture flaky flakiness suite testsuite spec specs assertions assertion xfail failingtest e2e reproducers')
TESTOPS=words('coverage benchmark benchmarks benchmarking ci buildkite codecov circleci travis lint linter linting pipeline regressiontest')
ERROR=words('error errors exception exceptions exceptionhandler typeerror traceback keyerror valueerror importerror assertionerror crash fault bug bugs segfault panics panic deadlock deadlocks leak leaks exception thrown throwing throws raised raises hang hangs freezes freezing timeout timeouts fails fail failing failed failures failure broken breaks broke regression regressions wrong invalid unexpected unexpectedly corrupt corrupted incorrect inconsistent incorrectness truncates truncated ignores ignored losing loses missing duplicate duplicates disappeared lost silently crashes crashing assertionfailed stalls stuck freezes abort aborted aborts refused rejected infinite unusable unable impossible incorrect incompatible incompatible mismatch fails')
NEG=words('no never nothing not cannot cant denied unsupported incapable unavailable doesnt didnt wont isnt dont arent neither without')
ACTION=words('add adds allow allows introduce implement implements provide enable expose support extend include accept change simplify improve deprecate replace remove rename switch refactor generate permit integrate configure upgrade migrate expand create return avoid make move consider update use prefer reduce optimize expand pass handle preserve allow allowlist adopt increase relax configurable import export display optional restore clean allow disabling default')
WANT=words('should could please would can option request need ability wish able proposal suggestion possibility desired alternative configurable prefer support feature allow enhancement functionality configurable optional enable')
TOOL=words('windows linux macos osx mac install installation compilation compiler compile compiling building build module package dependency dependencies version import setup environment pip binary binaries darwin arm docker ubuntu android platform')
PROBLEM=words('output values result results input field type conversion schema default case name file string number generated parameter object message body path arguments argument flag parameters configuration config code server client files data json format behaviour behavior')
FAULTREL=words('when while using after during causes causing if from sometimes on throws always instead leads until fails only triggered returns produces')
ASK=words('how why what which where when who question meaning understand difference explain determine')
SCOPE=words('test tests guide reference documentation docs example examples readme tutorial')
BREAK=words('instead versus vs but although except')

# Training-free directions on ordered [fix, feat, docs, test] labels.
# Entries are (identifier, editor family, field correction).
RULES=[
 ('test_noun','quality', (0,0,0,.94)),
 ('manual','manual',(0,0,.92,0)),
 ('sample','manual',(0,.02,.50,0)),
 ('text_repair','manual',(.06,0,.55,0)),
 ('explain','manual',(0,0,.62,0)),
 ('hard_error','fault',(.68,0,0,0)),
 ('negation','fault',(.40,0,0,0)),
 ('imperative','feature',(0,.71,0,0)),
 ('modal','feature',(0,.63,0,0)),
 ('testing_infra','quality',(.03,0,0,.50)),
 ('page','manual',(0,0,.36,0)),
 ('question','manual',(0,.08,.40,0)),
 ('platform','environment',(.18,.04,0,0)),
 ('api_noun','residue',(.02,.18,0,0)),
 ('residual','residue',(0,.08,.02,0)),
 ('error_in_tests','quality',(.13,0,0,.93)),
 ('build_checks','quality',(.02,.09,0,.8)),
 ('change_examples','manual',(0,.02,.93,0)),
 ('misstated','manual',(.02,0,1.15,0)),
 ('coverage_gap','manual',(0,.03,.92,0)),
 ('request_docs','manual',(0,0,1.,0)),
 ('not_supported','fault',(.48,.08,0,0)),
 ('negated_result','fault',(.91,0,0,0)),
 ('new_support','feature',(0,1.05,0,0)),
 ('command_object','feature',(0,.89,0,0)),
 ('fault_condition','fault',(.81,0,0,0)),
 ('environment_error','environment',(.88,0,0,0)),
 ('document_question','manual',(0,.02,.63,0)),
 ('missing_feature','feature',(.05,.84,0,0)),
 ('prevention','feature',(.12,.45,0,0)),
 ('contraction','fault',(.89,0,0,0)),
 ('inactive','inactive',(0,0,0,0)),
]
FAMILIES=('quality','manual','fault','feature','environment','residue')
assert len(RULES)==32
DIR=np.array([x[2] for x in RULES],dtype=np.float64)
GROUP=np.array([FAMILIES.index(x[1]) if i<31 else -1 for i,x in enumerate(RULES)])


def lexical(t):
    s=set(t)
    for j,vocab in enumerate((TEST,DOC,EXAMPLE,TYPO,DESCRIBE,ERROR,NEG,ACTION,WANT,TESTOPS,PAGE,ASK,TOOL,PROBLEM)):
        if s&vocab:
            return j
    return 14 if len(t)>2 else 31


def relation(t):
    # A title acts as a bounded clause. Relation checks use ordered contexts.
    s=set(t)
    first=t[0]
    def precedes(left,right,window=4):
        return any(v in left and right.intersection(t[i+1:i+1+window]) for i,v in enumerate(t))
    if s & TEST and s & (ERROR | NEG | ACTION):
        return 15
    if precedes(ACTION | TESTOPS, TESTOPS | TEST) or precedes(TESTOPS,ERROR):
        return 16
    if (s&EXAMPLE and s&(DESCRIBE|ACTION|DOC|TYPO|ERROR)):
        return 17
    if s&(TYPO|NEG|ERROR) and s&(PAGE|DOC):
        return 18
    if (s&DOC and s&(DESCRIBE|ACTION|WANT)) or precedes(DESCRIBE,PROBLEM):
        return 19
    if first in DESCRIBE or precedes(WANT|ACTION,DOC|DESCRIBE):
        return 20
    if precedes(NEG,words('support supported available possible'),2):
        return 21
    if precedes(NEG,PROBLEM|ERROR|words('work function respond working load return detect run start respect set have has take takes happen apply handle update read write parse render recognize validate'),4):
        return 22
    if precedes(words('add new allow please enable provide include introduce need'),words('option ability support way feature parameter mode possible configuration')) or (first=='support' and 'for' in s):
        return 23
    if first in words('avoid prevent stop handle skip ignore guard') and s&ERROR:
        return 29
    if first in ACTION and (s&PROBLEM or s&WANT or 'to' in s or 'for' in s):
        return 24
    if s&TOOL and s&(ERROR|NEG):
        return 26
    if precedes(ERROR|NEG,FAULTREL,6) or precedes(FAULTREL,ERROR,6):
        return 25
    if first in ASK and s&(DOC|PROBLEM|EXAMPLE|DESCRIBE):
        return 27
    if s&words('missing lacks lack absent') and s&words('option support feature flag ability functionality'):
        return 28
    if s&words('doesn don isn didn won couldn wouldn hasn haven can aren wasnt weren wasnt shouldn'):
        return 30
    return lexical(t)


def parse(t):
    if type(t) is not list or not 2<=len(t)<=24 or any(
            type(x) is not str or not x.isascii() or not x.isalpha() or not x.islower() for x in t):
        raise ValueError('normalized tokens required')
    return [lexical(t),relation(t)]
