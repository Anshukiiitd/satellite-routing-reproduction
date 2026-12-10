import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
import sys
pilot=len(sys.argv)>1
title="Two-gateway supporting result | Job 10780 | 1.0 s, round 5" if pilot else "Eight gateways | 1.0 s | One sharing step from a common model snapshot"
f,axes=plt.subplots(2,2,figsize=(9,8),layout="constrained")
g,ax=plt.subplots(figsize=(9,5),layout="constrained")
methods=['nothing','modelAnticipation','plane','full']
labels=['No sharing','Model anticipation','Orbital plane','Full aggregation']
data=[]
for m in methods:
 if pilot:
  d=Path('ck')/(m+'FL')
  t=np.loadtxt(d/'mean_cka_values.csv',delimiter=',',skiprows=1)
  assert np.isclose(t[4,0],1000)
  p=d/'cka_matrix_after_4.csv'
 else:p=Path(m+'.csv')
 a=np.loadtxt(p,delimiter=',')
 assert a.shape==(140,140) and np.isfinite(a).all() and np.allclose(a,a.T,atol=1e-5) and np.allclose(a.diagonal(),1,atol=1e-5) and a.min()>=-1e-5 and a.max()<=1.00001
 if pilot:assert np.isclose(a.mean(),t[4,2])
 data.append(np.clip(a,0,1))
lo=min(a.min() for a in data)
for label,a,h in zip(labels,data,axes.flat):
 v=np.sort(a[np.triu_indices(140,1)])
 print(label,'unique-pair mean',v.mean(),'minimum',v.min())
 im=h.imshow(a,vmin=lo,vmax=1,cmap='viridis',interpolation='nearest')
 h.set(title=label,xlabel='Satellite index',ylabel='Satellite index')
 ax.step(np.r_[lo,v],np.arange(len(v)+1)/len(v),where='post',label=label)
f.colorbar(im,ax=axes,label='CKA');f.suptitle(title)
ax.set(title=title,xlabel='CKA',ylabel='Fraction of distinct satellite pairs',ylim=(0,1.03));ax.legend();ax.grid(alpha=.2)
from matplotlib.backends.backend_pdf import PdfPages
with PdfPages('Two_gateway_CKA.pdf' if pilot else 'Figures10_11.pdf') as pdf:
 pdf.savefig(f);pdf.savefig(g)
