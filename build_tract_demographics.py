"""Build ACS tract demographic outputs from original source downloads.
Usage: python build_tract_demographics.py --raw raw --out outputs [--s1810 path.csv]
raw requires TIGER boundaries reprojected via ogr2ogr (see sources.md)
and Census table-based summary files named b01003.dat, b19013.dat,
b17001.dat, b18101.dat. Optional S1810 CSV from data.census.gov replaces
the documented B18101 derived fallback. No API key needed for bulk files.
"""
import argparse, csv, collections, math, json, pathlib, hashlib
p=argparse.ArgumentParser()
p.add_argument('--raw',type=pathlib.Path,default=pathlib.Path('raw'))
p.add_argument('--out',type=pathlib.Path,default=pathlib.Path('outputs'))
p.add_argument('--s1810',type=pathlib.Path)
a=p.parse_args(); a.out.mkdir(parents=True,exist_ok=True)
counties={'001':'Adams','041':'Cumberland','043':'Dauphin','071':'Lancaster','133':'York'}
features=json.loads((a.raw/'boundaries.geojson').read_text())['features']
ids={f['properties']['GEOID'] for f in features}
assert len(ids)==len(features) and {x[2:5] for x in ids}==set(counties)
assert all(x.startswith('42') and len(x)==11 and x.isdigit() for x in ids)
def numeric(x):
    try: n=float(x)
    except (TypeError,ValueError): return None
    return int(n) if math.isfinite(n) and n>=0 and n.is_integer() else n if math.isfinite(n) and n>=0 else None
def load(t, cols):
    dest={}
    with (a.raw/(t.lower()+'.dat')).open() as f:
        reader=csv.DictReader(f,delimiter='|')
        assert set(cols)<=set(reader.fieldnames)
        for r in reader:
            g=r['GEO_ID']
            if g.startswith('1400000US') and g[9:] in ids:
                assert g[9:] not in dest
                dest[g[9:]]={c:numeric(r[c]) for c in cols}
    assert set(dest)==ids,(t,len(dest),len(ids))
    return dest
def codes(t,lines):
    return [f'{t}_{k}{i:03}' for i in lines for k in ['E','M']]
d={}
for t,lines in [('B01003',[1]),('B19013',[1]),('B17001',[1,2]),('B18101',[1,4,7,10,13,16,19,23,26,29,32,35,38])]:
    d[t]=load(t,codes(t,lines))
s={}
if a.s1810:
    with a.s1810.open(encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            gid=r['GEO_ID']
            if gid.startswith('1400000US') and gid[9:] in ids:
                assert gid[9:] not in s
                s[gid[9:]]={f'S1810_C{c:02}_001{k}': numeric(r[f'S1810_C{c:02}_001{k}']) for c in [1,2,3] for k in ['E','M']}
    assert set(s)==ids
def pct(n,t):
    return round(100*n/t,4) if n is not None and t is not None and t>0 else None
def proportion_moe(n,t,nm,tm):
    if any(v is None for v in [n,t,nm,tm]) or t<=0: return None
    q=n/t; v=nm**2-q*q*tm**2
    return round(100*math.sqrt(v if v>=0 else nm**2+q*q*tm**2)/t,4)
def divide(n,t):
    return round(n/t,6) if n is not None and t is not None and t>0 else None
rows=[]
for f in sorted(features,key=lambda f:f['properties']['GEOID']):
    prop=f['properties']; g=prop['GEOID']; c=prop['COUNTYFP']; land=prop['ALAND']/1e6
    pop=d['B01003'][g]; inc=d['B19013'][g]; pov=d['B17001'][g]; dis=d['B18101'][g]
    n=pop['B01003_E001']; nm=pop['B01003_M001']; pn=pov['B17001_E002']; pt=pov['B17001_E001']
    pm=pov['B17001_M002']; ptm=pov['B17001_M001']
    dt=dis['B18101_E001']; dtm=dis['B18101_M001']
    lines=[4,7,10,13,16,19,23,26,29,32,35,38]
    vals=[dis[f'B18101_E{i:03}'] for i in lines]; moes=[dis[f'B18101_M{i:03}'] for i in lines]
    dn=sum(vals) if None not in vals else None; dm=round(math.sqrt(sum(v*v for v in moes)),4) if None not in moes else None
    sp=s.get(g,{f'S1810_C{c:02}_001{k}':None for c in [1,2,3] for k in ['E','M']})
    if s:
        dn=sp['S1810_C02_001E']; dm=sp['S1810_C02_001M']; dt=sp['S1810_C01_001E']; dtm=sp['S1810_C01_001M']
    assert pn is None or pt is None or 0<=pn<=pt
    assert dn is None or dt is None or 0<=dn<=dt
    assert dt is None or n is None or dt<=n
    rate=sp['S1810_C03_001E'] if s else pct(dn,dt)
    rdmoe=sp['S1810_C03_001M'] if s else proportion_moe(dn,dt,dm,dtm)
    row={'geoid':g,'geoid_fq':prop['GEOIDFQ'],'state_fips':'42','county_fips':c,'county':counties[c],'tract_code':prop['TRACTCE'],'tract_name':prop['NAMELSAD'],'acs_start':2020,'acs_end':2024,'tiger_year':2024,'aland_m2':prop['ALAND'],'awater_m2':prop['AWATER'],'land_km2':land,'label_lat':float(prop['INTPTLAT']),'label_lon':float(prop['INTPTLON']),
         'population':n,'population_moe':nm,'population_density':divide(n,land),'population_density_moe':divide(nm,land),
         'median_household_income':inc['B19013_E001'],'median_household_income_moe':inc['B19013_M001'],
         'poverty_universe':pt,'poverty_universe_moe':ptm,'poverty_count':pn,'poverty_count_moe':pm,'poverty_rate':divide(pn,pt),'poverty_pct':pct(pn,pt),'poverty_pct_moe_approx':proportion_moe(pn,pt,pm,ptm),
         'disability_universe':dt,'disability_universe_moe':dtm,'disability_count':dn,'disability_count_moe':dm,'disability_rate':divide(dn,dt),'disability_pct':rate,'disability_pct_moe':rdmoe,'disability_source':'S1810 published' if s else 'B18101 derived; MOE approximate',
         'S1810_status':'retrieved' if s else 'not retrieved',**sp}
    assert all(v is None or 0<=v<=100 for v in [row['poverty_pct'],row['disability_pct']])
    rows.append(row); f['properties']=row
out=a.out
with (out/'central_pa_tract_demographics_2024.csv').open('w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
g={'type':'FeatureCollection','features':sorted(features,key=lambda f:f['properties']['geoid'])}
(out/'central_pa_tract_demographics_2024.geojson').write_text(json.dumps(g,allow_nan=False,separators=(',',':')))
report={'tract_count':len(rows),'count_by_county':dict(collections.Counter(r['county'] for r in rows)),'unique_geoid':len(ids),'join_coverage':{k:len(v) for k,v in d.items()},'s1810_rows':len(s),'missing_counts':{key:sum(r[key] is None for r in rows) for key in rows[0]},'population_estimate_sum':sum(r['population'] for r in rows if r['population'] is not None),'sources_sha256':{str(f.name):hashlib.file_digest(f.open('rb'),'sha256').hexdigest() for f in [a.raw/'tracts.zip',*[a.raw/(k.lower()+'.dat') for k in d]]}}
(out/'central_pa_tract_validation.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
