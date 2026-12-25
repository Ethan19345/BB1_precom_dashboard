"""Merge dashboard edits files into the shared edits that everybody sees.
usage: python tools/mergeedits.py <out.json> <edits .json> [<edits .json> ...]
Newest edit per id wins. Seal the output to base/edits.sealed (never commit it readable). Prints counts only."""
import collections, json, sys
out, files, E, by = sys.argv[1], sys.argv[2:], {}, ''
for f in files:
    j = json.load(open(f, encoding='utf8'))
    if j.get('source') != 'BB1 weekly dashboard': print('skipped (not a dashboard edits file)'); continue
    for e in j.get('edits', []):
        if not e.get('id') or e.get('value') in (None, ''): continue
        e = {k: v for k, v in e.items() if k not in ('saved', 'saved_by')}; e['by'] = e.get('by') or j.get('by', '')
        if e['id'] not in E or str(e.get('at', '')) >= str(E[e['id']].get('at', '')): E[e['id']] = e
at = max((str(e.get('at', '')) for e in E.values()), default='')
json.dump(dict(source='BB1 weekly dashboard', at=at, edits=sorted(E.values(), key=lambda e: e['id'])), open(out, 'w', encoding='utf8'), ensure_ascii=False)
print('shared edits:', len(E), dict(collections.Counter(e['type'] for e in E.values())), 'newest', at)
