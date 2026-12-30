from process_locations import LocationField,predict
from process_location_patch import *
s=dict(participants=['token'],sentence_texts=['A token is in the pouch.','The token stays.','A bell rings.','A bell rings.'])
base=[['-','pouch','?','-','?']]
x=LocationField(s)
y,p=patch(x,base)
assert y==[['-','pouch','pouch','-','?']] and undo(y,p)==base
assert patch(x,y)==(y,())
for out,change in ((base,p),(y,p+p),(y,(p[0]._replace(slot=-1),))):
    try:undo(out,change)
    except ValueError:continue
    raise AssertionError("invalid replay")
# The visible location may be explicitly negated.
v=LocationField(dict(participants=['cup'],sentence_texts=['The cup is not on the table.']))
assert patch(v,[['-','?']])[0][0][-1]=='table'
print('synthetic patch cases passed')