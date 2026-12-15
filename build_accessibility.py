"""Intersect uploaded ArcGIS drive-time polygons with 2024 tracts. GDAL >=3.4 with GEOS >=3.10.
Run: /usr/bin/python3 accessibility/build_accessibility.py (from project root).
"""
import collections,csv,hashlib,json,math,pathlib,statistics
from osgeo import ogr,osr
ogr.UseExceptions(); osr.UseExceptions()
R=pathlib.Path('.'); O=R/'accessibility'
D=R/'outputs/central_pa_tract_demographics_2024.geojson'
paths={'hrsa':R/'upload/HRSA_Drive_Time_Accessibility.geojson','hospital':R/'upload/Hospital_30_Minute_Accessibility.geojson'}
wgs=osr.SpatialReference(); wgs.ImportFromEPSG(4326); wgs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
ea=osr.SpatialReference(); ea.ImportFromEPSG(5070); ea.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
tf=osr.CoordinateTransformation(wgs,ea)
def load(p): return json.loads(p.read_text())
def geom(f): return ogr.CreateGeometryFromJson(json.dumps(f['geometry']))
def project(g):
    g=g.Clone(); assert g.Transform(tf)==0; return g
def polys(g):
    if g.GetGeometryName()=='POLYGON': yield g
    elif g.GetGeometryName() in ('MULTIPOLYGON','GEOMETRYCOLLECTION'):
        for i in range(g.GetGeometryCount()): yield from polys(g.GetGeometryRef(i))
def area_union(g,method):
    # Structure preserves the intended union of exterior shells and holes, 
    # even where exported multipart shells overlap/nest.
    valid=g.MakeValid(['METHOD='+method]) if not g.IsValid() else g.Clone()
    m=ogr.Geometry(ogr.wkbMultiPolygon)
    for poly in polys(valid): m.AddGeometry(poly)
    m=m.UnionCascaded(); assert m.IsValid() and not m.IsEmpty()
    return m
repairs={}; areas={}; alternatives={}
for key,path in paths.items():
    f=load(path)['features']; assert len(f)==1 and f[0]['properties']['ToBreak']==30 and f[0]['properties']['FromBreak']==0
    g=project(geom(f[0])); areas[key]=area_union(g,'STRUCTURE'); alternatives[key]=area_union(g,'LINEWORK')
    repairs[key]={'original_valid':bool(g.IsValid()),'raw_area_km2_not_reliable_if_invalid':g.GetArea()/1e6,'repaired_area_km2':areas[key].GetArea()/1e6,'alternative_linework_area_km2':alternatives[key].GetArea()/1e6}
both=areas['hrsa'].Intersection(areas['hospital']); either=areas['hrsa'].Union(areas['hospital'])
assert both.IsValid() and either.IsValid()
fs=load(D)['features']; assert len(fs)==373 and len({f['properties']['geoid'] for f in fs})==373
rows=[]; sensitivity={k:[] for k in paths}
def share(g,a):
    if not g.Intersects(a): return 0.
    v=100*g.Intersection(a).GetArea()/g.GetArea()
    assert -1e-7<=v<=100+1e-7,v
    return min(100,max(0,v))
for f in fs:
    g=project(geom(f)); assert g.IsValid() and g.GetArea()>0
    p=dict(f['properties']); h=share(g,areas['hrsa']); b=share(g,areas['hospital'])
    ha=share(g,alternatives['hrsa']); ba=share(g,alternatives['hospital'])
    sensitivity['hrsa'].append(abs(ha-h)); sensitivity['hospital'].append(abs(ba-b))
    q=share(g,both); e=share(g,either)
    assert abs(h+b-q-e)<1e-5
    p.update(tract_area_km2=round(g.GetArea()/1e6,6),hrsa_30_area_pct=round(h,4),hospital_30_area_pct=round(b,4),both_30_area_pct=round(q,4),either_30_area_pct=round(e,4),neither_30_area_pct=round(100-e,4),hrsa_gap_pct=round(100-h,4),hospital_gap_pct=round(100-b,4),hospital_30_area_pct_alt=round(ba,4),hospital_repair_delta_pp=round(abs(ba-b),4),hospital_repair_sensitive=int(abs(ba-b)>.1))
    rows.append(p)
eligible=[r for r in rows if r['population']>0 and all(r.get(k) is not None for k in ['poverty_pct','disability_pct','population_density'])]
# Average percentile ranks, scale [0,1]. Score only uses HRSA coverage gap (hospital separately described).
def ranks(field):
    vals=sorted(r[field] for r in eligible); n=len(vals)
    from bisect import bisect_left,bisect_right
    return {r['geoid']:(bisect_left(vals,r[field])+bisect_right(vals,r[field])-1)/(2*(n-1)) for r in eligible}
pcts={k:ranks(k) for k in ['poverty_pct','disability_pct','population_density']}
def score(r,w):
    return 100*(w[0]*r['hrsa_gap_pct']/100+sum(weight*pcts[k][r['geoid']] for k,weight in zip(pcts,w[1:])))
valid_ids={r['geoid'] for r in eligible}
for r in rows:
    if r['geoid'] in valid_ids:
        r.update(priority_score=round(score(r,[.45,.2,.2,.15]),4),priority_score_access_heavy=round(score(r,[.60,.15,.15,.10]),4),priority_score_need_heavy=round(score(r,[.30,.25,.25,.20]),4),screening_candidate=int(r['hrsa_gap_pct']>=10))
    else:
        r.update(priority_score=None,priority_score_access_heavy=None,priority_score_need_heavy=None,screening_candidate=None)
    r.update(priority_rank=None,priority_category='Not scored' if r['screening_candidate'] is None else 'Below geographic gap threshold')
candidates=sorted([r for r in eligible if r['screening_candidate']],key=lambda r:(-r['priority_score'],r['geoid']))
for i,r in enumerate(candidates,1):
    r['priority_rank']=i
    r['priority_category']='Top 10 candidates' if i<=10 else 'Other candidate tracts'
for f,r in zip(fs,rows): f['properties']=r
def save_csv(path,rs,cols):
    with open(path,'w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=cols,extrasaction='ignore'); w.writeheader(); w.writerows(rs)
stem='central_pa_accessibility_priority'
(O/(stem+'.geojson')).write_text(json.dumps({'type':'FeatureCollection','features':fs},separators=(',',':'),allow_nan=False))
save_csv(O/(stem+'.csv'),rows,list(rows[0]))
cols=['priority_rank','geoid','county','tract_name','priority_score','hrsa_30_area_pct','hospital_30_area_pct','hospital_30_area_pct_alt','hospital_repair_sensitive','hrsa_gap_pct','neither_30_area_pct','population','population_density','disability_pct','disability_pct_moe','poverty_pct','poverty_pct_moe_approx','median_household_income','median_household_income_moe','priority_score_access_heavy','priority_score_need_heavy']
save_csv(O/'central_pa_expansion_candidates.csv',candidates,cols)
def summary(rs):
    total=sum(r['tract_area_km2'] for r in rs)
    return dict(tracts=len(rs),population=sum(r['population'] for r in rs),area_km2=round(total,2),hrsa_area_pct=round(sum(r['tract_area_km2']*r['hrsa_30_area_pct'] for r in rs)/total,3),hospital_area_pct=round(sum(r['tract_area_km2']*r['hospital_30_area_pct'] for r in rs)/total,3),hospital_alt_area_pct=round(sum(r['tract_area_km2']*r['hospital_30_area_pct_alt'] for r in rs)/total,3),hospital_repair_sensitive_tracts=sum(r['hospital_repair_sensitive'] for r in rs),neither_area_pct=round(sum(r['tract_area_km2']*r['neither_30_area_pct'] for r in rs)/total,3),candidate_tracts=sum(r['screening_candidate']==1 for r in rs))
cs=[dict(county=c,**summary([r for r in rows if r['county']==c])) for c in sorted({r['county'] for r in rows})]
save_csv(O/'central_pa_county_coverage.csv',cs,list(cs[0]))
topsets=[set(r['geoid'] for r in sorted(candidates,key=lambda r:(-r[k],r['geoid']))[:10]) for k in ('priority_score','priority_score_access_heavy','priority_score_need_heavy')]
report={'inputs':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [D,*paths.values()]},'repairs':repairs,'repair_sensitivity_max_tract_percentage_point_difference':{k:max(v) for k,v in sensitivity.items()},'repair_sensitivity_tracts_over_0_1_pp':{k:sum(x>.1 for x in v) for k,v in sensitivity.items()},'study':summary(rows),'counties':cs,'scored':len(eligible),'not_scored':[r['geoid'] for r in rows if r['priority_score'] is None],'candidate_count':len(candidates),'candidate_counts_at_gap_thresholds':{str(t):sum(r['hrsa_gap_pct']>=t for r in eligible) for t in [5,10,20,30,50]},'top10_stable_all_weight_scenarios':sorted(set.intersection(*topsets)),'top10':[{k:r[k] for k in cols} for r in candidates[:10]]}
(O/'accessibility_validation.json').write_text(json.dumps(report,indent=2,allow_nan=False))
print(json.dumps(report,indent=2))
