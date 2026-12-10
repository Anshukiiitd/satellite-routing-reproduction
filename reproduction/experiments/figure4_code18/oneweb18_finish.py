from pathlib import Path
import sys, shutil, subprocess, os
import numpy as np
import pandas as pd
import figure4_day as f
old=f.work
new=old.with_name('figure4_code18')
sp=old.with_name('oneweb18_check')
methods=('DataRate','Q','DRL')
pair=['Source','Destination']
def read(p):
 a=pd.read_csv(p).set_index('Block ID',verify_integrity=True).sort_index()
 assert len(a) and not a.index.hasnans and np.isfinite(a['Creation Time']).all()
 return a
def same(a,b):
 return (a.index.equals(b.index) and np.allclose(a['Creation Time'],b['Creation Time'],rtol=0,atol=1e-9)
         and all(a[k].equals(b[k]) for k in pair if k in a and k in b))
def reference(m):
 return read(f.repo/f'Post-Processing/2GTsOffline/allLatencies_2_gateways_{m}_OneWeb.csv')
def baseline():
 a=read(sp/'latency.csv');b=reference('DataRate')
 assert len(a)==4046 and same(a,b) and a.Latency.equals(b.Latency),'Baseline differs from reference'
 g=read(sp/'traffic_manifest.csv')
 assert len(g)==4171 and same(a,g.loc[a.index])
 return g
def patch(s,src,d):
 for x,y in [(str(src)+'/',str(d)+'/'),('P = 36\n        N = 648','P = 18\n        N = 648'),
 ('len(earth1.LEO)==36 and all(len(p.sats)==18','len(earth1.LEO)==18 and all(len(p.sats)==36'),
 ("'FIG4 geometry', 36, 18","'FIG4 geometry', 18, 36")]:
  assert s.count(x)==1,x
  s=s.replace(x,y)
 assert str(src) not in s
 compile(s,'simulation.py','exec')
 return s
def stage():
 if new.exists():sys.exit('Already staged. Check the queue before retrying.')
 baseline()
 scripts={}
 for m in methods[1:]:
  src=old/'OneWeb'/m
  for n in ('inputRL.csv','Gateways.csv'):assert (src/n).read_bytes()==(sp/n).read_bytes(),n
  scripts[m]=patch((src/'simulation.py').read_text(),src,new/'OneWeb'/m)
  assert 'pathing = '+repr(f.methods[m]) in scripts[m]
  reference(m)
 job=(old/'run.slurm').read_text()
 assert job.count('figure4_day.py run')==1 and str(old) in job
 job=job.replace(str(old),str(new)).replace('figure4_day.py run','oneweb18_finish.py run')
 new.mkdir()
 for m,s in scripts.items():
  d=new/'OneWeb'/m;d.mkdir(parents=True)
  for n in ('inputRL.csv','Gateways.csv'):shutil.copy2(sp/n,d/n)
  (d/'simulation.py').write_text(s)
 (new/'OneWeb/DataRate').symlink_to(sp)
 for c in ('Iridium','Kepler','Starlink'):(new/c).symlink_to(old/c)
 shutil.copy2(__file__,new/'oneweb18_finish.py')
 shutil.copy2(f.__file__,new/'figure4_day.py')
 (new/'README.txt').write_text('OneWeb: released code layout 18 x 36. Paper layout 36 x 18 remains in ../figure4_day. DataRate and other constellations are links; include their targets when exporting. Use oneweb18_finish.py collect only.')
 (new/'run.slurm').write_text(job)
 subprocess.run(['sbatch','--array=2','--job-name=oneweb18',str(new/'run.slurm')],check=True)
def collect():
 g=baseline();rows=[];ok=True
 for m in methods:
  d=new/'OneWeb'/m
  if m!='DataRate' and not (d/'verified.txt').exists():sys.exit('Not verified: '+m)
  h=read(d/'traffic_manifest.csv');a=read(d/'latency.csv');b=reference(m)
  assert same(a,h.loc[a.index]) and np.isfinite(a.Latency).all()
  match=same(g,h) and set(g.columns)==set(h.columns)
  ok &= match
  assert set(a.groupby(pair).groups)==set(b.groupby(pair).groups)
  for key,r in b.groupby(pair):
   t=a.groupby(pair).get_group(key)
   ids=r.index.intersection(t.index)
   ids=ids[(r.loc[ids,'Creation Time']-t.loc[ids,'Creation Time']).abs()<=1e-9]
   err=1000*(r.loc[ids,'Latency']-t.loc[ids,'Latency']).abs()
   rows.append([m,key[0].split(',')[0],len(h),match,len(r),len(t),len(ids),err.max(),1000*r.Latency.median(),1000*t.Latency.median()])
 df=pd.DataFrame(rows,columns='Method From Generated_total Schedule_match Ref Run Paired Max_error_ms Ref_median_ms Run_median_ms'.split())
 df.to_csv(new/'OneWeb_audit.csv',index=False)
 print(df.to_string(index=False),flush=True)
 if not ok:sys.exit('Schedule mismatch. No combined plot generated.')
 for c in ('Iridium','Kepler','Starlink'):
  if not all((new/c/m/'verified.txt').exists() for m in methods):
   print('Waiting for',c,'; run collect later.');return
 f.work=new;f.plot()
 print('Saved',new/'Independent_Figure4.pdf')
if __name__=='__main__':
 if not sys.argv[1:]:stage()
 elif sys.argv[1:]==['run']:
  assert os.environ['SLURM_ARRAY_TASK_ID']=='2' and list(f.cases)[2]=='OneWeb'
  f.work=new;f.cases['OneWeb']=(2,18,36);f.methods={m:f.methods[m] for m in methods[1:]}
  f.run();collect()
 elif sys.argv[1:]==['collect']:collect()
 else:sys.exit('Unknown command')
