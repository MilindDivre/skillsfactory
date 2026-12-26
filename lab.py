"""Evaluate pinned public NVIDIA skills locally. Python 3.12+."""
from pathlib import Path
import os,sys,hashlib,json,urllib.request,concurrent.futures as cf,subprocess,csv,re,shutil
os.chdir(Path(__file__).resolve().parent)
lock=json.loads(Path('lock.json').read_text())
def path(lib,p):
    dest=Path('sources',lib,p)
    if not dest.resolve().is_relative_to(Path('sources',lib).resolve()): raise ValueError(p)
    return dest
def fetch(item):
    lib,p=item
    cfg=lock[lib]
    dest=path(lib,p)
    url=f"https://raw.githubusercontent.com/NVIDIA-Omniverse/{cfg['repo']}/{cfg['sha']}/{p}"
    def ok(data):return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()==cfg['files'][p]
    if dest.exists() and ok(dest.read_bytes()):return
    for i in range(3):
        try:
            data=urllib.request.urlopen(url,timeout=35).read()
            if not ok(data):raise ValueError('Git blob mismatch')
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(data)
            return
        except Exception as e:
            if i==2:raise RuntimeError(url) from e
def files(libs):return [(l,p) for l in libs for p in lock[l]['files']]
def audit(libs):
    import yaml
    dest=Path('results')
    dest.mkdir(exist_ok=True)
    names={}
    rows=[]
    for l in libs:
        c=lock[l]
        folder=path(l,c['root']+'skills')
        index={}
        for p in sorted(folder.glob('*/SKILL.md')):
            name=yaml.safe_load(p.read_text(encoding='utf-8-sig').split('---',2)[1])['name']
            names.setdefault(name,[]).append(l)
            index[p.parent.name]=name
        def run(*args):
            proc=subprocess.run(['skillevaluator',args[0],str(folder),*args[1:]],capture_output=True,encoding='utf8',env=dict(os.environ,PYTHONUTF8='1',COLUMNS='150'))
            txt=proc.stdout+proc.stderr
            (dest/(l+'-'+args[0]+'.txt')).write_text(txt,encoding='utf8')
            return txt
        q=run('quality-check','-r','cli')
        h=dest/(l+'.json')
        h.unlink(missing_ok=True)
        run('harness-check','--json',str(h))
        results=json.loads(h.read_text(encoding='utf8'))['harness_compatibility']
        assert len(results)==len(index)==sum(k.endswith('/SKILL.md') for k in c['files'])
        print(l,c['tag'],'preview',len(index),re.findall(r'Average: .*|Overall: .*',q)[:1])
        for folder,tests in results.items():
            key=Path(folder).name
            rows.append(dict(library=l,tag=c['tag'],folder=key,name=index[key],**{t['harness']:t['status'] for t in tests}))
    for row in rows:row['same_name_in']=','.join(x for x in names[row['name']] if x!=row['library'])
    with (dest/'compatibility.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]); w.writeheader();w.writerows(rows)
    print('Shared names:',[n for n,v in names.items() if len(v)>1])
if __name__=='__main__':
    if '--ga-only' in sys.argv:sys.exit('BLOCKED: all three tagged READMEs indicate pre-GA status.')
    if '--preview' not in sys.argv:sys.exit('Use --preview to audit published preview tags or --ga-only to enforce GA.')
    with cf.ThreadPoolExecutor(6) as pool:list(pool.map(fetch,files(lock)))
    audit(lock)
