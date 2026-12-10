from pathlib import Path
import re,sys,subprocess,shutil,os
import numpy as np,pandas as pd
root=Path.home()/'Satellite_Routing_Project'
batch=root/'experiments/figure4_day'
old=batch/'OneWeb/DataRate'
out=batch.parent/'oneweb18_check'
ref=root/'source/MA-DRL_Routing_Simulator-main/Post-Processing/2GTsOffline/allLatencies_2_gateways_DataRate_OneWeb.csv'
def read(p):
 return pd.read_csv(p).set_index('Block ID',verify_integrity=True)
def compare(p):
 a=read(ref);b=read(p/'latency.csv');g=read(p/'traffic_manifest.csv')
 assert len(a)==4046 and b.index.isin(g.index).all()
 assert np.allclose(b['Creation Time'],g.loc[b.index,'Creation Time'],rtol=0,atol=1e-9)
 print('\n',p,'generated',len(g),'delivered',len(b),'not delivered by cutoff',len(g)-len(b))
 rows=[]
 for pair,x in a.groupby(['Source','Destination']):
  y=b[(b.Source==pair[0])&(b.Destination==pair[1])]
  shared=x.index.intersection(y.index)
  matched=(x['Creation Time']-g['Creation Time'].reindex(x.index)).abs()<=1e-9
  same=shared.intersection(matched[matched].index)
  diff=(x.loc[same,'Latency']-y.loc[same,'Latency']).abs()*1000
  rows.append([pair[0].split(',')[0],len(x),len(y),len(shared),int(matched.sum()),len(same),diff.max(),1000*x.Latency.median(),1000*y.Latency.median()])
 df=pd.DataFrame(rows,columns=['From','Ref','Run','Shared_delivered_IDs','Ref_times_in_manifest','Paired_deliveries','Max_paired_error_ms','Ref_median_ms','Run_median_ms'])
 print(df.to_string(index=False),flush=True)
 return df
def patch(s):
 for a,b in [(str(old)+'/',str(out)+'/'),('P = 36\n        N = 648','P = 18\n        N = 648'),('len(earth1.LEO)==36 and all(len(p.sats)==18','len(earth1.LEO)==18 and all(len(p.sats)==36'),("'FIG4 geometry', 36, 18","'FIG4 geometry', 18, 36")]:
  assert s.count(a)==1,a
  s=s.replace(a,b)
 assert str(old) not in s and "pathing = 'dataRate'" in s
 compile(s,'simulation.py','exec')
 return s
def stage():
 assert not out.exists(),'Already staged; check queue before retrying.'
 assert (old/'verified.txt').exists()
 compare(old)
 s=patch((old/'simulation.py').read_text())
 header=(batch/'run.slurm').read_text().split('\ncd ')[0]
 assert 'set -eu' in header and 'figure4_day.py' not in header
 header=re.sub(r'^#SBATCH --(?:gres|output|job-name)=.*\n','',header,flags=re.M)
 header=header.replace('set -eu',f'#SBATCH --job-name=oneweb18\n#SBATCH --output={out}/job_%j.out\nset -euC')
 assert '--gres' not in header and str(batch) not in header
 out.mkdir()
 for n in ['inputRL.csv','Gateways.csv']:shutil.copy2(old/n,out/n)
 shutil.copy2(__file__,out/'oneweb_check.py')
 (out/'simulation.py').write_text(s)
 (out/'run.slurm').write_text(header+f'\ncd "{out}"\n"{sys.executable}" -u simulation.py > run.log 2>&1\n"{sys.executable}" oneweb_check.py audit\n')
 subprocess.run(['sbatch',str(out/'run.slurm')],check=True)
def audit():
 for p,n in [(old,'paper36'),(out,'code18')]:compare(p).to_csv(out/(n+'.csv'),index=False)
 a,b=[read(p/'traffic_manifest.csv')['Creation Time'].sort_index() for p in (old,out)]
 print('Identical generated schedule:',a.index.equals(b.index) and np.allclose(a,b,rtol=0,atol=1e-9))
if __name__=='__main__':
 if sys.argv[1:]==['audit']:audit()
 elif not sys.argv[1:]:stage()
 else:sys.exit('Unexpected argument')
