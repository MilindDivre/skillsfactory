from cases import cases,base
from lab import lock,path
import shutil,sys
case=sys.argv[1]
prompt,mapping=cases[case]
for arm in ['baseline','guided']:
    d=base/'runs'/case/arm
    d.mkdir(parents=True,exist_ok=False)
    shutil.copy(base/'cases'/case/'prompt.txt',d)
    for lib,skills in mapping.items():
        source=path(lib,lock[lib]['root'])
        target=d/'docs'/lib
        target.mkdir(parents=True)
        shutil.copy(source/'README.md',target)
        if arm=='guided':
            for s in skills:
                shutil.copytree(source/'skills'/s,d/'.agents'/'skills'/s)
