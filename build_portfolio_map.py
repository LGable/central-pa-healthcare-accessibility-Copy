"""Render a full-extent companion map from the validated GIS outputs.
Run from repository root: /usr/bin/python3 maps/build_portfolio_map.py
Dependencies: matplotlib, GDAL Python bindings, NumPy.
"""
import json,pathlib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch,Patch
from matplotlib.path import Path
from matplotlib.lines import Line2D
from osgeo import ogr,osr
from collections import defaultdict
ogr.UseExceptions(); osr.UseExceptions()
r=pathlib.Path('.')
def read(p): return json.loads((r/p).read_text())['features']
s=osr.SpatialReference(); s.ImportFromEPSG(4326); s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
d=osr.SpatialReference(); d.ImportFromEPSG(26918); d.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
tf=osr.CoordinateTransformation(s,d)
def geometry(f):
 g=ogr.CreateGeometryFromJson(json.dumps(f['geometry'])); g.Transform(tf); return g
def polys(g):
 if g.GetGeometryName()=='POLYGON': yield g
 else:
  for i in range(g.GetGeometryCount()): yield from polys(g.GetGeometryRef(i))
def patch(poly,**kw):
 verts=[]; codes=[]
 for i in range(poly.GetGeometryCount()):
  ring=poly.GetGeometryRef(i); pts=[(x/1000,y/1000) for x,y,*_ in ring.GetPoints()]
  verts+=pts; codes += [Path.MOVETO]+[Path.LINETO]*(len(pts)-2)+[Path.CLOSEPOLY]
 return PathPatch(Path(verts,codes),**kw)
fs=read('accessibility/central_pa_accessibility_priority.geojson')
fig,ax=plt.subplots(figsize=(12,8.5),dpi=220); fig.patch.set_facecolor('white')
ax.set_facecolor('#F5F8FA')
colors={'Top 10 candidates':'#B64332','Other candidate tracts':'#E2B334','Below geographic gap threshold':'#D9DFE3','Not scored':'#FFFFFF'}
groups=defaultdict(list); env=[]
for f in fs:
 p=f['properties']; g=geometry(f); env.append(g.GetEnvelope()); groups[p['county']].append(g)
 for poly in polys(g): ax.add_patch(patch(poly,facecolor=colors[p['priority_category']],edgecolor='#AAB5BC',linewidth=.23,zorder=2))
for county,geoms in groups.items():
 m=ogr.Geometry(ogr.wkbMultiPolygon)
 for g in geoms:
  for poly in polys(g): m.AddGeometry(poly)
 u=m.UnionCascaded()
 for poly in polys(u): ax.add_patch(patch(poly,facecolor='none',edgecolor='#586A75',linewidth=1.05,zorder=3))
 point=u.PointOnSurface(); x,y=point.GetX()/1000,point.GetY()/1000
 dx,dy={'York':(-15,-9),'Lancaster':(11,-4)}.get(county,(0,0)); x+=dx; y+=dy
 ax.text(x,y,county.upper(),ha='center',va='center',fontsize=8.3,color='#203C49',fontweight='bold',bbox=dict(boxstyle='round,pad=.2',fc='white',alpha=.86,ec='none'),zorder=6)
xmin=min(e[0] for e in env)/1000-12;xmax=max(e[1] for e in env)/1000+12
ymin=min(e[2] for e in env)/1000-12;ymax=max(e[3] for e in env)/1000+12
for fpath,marker,col,size in [('providers/out/central_pa_hrsa_health_centers.geojson','o','#D97706',23),('providers/out/central_pa_hospitals.geojson','P','#007A8A',49)]:
 coords=[]
 for f in read(fpath):
  g=geometry(f); x,y=g.GetX()/1000,g.GetY()/1000
  if xmin<=x<=xmax and ymin<=y<=ymax: coords.append((x,y))
 if coords: ax.scatter(*zip(*coords),marker=marker,s=size,c=col,edgecolors='white',linewidths=.6,zorder=5)
ax.set_xlim(xmin,xmax);ax.set_ylim(ymin,ymax);ax.set_aspect('equal');ax.set_xticks([]);ax.set_yticks([])
for spine in ax.spines.values(): spine.set_color('#C7D1D8')
ax.annotate('N',xy=(xmax-7,ymax-3),xytext=(xmax-7,ymax-13),arrowprops=dict(arrowstyle='-|>',color='#123B4A',lw=1.6),ha='center',va='center',color='#123B4A',fontsize=9)
# projected scale
x=xmin+6;y=ymin+5
ax.plot([x,x+20],[y,y],color='#123B4A',lw=2,zorder=7);ax.plot([x,x],[y-0.7,y+0.7],color='#123B4A',lw=1);ax.plot([x+20,x+20],[y-.7,y+.7],color='#123B4A',lw=1)
ax.text(x+10,y+2,'20 km',ha='center',fontsize=8,color='#123B4A',zorder=7)
fig.text(.07,.953,'CENTRAL PENNSYLVANIA | HEALTHCARE ACCESS',fontsize=10,color='#007A8A',fontweight='bold')
fig.text(.07,.91,'Strategic expansion priority',fontsize=25,color='#123B4A',fontweight='bold')
fig.text(.07,.874,'30-minute HRSA service areas • 373 census tracts • exploratory screening model',fontsize=11,color='#526574')
ax.set_position([.07,.16,.86,.66])
handles=[Patch(fc=colors[x],ec='#AAB5BC',label=l) for x,l in [('Top 10 candidates','Top 10 (ranked)'),('Other candidate tracts','Other 11 candidates'),('Below geographic gap threshold','Below gap threshold'),('Not scored','Not scored')]]
handles += [Line2D([0],[0],marker='o',color='none',markerfacecolor='#D97706',markeredgecolor='white',label='HRSA site',markersize=7),Line2D([0],[0],marker='P',color='none',markerfacecolor='#007A8A',markeredgecolor='white',label='PA hospital',markersize=9)]
fig.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,.083),ncol=3,frameon=False,fontsize=9)
fig.text(.07,.038,'Sources: 2020–2024 ACS, 2024 TIGER/Line, HRSA, PA DOH/PASDA and ArcGIS service areas. Coverage is geographic, not population-weighted.',fontsize=8,color='#526574')
fig.savefig(r/'maps/expansion_priority_full_extent.png',dpi=220,facecolor='white')
