"""Hand-authored event columns. No lexicon, examples or feedback are loaded."""
import json,sys,hashlib
VOCAB="""
defeat defeats defeated defeating beat beats beating overcame overcome conquered vanquished
write writes writing written wrote authored author penned
compose composed composing composes
find finds finding discovered discover discovering discovers detected detect
establish establishes established establishing found founded founding set-up
build builds building built constructed constructing constructs construct erected
create created creating creates develop develops developing developed devise devised
design designs designed designing invent invents invented inventing
direct directs directed directing
produce produces produced producing manufacture manufactured
publish publishes published publishing print printed prints
release releases released releasing issued issue issues
perform performs performed performing sang sing sings sung
portray portrays portrayed portraying plays played playing
win wins winning won secure secured
earn earns earning earned receive received receives receiving
obtain obtains obtained obtaining acquire acquired acquires acquiring
give gives giving given gave granted grant awarded award
sell sells sold selling
buy buys buying bought purchased purchase purchases purchasing
send sends sending sent dispatched
deliver delivers delivered delivering
employ employs employed employing hire hired hires
pay pays paid paying
lead leads led leading headed commanded guided
rule rules ruled ruling govern governs governed governing
control controls controlled controlling
own owns owned owning possess possesses possessed
manage manages managed managing administer administers administered
operate operates operated operating
represent represents represented representing
serve serves served serving
replace replaces replaced replacing supersede superseded
succeed succeeds succeeded succeeding
precede precedes preceded preceding
follow follows followed following
attack attacks attacked attacking assault assaulted
fight fights fighting fought battled
capture captures captured capturing seize seized
occupy occupies occupied occupying
kill kills killed killing assassinated murdered slew slay slain
destroy destroys destroyed destroying demolished
invade invades invaded invading
protect protects protected protecting defend defends defended defending
save saves saved saving rescued rescue
meet meets meeting met
marry marries married marrying wed
join joins joined joining
leave leaves leaving left abandon abandoned
support supports supported supporting back backed
oppose opposes opposed opposing
invite invites invited inviting
appoint appoints appointed appointing nominate nominated
elect elects elected electing
choose chooses chosen chose choosing select selects selected selecting
teach teaches taught teaching instruct instructed
train trains trained training
learn learns learned learnt learning
study studies studied studying
visit visits visited visiting
attend attends attended attending
help helps helped helping assist assists assisted assisting
call calls called calling name names named naming
describe describes described describing
propose proposes proposed proposing suggest suggested
introduce introduces introduced introducing
approve approves approved approving
reject rejects rejected rejecting
sign signs signed signing
ban bans banned banning prohibit prohibits prohibited prohibiting
organize organizes organized organizing organise organises organised organising
host hosts hosted hosting
open opens opened opening
close closes closed closing
start starts started starting begin begins began begun beginning
end ends ended ending finish finishes finished finishing
cause causes caused causing
influence influences influenced influencing affect affects affected affecting
inspire inspires inspired inspiring
require requires required requiring need needs needed needing
provide provides provided providing supply supplies supplied supplying
include includes included including contain contains contained containing
cover covers covered covering
form forms formed forming
use uses used using utilize utilizes utilized utilise utilises utilised
hold holds held holding
bring brings brought bringing
move moves moved moving
change changes changed changing alter alters altered
remove removes removed removing
add adds added adding
broadcast broadcasts broadcasting aired air airs
characterize characterizes characterized characterise characterises characterised
translate translates translated translating
explain explains explained explaining
report reports reported reporting
recognize recognizes recognized recognizing recognise recognises recognised recognising
treat treats treated treating
transport transports transported transporting carry carries carried carrying
borrow borrows borrowed borrowing
lend lends lent lending
adopt adopts adopted adopting
arrange arranges arranged arranging
celebrate celebrates celebrated celebrating
watch watches watched watching
wear wears wore worn wearing
eat eats ate eaten eating
speak speaks spoke spoken speaking
answer answers answered answering
"""
def compile_weights():
    rows=[s.split() for s in VOCAB.strip().splitlines()]
    tokens=[word for row in rows for word in row]
    if len(tokens)!=len(set(tokens)):raise ValueError('ambiguous role weight')
    return dict(schema='directed.roles.1',names=[row[0] for row in rows],
         entries={w:i for i,row in enumerate(rows) for w in row},
         role_to_side=[[0,1],[1,0]],gain=[2.5,1.5],max_anchor=12,max_span=8)
if __name__=='__main__':print(json.dumps(compile_weights(),sort_keys=True,indent=1))
