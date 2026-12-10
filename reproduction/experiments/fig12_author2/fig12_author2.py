from pathlib import Path
import hashlib,sys,subprocess,shutil,re
import numpy as np
import pandas as pd
root=Path.home()/'Satellite_Routing_Project'
base=root/'experiments/fig12_baseline31'
out=base.with_name('fig12_author2')
repo=root/'source/MA-DRL_Routing_Simulator-main'
ref=repo/'Post-Processing/FL/Performance/Latency/allLatencies_3_gateways_nothing.csv'
lat='nothing/csv/allLatencies_3_gateways.csv'
man='nothing/traffic_manifest.csv'
HASHES={'experiments/fig12_baseline31/stage.py': '8d2358cbee08d3e606fa0c1212d477b3487f11df3d1d20762f3a34aa18529d74', 'experiments/fig12_baseline31/run.slurm': 'c8f714eeabfef2b051ed305f19549dfb371b22c25aaceb93bc9c7434c27a8851', 'experiments/fig12_baseline31/nothing/simulation.py': '8d4cbd2b6b6dea3c16dbbd7e9087aececa520bd627c2c17d066ab08d716145d7', 'experiments/fig12_baseline31/nothing/inputRL.csv': 'b575d9efab721658f0b22f76369a8290c4f4319810087ac5279177edf389d497', 'experiments/fig12_baseline31/nothing/Gateways.csv': '9de5ca0330cdfca0ea7f74e2c88b419f7a4fe1ed4ef86873df97c81c4410d01b', 'experiments/fig12_baseline31/nothing/csv/allLatencies_3_gateways.csv': 'a7a94b2aef0729315bd67de5d80011f2cfc27481c3e927d4ec37d0d0c38f0464', 'experiments/fig12_baseline31/nothing/traffic_manifest.csv': '46848d20287a0616441226098bad16a2dfde2a8c56a3e235b4b85e227cde836f', 'source/MA-DRL_Routing_Simulator-main/Post-Processing/FL/Performance/Latency/allLatencies_3_gateways_nothing.csv': '8ebdc9ac16a2bc2f54b1ba0dd78bf4f83f216e8ba70da0cec08041e155193117', 'source/MA-DRL_Routing_Simulator-main/pre_trained_NNs/qNetwork_2GTs.h5': '801e09aeb6612b7231430a5c28d951e8776c1f19b615cb2b7649019492fdbc3b', 'source/MA-DRL_Routing_Simulator-main/pre_trained_NNs/qTarget_2GTs.h5': 'e7c90ffa7dc642f5656b3f131723f82f5cd27492b67435308bbf0816c9691653'}
def check():
 for rel,digest in HASHES.items():
  p=root/rel
  if hashlib.sha256(p.read_bytes()).hexdigest()!=digest:raise ValueError('Unexpected input: '+str(p))
def stage():
 if out.exists():sys.exit('Already staged. Check queue and logs.')
 check()
 s=(base/'nothing/simulation.py').read_text()
 assert s.count(str(base))==1
 s=s.replace(str(base),str(out))
 for key,name in [('nnpath','qNetwork'),('nnpathTarget','qTarget')]:
  p=repo/'pre_trained_NNs'/(name+'_2GTs.h5')
  s,n=re.subn('^'+key+' = .*$',lambda _:key+' = '+repr(str(p)),s,flags=re.M)
  assert n==1
 compile(s,'simulation.py','exec')
 j=(base/'run.slurm').read_text().replace(str(base),str(out)).replace('fig12-list31','fig12-author2').replace('../fig12_baseline31.py audit','../fig12_author2.py audit')
 out.mkdir()
 (out/'nothing').mkdir()
 for n in ('stage.py','nothing/inputRL.csv','nothing/Gateways.csv'):shutil.copy2(base/n,out/n)
 shutil.copy2(__file__,out/'fig12_author2.py')
 (out/'nothing/simulation.py').write_text(s)
 (out/'run.slurm').write_text(j)
 subprocess.run(['sbatch','--array=0',str(out/'run.slurm')],check=True)
def read(p):return pd.read_csv(p).set_index('Block ID',verify_integrity=True).sort_index()
def audit():
 check()
 log=(out/'nothing/run.log').read_text(errors='replace')
 assert 'Wrong Neural Network path' not in log and 'Q-Network imported!' in log and 'Q-Target imported!' in log
 g,h=read(base/man),read(out/man)
 a=read(ref);a=a[a['Arrival Time']<=1.01]
 for limit in (1.01,np.inf):
  x,y=[v[v['Creation Time']<=limit] for v in (g,h)]
  same=x.index.equals(y.index) and np.allclose(x['Creation Time'],y['Creation Time'],atol=1e-9,rtol=0)
  print('Schedule match through',limit,'s:',same,'generated:',len(x),len(y))
  if not same:print('Traffic differs; do not attribute delay differences solely to routing.')
 print('Reference IDs and creation times matched:',((h['Creation Time'].reindex(a.index)-a['Creation Time']).abs()<=1e-9).sum(),'/',len(a))
 rows=[];first=[]
 for name,d in [('Reference',a),('Local2',read(base/lat)),('Author2',read(out/lat))]:
  if name=='Author2':assert np.allclose(d['Creation Time'],h.loc[d.index,'Creation Time'],rtol=0,atol=1e-9)
  v=d[d['Arrival Time']<=1.01]
  for src,id_ in [('All',None),('Los Angeles','1_10_0'),('Malaga','0_10_0')]:
   t=v if not id_ else v[v.Source.str.startswith(src)&v.Destination.str.startswith('Maur')]
   rows.append([name,src,len(t),1000*t.QueueTime.mean(),1000*t.Latency.quantile(.95)])
   if id_:
    r=d.reindex([id_]).iloc[0]
    first.append([name,src,id_,1000*r['Creation Time'],1000*r.PropTime,1000*r.QueueTime,1000*r.Latency])
 for label,data,cols in [('comparison',rows,'Run From Delivered Mean_queue_ms P95_ms'),('first_packets',first,'Run From ID Created_ms Prop_ms Queue_ms Latency_ms')]:
  df=pd.DataFrame(data,columns=cols.split());df.to_csv(out/(label+'.csv'),index=False)
  print(label,'(named routes end in Mauritius; NaN = unavailable)')
  print(df.round(3).to_string(index=False))
if __name__=='__main__':
 if not sys.argv[1:]:stage()
 elif sys.argv[1:]==['audit']:audit()
 else:sys.exit('Unknown argument')
