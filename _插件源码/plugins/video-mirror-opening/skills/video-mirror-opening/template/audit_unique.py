"""Verify a single-use edit: unique assets, disjoint source ranges, no looping."""
from pathlib import Path
import json,hashlib,math

def audit(c,root):
    root=Path(root);records=json.loads((root/'assets/sources.json').read_text('utf8'))['sources']
    names=c['images']+c.get('wall_images',[])
    assert len(names)==len(set(names)),'An asset is assigned to more than one shot/slot'
    assert set(names)=={r['file'] for r in records},'Unused or missing source records'
    assert len(c['images'])==len(c['cut_times']),'Shot count differs from cue count'
    assert len(c['shots'])==len(c['images']),'Missing shot schedule'
    hashes={};seen_ids=set()
    for record in records:
        name=record['file'];digest=hashlib.sha256((root/'assets'/name).read_bytes()).hexdigest()
        assert digest not in hashes,('Duplicate content',name,hashes.get(digest))
        hashes[digest]=name
        assert record['scene_id'] not in seen_ids,('Repeated source scene',record['scene_id'])
        seen_ids.add(record['scene_id'])
    for i,a in enumerate(records):
        for b in records[i+1:]:
            if a['source']==b['source']:
                overlap=min(a['source_in']+a['duration'],b['source_in']+b['duration'])-max(a['source_in'],b['source_in'])
                assert overlap<=.0001,('Overlapping source footage',a['file'],b['file'],overlap)
    for i,shot in enumerate(c['shots']):
        assert shot['file']==c['images'][i]
        assert abs(shot['start']-c['cut_times'][i])<.0001
        assert shot['end']>shot['start']
        assert i==0 or abs(shot['start']-c['shots'][i-1]['end'])<.0001
        record=next(r for r in records if r['file']==shot['file'])
        assert record['duration']+.001>=shot['end']-shot['start']
        assert shot['loop'] is False
    assert abs(c['shots'][-1]['end']-c['duration'])<.001
    source=(root/'render.py').read_text('utf8')
    assert '%len(c[\'images\'])' not in source and '%max(count' not in source,'Looping code remains'
    return dict(passed=True,unique_assets=len(names),unique_main_shots=len(c['images']),unique_wall_slots=len(c.get('wall_images',[])),duplicate_file_hashes=0,reused_scene_ids=0,overlapping_source_intervals=0,looping_shots=0,scope='This export: asset hashes, recorded source scenes/ranges and schedule. Not semantic recognition of all animation artwork.')

if __name__=='__main__':
    import sys
    p=Path(sys.argv[1]).resolve();c=json.loads(p.read_text('utf8'));result=audit(c,p.parent)
    (p.parent/'uniqueness.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
    print(json.dumps(result))
