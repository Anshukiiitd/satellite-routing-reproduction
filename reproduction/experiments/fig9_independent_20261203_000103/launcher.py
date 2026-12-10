"""Stage three independent Figure 9 simulations on OMNI and submit one batch."""
from pathlib import Path
import os, re, sys, shutil, subprocess, shlex, json
from datetime import datetime
import numpy as np
import pandas as pd

root = Path.home()/"Satellite_Routing_Project"
repo = root/"source/MA-DRL_Routing_Simulator-main"
saved = root/"saved_experiments/kepler_offline_reference_load_cpu_seed1_20261109_151124_304338"
speed = 5805.44/20
dt = 15/speed
methods = {"dijkstra":"dataRate","madrl":"Deep Q-Learning","qrouting":"Q-Learning"}

def build(src, method, out, table):
    settings=dict(pathing=methods[method], Train=False, TrainThis=False, explore=False,
                  importQVals=method!="dijkstra", onlinePhase=method=="madrl", FL_Test=False,
                  movementTime=dt, ndeltas=speed, GTs=[2], saveISLs=False, mixLocs=False,
                  gamma=0.6 if method=="qrouting" else 0.99, rotateFirst=False,
                  nnpath=str(saved/"NNs/qNetwork_2GTs.h5"),nnpathTarget=str(saved/"NNs/qTarget_2GTs.h5"),
                  tablesPath=str(table)+"/")
    for name,val in settings.items():
        src,n=re.subn(rf"^{name}[ \t]*=.*$",lambda _:f"{name} = {val!r}",src,flags=re.M)
        assert n==1,(name,n)
    for name,val in [('outputPath',str(out)+'/'),('populationMap',str(repo/'Population Map/gpw_v4_population_count_rev11_2020_15_min.tif'))]:
        src,n=re.subn(rf"^    {name}[ \t]*=.*$",lambda _:f"    {name} = {val!r}",src,flags=re.M)
        assert n==1,(name,n)
    for line,extra in [
        ('self.nMovs += 1','print("FIG9_MOVE", self.nMovs, env.now, flush=True)'),
        ('print(f"A total of {len(createdBlocks)} data blocks were created")','pd.DataFrame([(b.ID,b.creationTime) for b in createdBlocks],columns=["Block ID","Creation Time"]).to_csv(os.path.join(outputPath,"traffic_manifest.csv"),index=False)')]:
        pat=r"^([ \t]*)"+re.escape(line)+r"[ \t]*$"
        src,n=re.subn(pat,lambda m:m[0]+'\n'+m[1]+extra,src,flags=re.M)
        assert n==1,line
    compile(src,'simulation.py','exec')
    return src

def stage():
    cfg=pd.read_csv(saved/'experiment_input.csv')
    assert str(cfg['Constellation'][0]).lower()=='kepler' and cfg['Test type'][0]=='Latency'
    assert {str(x).strip().lower() for x in cfg.Locations.iloc[:2]}=={'malaga','los angeles'}, cfg.Locations.iloc[:2]
    cfg.loc[0,'Test length']=20.
    candidates=([Path(os.environ['FIG9_QTABLES']).resolve()] if 'FIG9_QTABLES' in os.environ else
        [p for base in ('saved_experiments','experiments') for p in (root/base).rglob('qTablesExport_2GTs') if 'seed1' in str(p).lower() and len(list(p.glob('*.npy')))==140])
    if len(candidates)!=1:
        sys.exit("No unique local seed-1 two-gateway Q-table set. No job submitted. Candidates: "+str(candidates)+"\nLocate the tables from your seed-1 Q-routing training; set FIG9_QTABLES to their directory.")
    table=candidates[0]
    files=list(table.glob('*.npy'))
    assert len(files)==140 and all(np.load(p,mmap_mode='r').shape[-2:]==(2,4) for p in files),table
    for p in [saved/'NNs/qNetwork_2GTs.h5',saved/'NNs/qTarget_2GTs.h5',repo/'Gateways.csv',repo/'Population Map/gpw_v4_population_count_rev11_2020_15_min.tif']: assert p.is_file(),p
    batch=root/'experiments'/('fig9_independent_'+datetime.now().strftime('%Y%m%d_%H%M%S'))
    batch.mkdir(parents=True)
    src=(root/'SimulationRL_omni_cached_cka.py').read_text()
    for m in methods:
        out=batch/m;out.mkdir()
        (out/'simulation.py').write_text(build(src,m,out,table))
        cfg.to_csv(out/'inputRL.csv',index=False);shutil.copy2(repo/'Gateways.csv',out)
    (batch/'settings.json').write_text(json.dumps(dict(seed=1,checkpoint=str(saved),qtables=str(table),duration=20,interval=dt,advance=15,traffic_fraction=float(cfg.Fraction[0]),q_exploration=False),indent=2))
    shutil.copy2(__file__,batch/'launcher.py')
    header='\n'.join(l for l in (root/'comparison.slurm').read_text().splitlines() if l.startswith('#SBATCH') and not any(k in l for k in ('--output','--job-name')))
    script=batch/'run.slurm'
    script.write_text('#!/bin/bash\n'+header+'\n#SBATCH --job-name=fig9-orbit\n#SBATCH --output='+str(batch)+'/job_%j.out\nset -eu\nexport TF_USE_LEGACY_KERAS=1 TF_FORCE_GPU_ALLOW_GROWTH=true MPLBACKEND=Agg PYTHONHASHSEED=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=4 TF_NUM_INTRAOP_THREADS=4 TF_NUM_INTEROP_THREADS=1\ncd '+shlex.quote(str(batch))+'\n'+shlex.quote(sys.executable)+' -u launcher.py run\n')
    print("Run folder:",batch,flush=True)
    subprocess.run(['sbatch',str(script)],check=True)

def run():
    manifests={}
    for m in methods:
        out=Path.cwd()/m
        with (out/'run.log').open('w') as log:
            subprocess.run([sys.executable,'-u','simulation.py'],cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)
        log=(out/'run.log').read_text(errors='replace')
        moves=re.findall(r'^FIG9_MOVE (\d+) ([\d.eE+-]+)',log,re.M)
        assert len(moves)==387 and np.allclose([float(t) for _,t in moves],np.arange(1,388)*dt), (m,len(moves))
        if m=='madrl': assert log.count('Q-Network imported')==140 and log.count('Q-Target imported')==140
        if m=='qrouting': assert '140 Q-Tables imported!' in log
        csv=out/'csv/allLatencies_2_gateways.csv'; d=pd.read_csv(csv)
        assert np.isfinite(d.Latency).all() and d['Creation Time'].max()>19.8 and len(d.groupby(['Source','Destination']))==2
        manifests[m]=pd.read_csv(out/'traffic_manifest.csv').set_index('Block ID',verify_integrity=True)['Creation Time'].sort_index()
        base=manifests['dijkstra'];v=manifests[m]
        match=base.index.equals(v.index) and np.allclose(base,v,rtol=0,atol=1e-9)
        print(m,'movements:',len(moves),'generated:',len(v),'delivered:',len(d),'traffic matches Dijkstra:',match,'CSV:',csv,flush=True)
    print('FIG9 SIMULATIONS COMPLETE')
if __name__=='__main__':
    if sys.argv[1:]==['run']:run()
    elif not sys.argv[1:]:stage()
    else:sys.exit('Unexpected arguments')
