"""Run once from the OMNI project with .venv/bin/python fig9_q_control.py."""
from pathlib import Path
import os, sys, re, json, shutil, subprocess, tarfile, hashlib
import numpy as np
import pandas as pd

root = Path.home() / "Satellite_Routing_Project"
repo = root / "source/MA-DRL_Routing_Simulator-main"
base = root / "experiments/fig9_independent_20261203_000103"
old = base / "qrouting"
batch = base.parent / "fig9_q_explore_seed1"
out = batch / "qrouting"
tables = batch / "input_tables"
source = Path(json.loads((base/"settings.json").read_text())["qtables"])
ref = repo / "Post-Processing/rotation/allLatencies_2_gateways_Q2.csv"
csv = "csv/allLatencies_2_gateways.csv"
names = [f"{i}_{j}.npy" for i in range(7) for j in range(20)]

def stage():
    if batch.exists():
        sys.exit(f"Already staged: {batch}. Check its logs and queue; no job submitted.")
    settings = json.loads((base/"settings.json").read_text())
    src = (old/"simulation.py").read_text()
    for name, before, after in [('tablesPath',settings['qtables'],tables),('outputPath',old,out)]:
        line = name+' = '+repr(str(before)+'/')
        assert src.count(line)==1, name
        src = src.replace(line,name+' = '+repr(str(after)+'/'))
    assert str(base) not in src and "pathing = 'Q-Learning'" in src
    src, count = re.subn(r'^explore = False$', 'explore = True', src, flags=re.M)
    assert count == 1, "Could not verify exploration setting"
    settings['q_exploration'] = True
    compile(src,'simulation.py','exec')
    for p in [ref,old/csv,old/'traffic_manifest.csv',old/'inputRL.csv',old/'Gateways.csv']:
        assert p.is_file(),p
    for n in names:
        a=np.load(source/n,allow_pickle=False)
        assert a.shape==(3,3,3,3,2,4) and not np.isnan(a).any() and not np.isposinf(a).any() and np.isfinite(a).any(-1).all(),n
    slurm=(base/'run.slurm').read_text().replace(str(base),str(batch)).replace('fig9-orbit','fig9-q-explore')
    slurm=re.sub(r'^#SBATCH --gres=gpu:.*\n','',slurm,flags=re.M)
    assert 'launcher.py run' in slurm and str(batch) in slurm and '--gres=' not in slurm
    batch.mkdir();out.mkdir();tables.mkdir()
    for n in names: shutil.copy2(source/n,tables/n)
    for n in ['inputRL.csv','Gateways.csv']: shutil.copy2(old/n,out/n)
    (out/'simulation.py').write_text(src)
    settings.update(qtables=str(tables),source_tables=str(source),baseline_job=11361,
                    input_sha256={n:hashlib.sha256((tables/n).read_bytes()).hexdigest() for n in names})
    (batch/'settings.json').write_text(json.dumps(settings,indent=2))
    shutil.copy2(__file__,batch/'launcher.py')
    (batch/'run.slurm').write_text(slurm)
    print('Control folder:',batch,flush=True)
    subprocess.run(['sbatch',str(batch/'run.slurm')],check=True)

def metrics(path):
    d=pd.read_csv(path)
    assert d['Block ID'].is_unique and np.isfinite(d.Latency).all()
    d['index']=d['Block ID'].str.split('_').str[-1].astype(int)
    result={}
    for pair,g in d.groupby(['Source','Destination']):
        assert len(g)>=150 and g['Creation Time'].max()>19.8
        result[pair]=float((1000*g.sort_values('index').Latency).rolling(150).mean().median())
    assert len(result)==2
    return result

def run():
    assert Path.cwd()==batch
    with (out/'run.log').open('x') as log:
        subprocess.run([sys.executable,'-u','simulation.py'],cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True)
    log=(out/'run.log').read_text(errors='replace')
    assert '140 Q-Tables imported!' in log and str(tables) in log
    def moves(s):return re.findall(r'^FIG9_MOVE (\d+) ([\d.eE+-]+)',s,re.M)
    assert len(moves(log))==387 and moves(log)==moves((old/'run.log').read_text(errors='replace'))
    def traffic(p):return pd.read_csv(p/'traffic_manifest.csv').set_index('Block ID',verify_integrity=True).sort_index()
    a,b=traffic(old),traffic(out)
    pd.testing.assert_frame_equal(a,b,rtol=0,atol=1e-9)
    print('VERIFIED: 140 imported tables, 387 matching movements,',len(b),'matched generated packets.')
    for folder,initial in [(old,Path(json.loads((base/'settings.json').read_text())['qtables'])),(out,tables)]:
        final=folder/'qTablesExport_2GTs'
        if all((final/n).exists() and (initial/n).exists() for n in names):
            changed=sum(np.count_nonzero(np.load(initial/n)!=np.load(final/n)) for n in names)
            print(folder.parent.name,'Q entries changed by end of run:',changed)
    x,y,z=map(metrics,[old/csv,out/csv,ref])
    assert x.keys()==y.keys()==z.keys()
    rows=[[s,t,x[k],y[k],z[k],x[k]-y[k],y[k]-z[k]] for k in x for s,t in [k]]
    df=pd.DataFrame(rows,columns=['Source','Destination','Independent_ms','Explore_on_ms','Reference_ms','Reduction_ms','Remaining_gap_ms'])
    df.to_csv('comparison.csv',index=False)
    print('Median of 150-packet rolling mean latency:')
    print(df.round(3).to_string(index=False))
    job=os.environ['SLURM_JOB_ID']
    print('CONTROL COMPLETE; packaging evidence',flush=True)
    with tarfile.open(f'fig9_explore_{job}.tar.gz','w:gz') as archive:
        for p in ['settings.json','run.slurm','launcher.py','comparison.csv',f'job_{job}.out',
                  'qrouting/run.log','qrouting/logfile.log','qrouting/simulation.py','qrouting/inputRL.csv',
                  'qrouting/Gateways.csv','qrouting/traffic_manifest.csv','qrouting/'+csv]:
            archive.add(p)

if __name__=='__main__':
    if sys.argv[1:]==['run']:run()
    elif not sys.argv[1:]:stage()
    else:sys.exit('Unexpected arguments')
