"""Authored, integer-addressed span votes. No input utterances or labels used for fitting."""
from pathlib import Path
import json
import sys
from types import MappingProxyType

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from task_memory import TASKS, SLOTS

LABELS = MappingProxyType({
    'AddToPlaylist': ('playlist','title','artist','album'),
    'BookRestaurant': ('restaurant','city','location','time','party_size','cuisine'),
    'GetWeather': ('city','location','time','condition'),
    'PlayMusic': ('title','artist','album','playlist','genre','service'),
    'RateBook': ('title','rating','scale'),
    'SearchCreativeWork': ('title','creator','work_type'),
    'SearchScreeningEvent': ('title','cinema','city','location','time'),
})

# Numeric weights are hand-set evidence levels, not fitted probabilities.
RULES = {
    'quoted_title':('title',16), 'named_title':('title',14), 'title_by':('title',12),
    'unqualified_title':('title',7), 'quoted_album':('album',16),
    'quoted_playlist':('playlist',16), 'quoted_artist':('artist',16),
    'quoted_creator':('creator',16), 'quoted_cinema':('cinema',16),
    'quoted_restaurant':('restaurant',16), 'quoted_city':('city',16),
    'artist_by':('artist',13), 'creator_by':('creator',13), 'playlist_named':('playlist',14),
    'album_named':('album',14), 'service_name':('service',15), 'genre_name':('genre',12),
    'party_cued':('party_size',15), 'party_for':('party_size',11), 'party_unclear':('party_size',6),
    'date_expr':('time',15), 'clock_expr':('time',15), 'hour_cued':('time',12),
    'clock_unclear':('time',6), 'known_city':('city',15), 'city_cued':('city',11),
    'city_unclear':('city',7), 'location_name':('location',13), 'nearby':('location',13),
    'cuisine_name':('cuisine',12), 'restaurant_named':('restaurant',14),
    'venue_named':('cinema',14),'weather_term':('condition',13),
    'work_type_name':('work_type',13), 'rating_count':('rating',15), 'scale_count':('scale',15)
}
if tuple(LABELS)!=TASKS or dict(LABELS)!=dict(SLOTS):
    raise RuntimeError('slot schema mismatch')


def canonical(obj):
    return json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=True)+'\n'


def compile_weights():
    vocabulary = sorted(set(s for slots in LABELS.values() for s in slots))
    table = {}
    for name,(slot,weight) in RULES.items():
        row = [0]*len(vocabulary)
        row[vocabulary.index(slot)] = weight
        table[name] = row
    return dict(schema='hepta.english.explicit-slots.v1',labels=vocabulary,threshold=10,
                min_gap=3,integer_scores=table)


def load():
    model = compile_weights()
    if (HERE/'LABELS.json').read_text()!=canonical(dict(LABELS)):
        raise ValueError('changed slot labels')
    if (HERE/'WEIGHTS.json').read_text()!=canonical(model):
        raise ValueError('changed slot weights')
    return model


if __name__=='__main__':
    print(canonical(dict(LABELS) if sys.argv[1:]==['labels'] else compile_weights()),end='')
