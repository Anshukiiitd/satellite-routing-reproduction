"""OMNI: stage once, submit run.slurm with --array=0-3%2, then collect."""
from pathlib import Path
import os,sys,re,shutil,subprocess,tarfile,hashlib
import numpy as np,pandas as pd
root=Path.home()/'Satellite_Routing_Project'
base=root/'experiments/paper_mauritius3'
work=base.with_name('figure4_day')
repo=root/'source/MA-DRL_Routing_Simulator-main'
cases={'Iridium':(4,6,11),'Kepler':(2,7,20),'OneWeb':(2,36,18),'Starlink':(1,72,22)}
methods={'DataRate':'dataRate','Q':'Q-Learning','DRL':'Deep Q-Learning'}
def build(s,c,m,d):
 dur,P,N=cases[c];learn=m!='DataRate'
 for k,v in dict(GTs=[2],onlinePhase=False,FL_Test=False,importQVals=False,explore=learn,Train=learn,TrainThis=learn,
                 movementTime=10,ndeltas=1,rotateFirst=False,mixLocs=False,gamma=.6 if m=='Q' else .99,
                 pathing=methods[m],outputPath=str(d)+'/').items():
  indent='    ' if k=='outputPath' else ''
  s,count=re.subn('^'+indent+k+r'[ \t]*=.*$',lambda _:indent+k+' = '+repr(v),s,flags=re.M)
  assert count==1,k
 if c=='OneWeb':
  old='P = 18\n        N = 648'
  assert s.count(old)==1
  s=s.replace(old,'P = 36\n        N = 648')
 mark='        earth1.outputPath = outputPath'
 assert s.count(mark)==1
 s=s.replace(mark,mark+f"""
        assert len(earth1.LEO)=={P} and all(len(p.sats)=={N} for p in earth1.LEO)
        assert len(earth1.gateways)==2 and not importQVals and not onlinePhase and explore=={learn}
        print('FIG4 geometry', {P}, {N}, 'routing',pathing,'train',Train,'explore',explore,flush=True)
""")
 mark="            print(f'DataBlocks lost: {earth1.lostBlocks}')"
 assert s.count(mark)==1
 s=s.replace(mark,mark+"""
            df=pd.DataFrame(allLatencies,columns=['Creation Time','Latency','Arrival Time','Source','Destination','Block ID','QueueTime','TxTime','PropTime'])
            df.to_csv('latency.csv',index=False)
            if explore:
                eps=earth1.DDQNA.epsilon if pathing=='Deep Q-Learning' else earth1.epsilon
                assert len(eps)>0
                pd.DataFrame(eps,columns=['epsilon','time']).to_csv('epsilon.csv',index=False)
            if inputParams['Constellation'][0]=='Kepler' and pathing=='Deep Q-Learning':
                plot_packet_latencies_and_uplink_downlink_throughput(blocks,outputPath,bins_num=30,save=True,plot_separately=False)
                plot_throughput_cdf(blocks,outputPath,bins_num=100,save=True,plot_separately=False)
            print("FIG4 EXPORT COMPLETE",flush=True)
            raise SystemExit(0)
""")
 compile(s,'simulation.py','exec')
 return s
def stage():
 assert not work.exists(),'Already staged; check queue before submitting.'
 cfg=pd.read_csv(base/'nothing/inputRL.csv',keep_default_na=False,dtype=str)
 assert len(cfg)==18 and list(cfg.Locations[:2])==['Malaga','Los Angeles']
 src=(base/'nothing/simulation.py').read_text()
 scripts={(c,m):build(src,c,m,work/c/m) for c in cases for m in methods}
 header=(base/'run.slurm').read_text().split('methods=(')[0].replace(str(base),str(work)).replace('paper-3gt','figure4')
 assert str(work) in header and 'set -eu' in header
 work.mkdir()
 for (c,m),s in scripts.items():
  d=work/c/m;d.mkdir(parents=True)
  cfg.loc[0,['Constellation','Fraction','Test length']]=['Iridium_NEXT' if c=='Iridium' else c,'1.0',str(cases[c][0])]
  cfg.to_csv(d/'inputRL.csv',index=False);shutil.copy2(base/'nothing/Gateways.csv',d)
  (d/'simulation.py').write_text(s)
 shutil.copy2(__file__,work/'figure4_day.py')
 (work/'run.slurm').write_text(header+f'cd "{work}"\n"{sys.executable}" -u figure4_day.py run\n')
 print("READY",work)
def run():
 c=list(cases)[int(os.environ['SLURM_ARRAY_TASK_ID'])]
 failures=[]
 for m in methods:
  d=work/c/m
  if (d/'verified.txt').exists():continue
  print('START',c,m,flush=True)
  try:
   with (d/('run_'+os.environ['SLURM_JOB_ID']+'.log')).open('x') as f:
    subprocess.run([sys.executable,'-u','simulation.py'],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True)
   a=pd.read_csv(d/'latency.csv')
   assert a['Block ID'].is_unique and np.isfinite(a.Latency).all() and a['Arrival Time'].max()>.9*cases[c][0]
   counts=a.groupby(['Source','Destination']).size()
   assert len(counts)==2 and counts.min()>=20
   assert np.allclose(a['Arrival Time']-a['Creation Time'],a.Latency)
   if m!='DataRate':
    e=pd.read_csv(d/'epsilon.csv')
    assert len(e) and e.epsilon.between(0,1).all()
   (d/'verified.txt').write_text(os.environ['SLURM_JOB_ID'])
   print('VERIFIED',c,m,len(a),flush=True)
  except Exception as ex:
   failures.append(m);print('FAILED',c,m,repr(ex),flush=True)
 if failures:sys.exit(str(failures))
def plot(reference=False):
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 from matplotlib.backends.backend_pdf import PdfPages
 tag='Authors_reference' if reference else 'Independent'
 folder=repo/'Post-Processing/2GTsOffline'
 rows=[]
 with PdfPages(work/(tag+'_Figure4.pdf')) as pdf:
  for clock in ['Creation Time','Arrival Time']:
   for source,direction in [('Malaga','Málaga → Los Angeles'),('Los Angeles','Los Angeles → Málaga')]:
    fig,axes=plt.subplots(2,2,figsize=(12,7.5),layout='constrained')
    fig.suptitle(tag.replace('_',' ')+'  |  '+direction+'  |  '+clock+'  |  20-packet mean')
    for ax,c in zip(axes.flat,['Kepler','Iridium','OneWeb','Starlink']):
     for m,label,color in [('DRL','MA-DRL','#cf6529'),('Q','Q-routing','#23875c'),('DataRate','Shortest path','#245eae')]:
      d=work/c/m
      p=folder/f'allLatencies_2_gateways_{m}_{c}.csv' if reference else d/'latency.csv'
      a=pd.read_csv(p);a=a[a.Source.str.startswith(source)].copy()
      a['idx']=a['Block ID'].str.split('_').str[-1].astype(int)
      a=a.sort_values('idx' if clock=='Creation Time' else clock)
      y=(1000*a.Latency).rolling(20).mean()
      ax.plot(1000*a[clock],y,color=color,lw=.85,label=label)
      rows.append([c,m,direction,clock,len(a),y.min(),y.iloc[-1]])
     e=pd.read_csv(folder/f'epsilons_2_gateways_{c}.csv' if reference else work/c/'DRL/epsilon.csv')
     other=ax.twinx();other.plot(e.time*1000,e.epsilon,color='#8442aa',lw=1.3,label='Exploration')
     other.set(ylabel='Exploration probability',ylim=(0,1.02))
     ax.set(title=c,xlabel='Time (ms)',ylabel='Latency (ms)',xlim=(0,cases[c][0]*1000));ax.grid(alpha=.2)
     ax.legend(handles=ax.lines[:]+other.lines[:],fontsize=7,loc='upper right')
    pdf.savefig(fig);plt.close(fig)
 pd.DataFrame(rows,columns=['Constellation','Method','Direction','Clock','Delivered','Min_rolling_ms','Last_rolling_ms']).to_csv(work/(tag+'_metrics.csv'),index=False)
def collect():
 missing=[c+'/'+m for c in cases for m in methods if not (work/c/m/'verified.txt').exists()]
 if missing:sys.exit('Not yet verified: '+', '.join(missing))
 plot()
 rows=[]
 for c in cases:
  for m in methods:
   d=work/c/m
   g=pd.read_csv(d/'traffic_manifest.csv').set_index('Block ID',verify_integrity=True)['Creation Time'].sort_index()
   if m=='DataRate':base_g=g
   rows.append([c,m,len(g),g.index.equals(base_g.index) and np.allclose(g,base_g,atol=1e-9,rtol=0)])
 pd.DataFrame(rows,columns=['Constellation','Method','Generated','Matches_shortest_path']).to_csv(work/'traffic_check.csv',index=False)
 (work/'INDEX.txt').write_text('Figure 3: DataRate/ISL_maps by constellation. Figure 4: independent curves, both directions; creation-time pages follow notebook, arrival-time pages follow paper wording. Purple curve: DRL epsilon vs simulation time. Kepler/DRL/Throughput: Figure 5 candidate panels. OneWeb uses paper 36 x 18, not repository 18 x 36. Seed 1, 18 listed locations, fraction 1, two active. Check traffic_check.csv and compare metrics with reference; verified means valid output, not numerical agreement.')
 dest=root/'Figure4_results.tar.gz'
 with tarfile.open(dest,'w:gz') as t:
  for p in work.rglob('*'):
   if p.is_file() and p.suffix in ['.log','.out','.csv','.txt','.py','.slurm','.pdf','.png'] and ('ISL_maps' not in p.parts or 'DataRate' in p.parts):
    t.add(p,arcname=str(p.relative_to(work)))
 print('Saved',dest)
if __name__=='__main__':
 {'stage':stage,'run':run,'collect':collect}[sys.argv[1]]()
