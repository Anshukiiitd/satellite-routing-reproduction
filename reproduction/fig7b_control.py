from pathlib import Path
import sys,subprocess,shutil,hashlib,re,os
import numpy as np
import pandas as pd
root=Path.home()/'Satellite_Routing_Project'
base=root/'paper_8gateways/runs/evaluation_10923'
out=root/'experiments/fig7b_f01'
repo=root/'source/MA-DRL_Routing_Simulator-main'
methods={'dijkstra':'_DataRate','frozen_drl':''}
hashes={'dijkstra/evaluation_script.py': 'ea077cc0c0ffab2f5aa7ea0d5e4c71424271244fe42f42d22f24362e172ab17d', 'dijkstra/inputRL.csv': '6b80297aa718f8c7ba3fe61192f4676c12d7a287cf232e2619bc11142bc34688', 'dijkstra/allLatencies_8_gateways_DataRate.csv': '6a71847fb4edc3246e827471d0709c8f9a02731f40c97e56427fb066b980aaa0', 'frozen_drl/evaluation_script.py': '825486264ce27d25b51f891bc35de1b5a6c3d7aff9c0e8cdf4a882fefd61844d', 'frozen_drl/inputRL.csv': '6b80297aa718f8c7ba3fe61192f4676c12d7a287cf232e2619bc11142bc34688', 'frozen_drl/allLatencies_8_gateways.csv': 'bc08605144c709d82a0854bdaf747440cdccc7eb482864c2a2ea4fb40e23d26b'}
def ref(m):return repo/('Post-Processing/CDF/allLatencies_8_gateways'+methods[m]+'.csv')
def prepare(m,code,cfg,src,d):
 assert code.count(str(src))==1 and cfg.count(',0.5,Latency,4.0')==1
 code=code.replace(str(src),str(d))
 compile(code,'evaluation_script.py','exec')
 return code,cfg.replace(',0.5,Latency,4.0',',0.1,Latency,2.0')
def stage():
 if out.exists():sys.exit('Already staged: check queue and logs.')
 scripts={}
 for m in methods:
  src=base/m
  for p in [src/'evaluation_script.py',src/'inputRL.csv',ref(m)]:
   assert hashlib.sha256(p.read_bytes()).hexdigest()==hashes[m+'/'+p.name],str(p)
  assert (src/'Gateways.csv').is_file()
  scripts[m]=prepare(m,(src/'evaluation_script.py').read_text(),(src/'inputRL.csv').read_text(),src,out/m)
 assert (base/'dijkstra/Gateways.csv').read_bytes()==(base/'frozen_drl/Gateways.csv').read_bytes()
 for key in ['nnpath','nnpathTarget']:
  p=Path(re.search("^"+key+" = '([^']+)'",scripts['frozen_drl'][0],re.M)[1])
  assert p.is_file(),p
 out.mkdir()
 for m,(s,cfg) in scripts.items():
  d=out/m;d.mkdir()
  (d/'evaluation_script.py').write_text(s)
  (d/'inputRL.csv').write_text(cfg)
  shutil.copy2(base/m/'Gateways.csv',d)
 shutil.copy2(__file__,out/'fig7b_control.py')
 job=out/'run.slurm'
 job.write_text(f"""#!/bin/bash
#SBATCH --account=vivekb
#SBATCH --partition=short
#SBATCH --qos=short
#SBATCH --job-name=fig7b-f01
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --gres=gpu:3g.71gb:1
#SBATCH --time=06:00:00
#SBATCH --output={out}/job_%j.out
set -eu
export TF_USE_LEGACY_KERAS=1 TF_FORCE_GPU_ALLOW_GROWTH=true MPLBACKEND=Agg PYTHONHASHSEED=1 OMP_NUM_THREADS=4 TF_NUM_INTRAOP_THREADS=4 TF_NUM_INTEROP_THREADS=1
cd "{out}"
"{sys.executable}" -u fig7b_control.py run
""")
 subprocess.run(['sbatch',str(job)],check=True)
def read(p):return pd.read_csv(p).set_index('Block ID',verify_integrity=True).sort_index()
def same(a,b):
 return a.index.equals(b.index) and np.allclose(a,b,rtol=0,atol=1e-9)
def match(a,b):
 return all(a[k].equals(b[k]) for k in ['Source','Destination']) and all(same(a[k],b[k]) for k in ['Creation Time','Arrival Time','Latency'])
def run():
 rows=[];curves={}
 for m in methods:
  d=out/m;print('START',m)
  with (d/'run.log').open('x') as log:
   subprocess.run([sys.executable,'-u','evaluation_script.py'],cwd=d,stdout=log,stderr=subprocess.STDOUT,check=True,
    env=dict(os.environ,CUDA_VISIBLE_DEVICES='-1') if m=='dijkstra' else None)
  if m=='frozen_drl':
   log=(d/'run.log').read_text(errors='replace')
   assert 'Wrong Neural Network path' not in log and 'Q-Network imported' in log
  a=read(ref(m));b=read(d/'csv/allLatencies_8_gateways.csv');g=read(d/'traffic_manifest.csv')['Creation Time']
  assert b['Arrival Time'].between(0,2+1e-9).all() and np.isfinite(b.Latency).all() and same(b['Creation Time'],g.loc[b.index])
  hits=((g.reindex(a.index)-a['Creation Time']).abs()<=1e-9).sum()
  print('Generated:',len(g),'reference creation times matched:',hits,'/',len(a))
  for name,v in [('Reference',a),('OMNI',b)]:
   curves[m,name]=np.sort(v.Latency.to_numpy()*1000)
   rows.append([m,name,len(v),*np.quantile(curves[m,name],[.5,.9,.95])])
  table=pd.DataFrame(rows,columns='Method Dataset Delivered P50_ms P90_ms P95_ms'.split())
  table.to_csv(out/'summary.csv',index=False);print(table.to_string(index=False))
  print('Delivered packet match within 1 ns:',match(a,b))
  if m=='dijkstra':
   if len(a)!=18253 or not match(a,b):sys.exit('STOP: shortest path differs; DRL skipped.')
   baseline=g
  else:
   if not same(g,baseline):sys.exit('STOP: generated schedules differ.')
   print('Generated schedules match. P90 gap (ms):',rows[3][4]-rows[1][4])
 import matplotlib.pyplot as plt
 for (m,name),x in curves.items():
  plt.plot(x,np.arange(1,len(x)+1)/len(x),color='C0' if m=='dijkstra' else 'C1',ls='-' if name=='Reference' else '--',label=m+' / '+name)
 plt.xlabel('End-to-end latency (ms)');plt.ylabel('Empirical CDF');plt.legend();plt.tight_layout();plt.savefig(out/'Figure7b.png',dpi=200)
if __name__=='__main__':
 if not sys.argv[1:]:stage()
 elif sys.argv[1:]==['run']:run()
 else:sys.exit('Unknown argument')
