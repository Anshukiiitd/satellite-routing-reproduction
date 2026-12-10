from pathlib import Path
import re,shutil,sys,subprocess,os,ast
import pandas as pd
root=Path.home()/'Satellite_Routing_Project'
repo=root/'source/MA-DRL_Routing_Simulator-main'
old=root/'experiments/comparison_seed1_20261124_122926'
eight=root/'paper_8gateways/runs/evaluation_10923/frozen_drl'
train=root/'paper_8gateways/runs/offline_seed1_20261125_015808_693324'
methods=['nothing','modelAnticipation','plane','full','combination']
snapshot="""
def snapshot(earth):
    models,names=get_models(earth)
    assert len(models)==len(set(names))==140 and len(earth.gateways)==8
    print('SNAPSHOT 1000 ms; gateway count',len(earth.gateways),'model order',names,flush=True)
    data=generate_test_data(num_samples, include_not_avail=False)
    np.save('probe.npy',data)
    initial=[m.get_weights() for m in models]
    for mode in ['nothing','modelAnticipation','plane','full']:
        for m,w in zip(models,initial):m.set_weights(w)
        if mode=='modelAnticipation':model_anticipation_federate(models,names)
        if mode=='plane':federate_by_plane(models,names)
        if mode=='full':full_federated_learning(models)
        a=compute_full_cka_matrix(models,data)
        np.savetxt(mode+'.csv',a,delimiter=',')
        print(mode,'mean pair CKA',compute_average_cka(a),flush=True)
    raise SystemExit(0)

"""
mid="""
def midpoint(earth,env):
    yield env.timeout(0.1)
    while True:
        a,b=perform_FL(earth)
        earth.CKA.append([a,b,env.now])
        yield env.timeout(0.2)

"""
def replace(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
def build(s,m,d,n,paths):
    for key,v in dict(GTs=[n],outputPath=str(d)+'/',populationMap=str(repo/'Population Map/gpw_v4_population_count_rev11_2020_15_min.tif'),**paths).items():
        indent='    ' if key in ('outputPath','populationMap') else ''
        s,count=re.subn('^'+indent+key+r'[ \t]*=.*$',lambda _:indent+key+' = '+repr(v),s,flags=re.M)
        assert count==1,key
    if n==8:
        s=replace(s,'def perform_FL(earth):',snapshot+'def perform_FL(earth):')
        s=replace(s,'            # Perform Federated Learning\n            if FL_Test:', '            if abs(env.now-1.0)<1e-8: snapshot(self)\n            if False:')
    elif m=='combination':
        s=replace(s,'def perform_FL(earth):',mid+'def perform_FL(earth):')
        s=replace(s,'        env.run(simulationTimelimit)','        env.process(midpoint(earth1,env))\n        env.run(simulationTimelimit)')
    compile(s,'simulation.py','exec')
    return s

def stage(n):
    batch=root/'experiments'/('paper_cka8' if n==8 else 'paper_mauritius3')
    assert not batch.exists(),f'Already staged: {batch}. Do not resubmit blindly.'
    modes=methods[:1] if n==8 else methods
    paths={}
    if n==8:
        for key,prefix in [('nnpath','qNetwork'),('nnpathTarget','qTarget')]:
            matches=list(train.rglob(prefix+'_8GTs.h5'))
            assert len(matches)==1,(key,matches)
            paths[key]=str(matches[0])
    cfg=pd.read_csv(eight/'inputRL.csv' if n==8 else old/'nothing/experiment_input.csv')
    cfg.loc[0,'Test length']=1.01 if n==8 else 1.99
    if n==3:assert list(cfg.Locations[:3])==['Malaga','Los Angeles','Mauritius']
    print('Active locations:',list(cfg.Locations[:n]))
    scripts={}
    for m in modes:
        s=build((old/m/'experiment_script.py').read_text(),m,batch/m,n,paths)
        for key in ['nnpath','nnpathTarget']:
            p=Path(ast.literal_eval(re.search('^'+key+r'\s*=\s*(.+)$',s,re.M)[1]))
            assert p.is_file(),p
        scripts[m]=s
    header='\n'.join(l for l in (root/'comparison.slurm').read_text().splitlines() if l.startswith('#SBATCH') and not any(k in l for k in ['--output','--job-name','--error']))
    batch.mkdir()
    for m,s in scripts.items():
        d=batch/m;d.mkdir()
        (d/'simulation.py').write_text(s)
        cfg.to_csv(d/'inputRL.csv',index=False)
        shutil.copy2((eight if n==8 else repo)/'Gateways.csv',d)
    shutil.copy2(Path(__file__).with_name('plot_cka.py'),batch)
    shutil.copy2(__file__,batch/'stage.py')
    slurm=f"""#!/bin/bash
{header}
#SBATCH --job-name=paper-{n}gt
#SBATCH --output={batch}/job_%A_%a.out
set -eu
export TF_USE_LEGACY_KERAS=1 TF_FORCE_GPU_ALLOW_GROWTH=true MPLBACKEND=Agg PYTHONHASHSEED=1 OMP_NUM_THREADS=4 TF_NUM_INTRAOP_THREADS=4 TF_NUM_INTEROP_THREADS=1
methods=({' '.join(modes)})
cd "{batch}/${{methods[$SLURM_ARRAY_TASK_ID]}}"
"{sys.executable}" -u simulation.py > run.log 2>&1
"{sys.executable}" ../stage.py verify {n}
"""
    (batch/'run.slurm').write_text(slurm)
    print('Folder:',batch,flush=True)
    subprocess.run(['sbatch',f'--array=0-{len(modes)-1}%1',str(batch/'run.slurm')],check=True)
def verify(n):
    import numpy as np
    log=Path('run.log').read_text(errors='replace')
    assert log.count('Q-Network imported')==log.count('Q-Target imported')==140
    if n==8:
        subprocess.run([sys.executable,'../plot_cka.py'],check=True)
    else:
        df=pd.read_csv('csv/allLatencies_3_gateways.csv')
        assert len(df.groupby(['Source','Destination']))==6 and df.Source.str.contains('Mauritius').any() and np.isfinite(df.Latency).all()
        t=pd.read_csv('FL/mean_cka_values.csv')
        step=100 if Path.cwd().name=='combination' else 200
        assert np.isfinite(t.to_numpy()).all() and np.allclose(t.Time_ms,np.arange(step,1990,step))
        assert log.count('MOVEMENT_COMPLETED count=')==9
    print('VERIFIED',Path.cwd())
if __name__=='__main__':
    if sys.argv[1]=='verify':verify(int(sys.argv[2]))
    else:stage({'10':8,'12':3}[sys.argv[1]])
