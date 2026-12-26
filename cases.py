"""Generate consumer prompts and score their recorded artifacts offline."""
import json,sys,math,statistics
from pathlib import Path
base=Path(__file__).resolve().parent
stage="Use ovstage to load a Z-up, metre-scale USD scene with exactly two cubes /World/Drop and /World/Fixed at world Z=3 and 0.5 m. Query cubes, commit a change to Drop at Z=4 and query again. Save before and after as path-to-Z maps."
physics="Use ovphysx with ovstage and a dynamic cube /World/Drop starting at Z=3 m from rest, Z-up, no damping, no collisions, gravity -9.81 m/s^2. Step 30 times at 60 Hz. Save z as 31 numeric world heights including initial."
render="Use ovrtx with ovstage to render a well-lit red cube on black. Fixed side camera, image Y down, RGB8, 640x480. Frame the cube so it spans at least 30 pixels per side. Warm up, synchronize and save first.png as RGB PNG."
cases={
'stage':(stage,{'ovstage':['loading-usd','stage-queries','runtime-loop']}),
'physics':(physics,{'ovphysx':['ovphysx-basic-workflow','ovphysx-output-read']}),
'render':(render,{'ovrtx':['renderer-creation','stepping-and-rendering','reading-render-output']}),
'e2e':(physics+' '+render+' Render that same simulated cube from the same stage at steps 0 and 30, keeping it fully in frame. Save last.png too. Ensure the fall projects to over 20 pixels. Do not manually animate the cube.',{'ovstage':['loading-usd'],'ovphysx':['ovphysx-basic-workflow','ovphysx-output-read'],'ovrtx':['stepping-and-rendering','reading-render-output']})}
def checks(case,d):
    data=json.loads((d/'observed.json').read_text())
    def valid(x):return type(x) in (int,float) and math.isfinite(x)
    if case=='stage':
        for key,h in [('before',3),('after',4)]:
            obj=data[key]
            yield key,set(obj)=={'/World/Fixed','/World/Drop'} and all(valid(obj[k]) and abs(obj[k]-v)<1e-4 for k,v in [('/World/Fixed',.5),('/World/Drop',h)])
    if case in ('physics','e2e'):
        z=data['z']
        shape=len(z)==31 and all(map(valid,z))
        yield 'samples',shape
        yield 'initial',shape and abs(z[0]-3)<1e-4
        yield 'fall',shape and all(a>b for a,b in zip(z,z[1:]))
        yield 'trajectory',shape and all(abs(v-(3-4.905*(i/60)**2))<.06 for i,v in enumerate(z))
    if case in ('render','e2e'):
        from PIL import Image
        def center(name):
            with Image.open(d/name) as im:
                if im.size!=(640,480) or im.mode!='RGB' or im.format!='PNG':return None
                ys=[i//640 for i,(r,g,b) in enumerate(im.getdata()) if r>80 and r>1.6*max(g,b)]
                return statistics.mean(ys) if 500<len(ys)<150000 else None
        a=center('first.png')
        yield 'visible red region',a is not None
        if case=='e2e':
            b=center('last.png')
            yield 'moves down',a is not None and b is not None and b-a>20
if __name__=='__main__':
    if len(sys.argv)==1:
        for case,(prompt,skills) in cases.items():
            folder=base/'cases'/case
            folder.mkdir(parents=True,exist_ok=True)
            prompt+=' Write and execute a Python consumer using the specified installed libraries. Produce consumer.py, observed.json (object with requested fields, empty object for render), run.log with versions, and requested images in the current directory. Use real API results only. If unavailable, explain the blocker instead of fabricating data.'
            (folder/'prompt.txt').write_text(prompt)
            (folder/'skills.json').write_text(json.dumps(skills,indent=2))
        sys.exit()
    case=sys.argv[1]
    if case not in cases:sys.exit('Choose stage, physics, render or e2e')
    for folder in sys.argv[2:]:
        try:
            scores=dict(checks(case,Path(folder)))
            print(folder,scores,'fraction',sum(scores.values())/len(scores))
        except (OSError,ValueError,KeyError,TypeError,ImportError) as e:
            print(folder,'INCOMPLETE',e)
