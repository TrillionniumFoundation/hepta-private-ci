"""Read retained official source bytes; no network, tokenizer, or model import.

This is a source-quality audit performed after source acquisition. It is not
a model evaluation, a prior-to-source preregistration, or a licensing opinion.
"""
import collections
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import time
import unicodedata

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'analysis_v1'
EXPOSURE = ROOT.parent / 'wsp_D8_v92_followup_design/RECORDED_EXPOSURE_INVENTORY.json'


def identity(path):
    data = path.read_bytes()
    return {'path': str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else '../' + str(path.relative_to(ROOT.parent)),
            'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def readj(path):
    return json.loads(path.read_bytes())


def writej(name, obj):
    with (OUT / name).open('x', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def normal_name(value):
    value = unicodedata.normalize('NFKD', value).casefold()
    value = ''.join(x for x in value if not unicodedata.combining(x))
    value = re.sub(r'^the\s+|\s*\(the\)$', '', value)
    return re.sub('[^a-z0-9]+', '', value)


class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth = 0
        self.tables = []
        self.rows = []
        self.row = None
        self.cell = None
        self.text = []
        self.attrs = None

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            if self.depth == 0:
                self.rows, self.attrs = [], dict(attrs)
            self.depth += 1
        elif self.depth and tag == 'tr':
            self.row = []
        elif self.depth and tag in ('td', 'th'):
            self.cell, self.text = tag, []

    def handle_data(self, text):
        if self.depth and self.cell:
            self.text.append(text)

    def handle_endtag(self, tag):
        if self.depth and tag in ('td', 'th') and self.cell:
            if self.row is not None:
                self.row.append(' '.join(''.join(self.text).split()))
            self.cell, self.text = None, []
        elif self.depth and tag == 'tr':
            if self.row:
                self.rows.append(self.row)
            self.row = None
        elif tag == 'table' and self.depth:
            self.depth -= 1
            if self.depth == 0:
                self.tables.append({'attributes': self.attrs, 'rows': self.rows})


def main():
    wall, cpu = time.monotonic(), time.process_time()
    OUT.mkdir(exist_ok=False)
    checks = []

    def check(name, condition):
        checks.append({'name': name, 'passed': bool(condition)})
        if not condition:
            raise ValueError(name)

    raw = ROOT / 'raw'
    inventory = readj(EXPOSURE)
    old = inventory['conservative_exclusion_country_names']
    check('complete_distinct_author_source_160', len(old) == len(set(old)) == 160)
    check('original_source_union_confirmation', inventory['author_source_union_equals_full_train_dev_test_union'] is True)
    manual_spec = readj(ROOT / 'MANUAL_ENTITY_CROSSWALK_REVIEW.json')
    manual = {x['author_name']: x for x in manual_spec['rows']}
    policy = readj(ROOT / 'DATA_QUALITY_REVIEW_POLICY.json')

    html = (raw / 'M49_CURRENT.html').read_text()
    parser = Tables()
    parser.feed(html)
    table = parser.tables[0]['rows']
    check('english_m49_table_header', table[0] == ['Country or Area', 'M49 code', 'ISO-alpha3 code'])
    m49 = {}
    for rowindex, row in enumerate(table[1:], 1):
        check('m49_row_shape_' + str(rowindex), len(row) == 3 and re.fullmatch(r'[0-9]{3}', row[1]) is not None)
        check('m49_unique_' + row[1], row[1] not in m49)
        m49[row[1]] = {'name': row[0], 'iso3': row[2], 'table_index': 0, 'row_index': rowindex}
    check('taiwan_statistical_code_explanation_present', '158' in html and 'Taiwan Province of China' in html)

    countries = readj(raw / 'ALL_COUNTRIES.json')['features']
    country_by_id, aliases = {}, collections.defaultdict(list)
    for fi, feature in enumerate(countries):
        top = feature['properties']['toponyms']
        ids = {f'{t["crM49"]:03d}' for t in top}
        check('country_feature_single_id_' + str(fi), len(ids) == 1)
        key = next(iter(ids))
        check('country_id_unique_' + key, key not in country_by_id)
        check('country_in_m49_' + key, key in m49)
        country_by_id[key] = {'feature_index': fi, 'feature': feature}
        for ti, toponym in enumerate(top):
            for field in ('nameShort', 'nameLong', 'romanizedShort'):
                text = toponym.get(field)
                if text and normal_name(text):
                    aliases[normal_name(text)].append({'m49': key, 'value': text, 'language': toponym['language'],
                      'pointer': f'/features/{fi}/properties/toponyms/{ti}/{field}'})
    check('country_roster_193', len(country_by_id) == 193)

    crosswalk, used, manual_used = [], set(), set()
    for name in old:
        witnesses = aliases.get(normal_name(name), [])
        matches = {x['m49'] for x in witnesses}
        if len(matches) == 1:
            key = next(iter(matches))
            kind = 'unique_normalized_retained_country_alias'
            basis = {'witnesses': witnesses}
            check('manual_not_shadowed_' + name, name not in manual)
        else:
            check('explicit_manual_mapping_' + name, name in manual)
            basis = manual[name]
            key, kind = basis['m49'], basis['kind']
            manual_used.add(name)
            if basis['canonical_m49_name'] is not None:
                check('manual_m49_canonical_' + name, m49[key]['name'] == basis['canonical_m49_name'])
        check('author_entity_unique_' + name, key not in used)
        used.add(key)
        crosswalk.append({'author_name': name, 'm49': key, 'iso3': m49.get(key, {}).get('iso3'),
          'm49_table_name': m49.get(key, {}).get('name'), 'present_in_api_roster': key in country_by_id,
          'match_kind': kind, 'basis': basis})
    check('all_manual_rules_used_exactly', manual_used == set(manual))
    check('old160_158_in_roster_two_outside', len(used & country_by_id.keys()) == 158 and used - country_by_id.keys() == {'158', '336'})

    city_rows = readj(raw / 'CITY_ROWS_ALL_PAGE1.json')
    rows_by_id = {x['cityID']: x for x in city_rows}
    check('city_rows_unique_and_complete_returned_total', len(city_rows) == len(rows_by_id) == 3406 and {x['total'] for x in city_rows} == {3406})
    capital_features = readj(raw / 'ALL_CAPITALS.json')['features']
    capital_by_id = {}
    for fi, feature in enumerate(capital_features):
        ids = {x['cityID'] for x in feature['properties']['toponyms']}
        check('capital_feature_one_city_' + str(fi), len(ids) == 1)
        city_id = next(iter(ids))
        check('capital_city_unique_' + str(city_id), city_id not in capital_by_id)
        check('capital_city_row_join_' + str(city_id), city_id in rows_by_id and rows_by_id[city_id]['capital'] is True)
        capital_by_id[city_id] = {'feature_index': fi, 'feature': feature}
    check('capital_feature_count_193', len(capital_by_id) == 193)
    row_capital_ids = {x['cityID'] for x in city_rows if x['capital']}
    check('one_noname_extra_capital_row', row_capital_ids - capital_by_id.keys() == {70})
    absent_detail = readj(raw / 'CITY_70_DETAILS.json')
    check('extra70_has_no_name_records', absent_detail['details']['cityName'] is None and not absent_detail['endonyms'] and not absent_detail['unLanguages'])

    unseen = sorted(country_by_id.keys() - used)
    check('new_entity_count_35', len(unseen) == 35)
    flags = {x['m49']: x for x in policy['unresolved_or_amendment_rows']}
    candidates, all_aliases = [], []
    for key in unseen:
        country = country_by_id[key]
        names = country['feature']['properties']['toponyms']
        en = sorted({x['nameShort'] for x in names if x['language'] == 'English' and x.get('nameShort')})
        rows = [x for x in city_rows if f'{x["crM49"]:03d}' == key and x['capital']]
        check('new_entity_has_one_capital_' + key, len(rows) == 1)
        row, = rows
        city_id = row['cityID']
        check('new_entity_in_capital_feature_' + key, city_id in capital_by_id)
        details_path = raw / ('CITY20_DETAILS.json' if city_id == 20 else f'CITY_{city_id}_DETAILS.json')
        details = readj(details_path)
        check('detail_country_city_binding_' + key, details['details']['cityID'] == city_id and f'{details["details"]["crM49"]:03d}' == key and details['details']['capital'] is True)
        ens = []
        for group in ('endonyms', 'unLanguages'):
            for ai, alias in enumerate(details[group]):
                record = {'parent_m49': key, 'parent_city_id': city_id, 'source_file': details_path.name,
                  'pointer': f'/{group}/{ai}', 'record': alias}
                all_aliases.append(record)
                if alias['language'] == 'English' and alias.get('nameShort'):
                    ens.append({'name': alias['nameShort'], 'name_id': alias['nameId'], 'type': alias['type'], 'source': alias['source'], 'pointer': record['pointer']})
        check('english_capital_alias_present_' + key, bool(ens))
        candidates.append({'m49': key, 'iso3': m49[key]['iso3'], 'm49_name': m49[key]['name'],
          'country_api_english_names': en, 'country_source_pointer': f'/features/{country["feature_index"]}',
          'city_id': city_id, 'city_rows_name': row['cityName'], 'capital_source_pointer': f'/features/{capital_by_id[city_id]["feature_index"]}',
          'details_identity': identity(details_path), 'english_capital_aliases': ens,
          'known_label_flag': flags.get(key), 'no_known_label_conflict_from_this_review': key not in flags,
          'not_a_guarantee_of_all_time_currentness': True})
    check('all_five_flags_are_new_entities', set(flags) <= set(unseen) and len(flags) == 5)
    raw_eligible = [x['m49'] for x in candidates if x['m49'] not in flags]
    proposed = [x['m49'] for x in candidates if x['m49'] != '520']
    preview = proposed[:32]
    check('conservative_unamended_count30', len(raw_eligible) == 30)
    check('explicit_amended_proposal_count34', len(proposed) == 34)
    check('conditional_preview_disjoint_32', len(preview) == 32 and not (set(preview) & used))

    # Original request receipts, including explicit transport failures, are retained.
    calls = []
    initial_raw = readj(ROOT / 'INITIAL_PUBLIC_GET_RESPONSE.json')
    initial = {k:v for k,v in initial_raw.items() if k != 'headers'}
    initial['headers'] = {k:v for k,v in initial_raw.get('headers', {}).items() if k.lower() in ('date','etag','last-modified','content-type','content-length')}
    for response_path in sorted(ROOT.glob('*_RESULT.json')):
        if response_path.name == 'RESULT.json':
            continue
        response = readj(response_path)
        for item in response.get('results', []):
            if item.get('complete'):
                check('fetched_file_identity_' + item['request']['name'], identity(ROOT / item['path'])['sha256'] == item['sha256'] and (ROOT / item['path']).stat().st_size == item['bytes'])
            calls.append({'response_file': response_path.name, 'url': item['request']['url'], 'name': item['request']['name'],
              'complete': item['complete'], 'bytes': item.get('bytes'), 'sha256': item.get('sha256'),
              'wall_seconds': item.get('wall_seconds'), 'error': item.get('error'),
              'final_url': item.get('final_url'), 'headers': {k:v for k,v in item.get('headers', {}).items() if k.lower() in ('date','etag','last-modified','content-type','content-length')}})
    sources = [identity(x) for x in sorted(raw.iterdir()) if x.is_file()]
    source_identities = sources + [identity(EXPOSURE), identity(ROOT / 'MANUAL_ENTITY_CROSSWALK_REVIEW.json'), identity(ROOT / 'DATA_QUALITY_REVIEW_POLICY.json'), identity(ROOT / 'BROWSER_PRIMARY_VIEWS.json')]
    writej('SOURCE_IDENTITIES.json', {'schema':'official-source-exact-identities-v1','raw_files':sources,'analysis_inputs':source_identities,'initial_get_receipt':identity(ROOT/'INITIAL_PUBLIC_GET_RESPONSE.json'),'raw_response_headers_private_only':True})
    writej('AUTHOR160_ENTITY_CROSSWALK.json', {'schema':'source160-entity-crosswalk-v1','normalization':'NFKD; casefold; remove combining marks; remove leading the or trailing (the); retain ASCII alphanumeric. Unique alias matches only; explicit reviewed mappings otherwise.','source_exposure':identity(EXPOSURE),'manual_rules':identity(ROOT/'MANUAL_ENTITY_CROSSWALK_REVIEW.json'),'rows':crosswalk})
    writej('NEW35_ENTITY_AND_CAPITAL_BINDINGS.json', {'schema':'official-new35-binding-v1','country_id_namespace':'UN M49 three-digit statistical identifiers; no sovereignty inference','city_id_namespace':'UNGEGN API cityID','child_alias_zero_parent_ids':'Alias records may contain zero cityID/crM49/geoId; bind through the enclosing validated details object, never through these zeros.','rows':candidates})
    writej('NEW35_FULL_ALIAS_RECORDS.private.json', {'schema':'official-capital-alias-provenance-v1','country_full_aliases_retained_in':'raw/ALL_COUNTRIES.json','records':all_aliases,'answer_policy':'Preserving an alias does not automatically make it an accepted English answer or equate nested places.'})
    writej('CONDITIONAL_34_AND_FIRST32_PROPOSAL.json', {'schema':'source-quality-amendment-preview-v1','status':'Not a frozen executable test set; no target calls or candidate selection.','source_only_new35_m49':unseen,'unamended_known_conflict_free30_m49':raw_eligible,'explicit_amendment_rows':policy['unresolved_or_amendment_rows'],'conditional_amended34_m49':proposed,'conditional_first32_m49':preview,'conditional_unselected_m49':proposed[32:],'full_exposure_union_reconciliation_pending':True,'licensing_and_prompt_token_admission_pending':True,'ready_for_science':False})
    writej('TRANSPORT_RECEIPT_PROJECTION.json', {'schema':'official-source-transport-projection-v1','initial_get_receipt':initial,'batch_calls':calls,'batch_get_attempts':len(calls),'initial_get_count':1,'total_logical_get_attempts':len(calls)+1,'successful_gets':sum(x['complete'] for x in calls)+int(initial['complete']),'failed_gets':sum(not x['complete'] for x in calls),'successful_body_bytes':sum(x['bytes'] or 0 for x in calls)+initial['bytes'],'sum_batch_request_wall_seconds':sum(x['wall_seconds'] or 0 for x in calls),'wall_semantics':'Sum of per-request walls includes concurrent overlaps; not end-to-end wall; initial GET wall unmeasured. Redirect hops and headers/failed-body transfer bytes are not counted. Web search/open calls are separate and not included.','new_target_editor_DAG_calls':0})
    result = {'schema':'official-source-entity-audit-v1','status':'completed_source_audit_not_science_ready','checks':checks,'check_count':len(checks),'failed':sum(not x['passed'] for x in checks),
      'counts':{'author_source_entities':160,'automatic_alias_matches':160-len(manual),'manual_mappings':len(manual),'old_member_entities':158,'old_entities_outside_roster':2,'country_roster':len(country_by_id),'m49_table_rows':len(m49),'city_rows':len(city_rows),'capital_features':len(capital_features),'capital_distinct_country_ids':len({rows_by_id[x]['crM49'] for x in capital_by_id}),'capital_marked_rows':len(row_capital_ids),'new_entities':len(unseen),'new_entities_with_one_joined_capital_and_english_alias':len(candidates),'known_raw_label_conflicts':len(flags),'conservative_unamended_pool':len(raw_eligible),'conditional_amended_pool':len(proposed),'conditional_first32_preview':len(preview)},
      'version':{'api_info':readj(raw/'OPENAPI_V1.json')['info'],'dataset_semantic_version':None,'dataset_as_of_date':None,'binding':'Complete retained HTTP body SHA256 and size. API v1 is an interface version, not a dataset edition. Requests were separate, not an atomic snapshot.'},
      'license':{'openapi_license_field':readj(raw/'OPENAPI_V1.json')['info'].get('license'),'dataset_specific_redistribution_license_verified':False,'generic_terms_source':identity(raw/'UN_TERMS_OF_USE.html'),'copyright_source':identity(raw/'UN_COPYRIGHT.html'),'no_CC_or_public_domain_claim':True,'raw_sources_publication_status':'Private retention; no raw third-party table or whole pages in proposed Git whitelist.'},
      'prior_endpoint_statement':{'source':'Root task instruction before this source investigation','E3_candidate_sha256':'7f03680a8a0df0ee91f5879b36d06cbc2c784bf6905e9e29b3093ff0ffbd817c','E3_program_sha256':'f3958eaf0aa5bfa3d5ae54afc6871fa24fdff07b9cb09438ca001d9321addd2c','Adam_endpoint':'Root already fixed it before new-source acquisition; this branch does not read C quality or choose its version. Exact opaque endpoint pin remains root-owned.'},
      'not_proved':['absence from target or editor pretraining','absence from all undocumented historical prompts','uniform contemporary legal capital status for every country','an explicit open license for the original database','an executable 32-item test set','model accuracy or causal circuit attribution'],
      'new_target_editor_DAG_backward_calls':0,'C_quality_read':False,'raw_sources_unchanged':True,'runtime':{'wall_seconds':time.monotonic()-wall,'cpu_seconds':time.process_time()-cpu}}
    writej('RESULT.json', result)
    print(json.dumps({'status':result['status'],'counts':result['counts'],'check_count':result['check_count'],'failed':result['failed'],'result':identity(OUT/'RESULT.json'),'new_target_editor_DAG_calls':0},ensure_ascii=False))


if __name__ == '__main__':
    main()
