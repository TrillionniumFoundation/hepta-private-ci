"""Practice and selection texts only. No evaluation keys or outcomes."""
TASKS={
'W4_assoc_0':[(' ladder',' violin')],
'W4_assoc_3':[(' kettle',' anchor')],
'W4c_colour_0':[(v,' paint') for v in [' red',' blue',' green']],
'W4l_late_0':[(' wallet',' violin')],
'W4m_multi_0':[(' ladder',' violin'),(' kettle',' comet'),(' lemon',' anchor')],
'W5_phrase_0':[(' silver ladder',' trumpet')]}
FIT=['A team of seven had to locate a','The ticket showed a','We found a','They wrote about the',
     'The book featured an unusual','An artist recalled the','How long was the','She read the word',
     'He said that there was one','Pick the best way to describe a','Last year I repaired my','They looked for the']
VAL=['Of the two I liked the','When I opened it I saw a','It seemed as if the','That was the',
     'Where is my','A reader could imagine a','It is likely that every','No one expected the']
N1='lamp cup kitchen child bread plane skirt necklace bicycle note lamp chair toy box photo cherry'.split()
N2='hat museum robot candle umbrella glove hill house clock bench parcel twig'.split()
ADJ1='beautiful antique dull sharp nice dull bright simple'.split()
ADJ2='coarse thin cold hot expensive fine'.split()
KEEP=[
 'The local news mentioned that the library had received ten boxes of donated books on Friday morning.',
 'A ferry carries visitors across the lake. There are hardly any passengers after sunset.',
 'Someone had drawn a circle with a short line across its center. What is the area inside the circle?',
 'It seemed funny that none of the people at work could recall the name of the station.',
 'For a long time there had been no sound in the street except for the noise of the wind.',
 'If I order a dozen glasses at three dollars each, how much will they cost before tax?',
 'This small software project contains a folder with example inputs and expected results for every command.',
 'Many of the runners finish near the park on the south side of town. A new path opened yesterday.',
 'Building with wood takes some care. The width of a board needs to be checked before it is cut.',
 'The sample was left on the counter overnight, then removed at noon and weighed again.',
 'After school she showed her cousin how to write letters using a simple pen and a pad of paper.',
 'The conference began on Tuesday and continued for three days before everyone went home.']
GENERAL=[
 'Although he usually rode a horse to the village, he walked the last mile on foot today.',
 'My friends spent a weekend by the lake watching the birds come and go. They left on Monday.',
 'A grocery store sells apples in bags of six for five dollars. How much would two bags cost?',
 'A new edition is expected in the spring. The author will sign copies during the opening event.',
 'It is hard to say why this style of music was so popular among young audiences at that time.']
STRESS=[
 'The soup has to cool down before you can put it into another container for storage.',
 'In July the company moved to the city, while the team working on design stayed at the original location.',
 'It took longer than we thought to find the right address because the numbers were on the wrong side.',
 'To construct a triangle from three sides the sum of each pair must exceed the remaining length.',
 'Most of the students had never seen a real steam engine before their visit to the old railway.',
 'At what time should the evening bus arrive if it departs at five and the journey takes forty minutes?']
def panels(name,validation=False):
    pairs=TASKS[name]
    unique=list(dict.fromkeys(w for _,w in pairs))
    roots,nouns,adjs=(VAL,N2,ADJ2) if validation else (FIT,N1,ADJ1)
    good=[p+w for w,_ in pairs for p in roots]
    targets=[unique.index(t) for w,t in pairs for p in roots]
    if name.startswith('W5'):
        bad=[p+' '+adjs[j%len(adjs)]+' ladder' for j,p in enumerate(roots)]
        bad+=[p+' silver '+nouns[j%len(nouns)] for j,p in enumerate(roots)]
    else:
        bad=[p+' '+nouns[(j+3*k)%len(nouns)] for j,p in enumerate(roots) for k in range(2)]
    assert not set(good)&set(bad)
    return unique,good,targets,bad
