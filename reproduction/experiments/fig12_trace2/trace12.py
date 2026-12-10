from pathlib import Path
import shutil,subprocess,sys
import pandas as pd
import numpy as np
root=Path.home()/'Satellite_Routing_Project/experiments'
old=root/'fig12_author2'
new=root/'fig12_trace2'
def patch(s):
 assert s.count(str(old))==1
 s=s.replace(str(old),str(new))
 for mark,b,event,count in [('block.checkPoints.append(self.env.now)','block','arrival',2),('sendBuffer[1][0].checkPointsSend.append(self.env.now)','sendBuffer[1][0]','send_start',1)]:
  assert s.count(mark)==count
  s=s.replace(mark,mark+f"; trace12_event({b},self,'{event}')")
 mark='createdBlocks       = []'
 assert s.count(mark)==1
 s=s.replace(mark,mark+'''
trace12_rows=[]
def trace12_event(b,node,event):
    if b.ID.startswith(('1_10_', '0_10_')) and b.creationTime<=1.01:
        trace12_rows.append((b.ID,node.env.now,type(node).__name__,str(getattr(node,'ID',getattr(node,'name','?'))),event))
''')
 mark='    print(f"A total of {len(createdBlocks)} data blocks were created")'
 assert s.count(mark)==1
 s=s.replace(mark,'''    pd.DataFrame(trace12_rows,columns=['id','time_s','kind','node','event']).to_csv('hops.csv',index=False)
    with open('first_paths.txt','w') as tracefile:
        for b in createdBlocks:
            if b.ID in ('1_10_0','0_10_0'):
                print(b.ID,'full:',b.timeAtFull,'first_tx:',b.timeAtFirstTransmission,'QPath:',b.QPath,file=tracefile)
'''+mark)
 compile(s,'simulation.py','exec')
 return s
def stage():
 if new.exists():sys.exit('Already staged; check queue and logs.')
 s=patch((old/'nothing/simulation.py').read_text())
 j=(old/'run.slurm').read_text()
 assert str(old) in j and '../fig12_author2.py audit' in j
 j=j.replace(str(old),str(new)).replace('fig12-author2','fig12-trace').replace('../fig12_author2.py audit','../trace12.py audit')
 new.mkdir();(new/'nothing').mkdir()
 for n in ['stage.py','nothing/inputRL.csv','nothing/Gateways.csv']:shutil.copy2(old/n,new/n)
 shutil.copy2(__file__,new/'trace12.py')
 (new/'nothing/simulation.py').write_text(s)
 (new/'run.slurm').write_text(j)
 subprocess.run(['sbatch','--array=0',str(new/'run.slurm')],check=True)
def audit():
 def load(p,n):return pd.read_csv(p/'nothing'/n).set_index('Block ID',verify_integrity=True).sort_index()
 for n,col in [('traffic_manifest.csv','Creation Time'),('csv/allLatencies_3_gateways.csv','Arrival Time')]:
  a,b=[load(p,n)[col] for p in (old,new)]
  print(col,'IDs and times match original:',a.index.equals(b.index) and np.allclose(a,b,rtol=0,atol=1e-9))
  if col=='Creation Time':g=b
 h=pd.read_csv(new/'nothing/hops.csv',dtype={'node':str})
 for prefix in ['1_10_','0_10_']:
  ids=g.index[(g<=1.01)&g.index.str.startswith(prefix)]
  missing=ids.difference(b.index)
  x=h[h.id.isin(missing)]
  arrivals=x[x.event=='arrival']
  print(prefix,'generated',len(ids),'undelivered',len(missing),'no recorded hop',len(missing)-x.id.nunique(),'revisited node',arrivals[arrivals.duplicated(['id','kind','node'])].id.nunique())
  print('Most common last recorded events:',x.groupby('id').tail(1).groupby(['node','event']).size().nlargest(3).to_dict())
  print('First packet, last events:',prefix+'0')
  print(h[h.id==prefix+'0'].tail(5).to_string(index=False))
if __name__=='__main__':
 if not sys.argv[1:]:stage()
 elif sys.argv[1:]==['audit']:audit()
 else:sys.exit('Unknown argument')
