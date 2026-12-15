"""Build provider layers. Requires GDAL Python bindings (osgeo).
Inputs: raw/boundaries.geojson (2024 study tracts);
providers/raw/hrsa_sites.geojson; providers/raw/pa_hospitals.geojson.
Run from repository root: /usr/bin/python3 providers/out/build_provider_layers.py
"""
import csv,json,pathlib,collections,math
from osgeo import ogr,osr
root=pathlib.Path('.')
raw=root/'providers/raw'; out=root/'providers/out'
ogr.UseExceptions()
src=osr.SpatialReference(); src.ImportFromEPSG(4326); src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
dst=osr.SpatialReference(); dst.ImportFromEPSG(26918); dst.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
trans=osr.CoordinateTransformation(src,dst)
def project(g):
    o=ogr.CreateGeometryFromJson(json.dumps(g)); assert o is not None; o.Transform(trans); return o
tracts=json.load(open(root/'raw/boundaries.geojson'))['features']
assert len(tracts)==373
polys=ogr.Geometry(ogr.wkbMultiPolygon)
for t in tracts:
    g=project(t['geometry'])
    if g.GetGeometryName()=='MULTIPOLYGON':
        for i in range(g.GetGeometryCount()): polys.AddGeometry(g.GetGeometryRef(i))
    else: polys.AddGeometry(g)
study=polys.UnionCascaded(); assert study.IsValid()
counties={'42001':'Adams','42041':'Cumberland','42043':'Dauphin','42071':'Lancaster','42133':'York'}
def val(p,k):
    v=p.get(k); return v.strip() or None if isinstance(v,str) else v
def base(p,coords,dist):
    return dict(longitude=coords[0],latitude=coords[1],distance_to_study_km=round(dist/1000,3),inside_study=(1 if dist<0.001 else 0),retrieved_date='2026-12-14')
def build(kind,sourcefile):
    payload=json.load(open(raw/sourcefile)); assert payload['type']=='FeatureCollection' and not payload.get('exceededTransferLimit')
    rows=[]; features=[]; excluded=collections.Counter()
    for f in payload['features']:
        p=f['properties']; g=f['geometry']
        if not g or g['type']!='Point': excluded['missing_or_nonpoint_geometry']+=1; continue
        c=g['coordinates']; assert len(c)==2 and -180<=c[0]<=180 and -90<=c[1]<=90
        dist=study.Distance(project(g))
        if dist>50000: excluded['outside_50km']+=1; continue
        if kind=='hrsa':
            if val(p,'HCC_STATUS_DESC')!='Active' or val(p,'HCC_TYP_DESC')!='Service Site':
                excluded['inactive_or_not_service_site']+=1; continue
            address=val(p,'SITE_ADDRESS'); approx=val(p,'APPROX_VALUE_CD'); location=val(p,'HCC_LOC_DESC')
            setting=val(p,'HCC_LOC_SETTING_DESC')
            # Do not treat school, seasonal, or non-address geocodes as general-purpose routing sites.
            candidate=int(bool(address) and approx=='N' and location=='Permanent' and setting in ['Freestanding','Co-located with Hospital'] and (val(p,'LOC_NAME_DESC') or '').startswith('Data was matched at the Address level'))
            if not address: excluded['address_suppressed_or_missing']+=1; continue
            r=dict(site_id=str(p['HCC_FCT_ID']),name=val(p,'SITE_NM'),organization=val(p,'GRANTEE_NM'),address=address,city=val(p,'SITE_CITY'),state=val(p,'SITE_STATE_ABBR'),zip_code=val(p,'SITE_ZIP_CD'),county=val(p,'COUNTY_NM'),county_geoid=val(p,'STATE_COUNTY_FIPS_CD'),site_class='HRSA Look-Alike' if val(p,'SITE_DATA_SOURCE')=='FQHC_LKL' else 'HRSA Health Center',status=val(p,'HCC_STATUS_DESC'),location_type=location,setting=setting,weekly_hours=val(p,'TOT_OPER_HR_PER_WEEK'),operating_schedule=val(p,'HCC_OPER_SCHD_DESC'),geocode_description=val(p,'LOC_NAME_DESC'),approximate_geocode=approx,routing_candidate=candidate,website=val(p,'SITE_URL'),source='HRSA Health Care Service Delivery Sites',source_vintage='Live service; retrieved 2026-12-14')
        else:
            name=val(p,'COUNTY')
            r=dict(site_id=str(p['ID_NUMBER']),name=val(p,'NAME'),address=val(p,'STREET'),city=val(p,'CITY'),state='PA',zip_code=str(p['ZIP_CODE']).zfill(5) if p['ZIP_CODE'] is not None else None,county=name,geocode_certainty=val(p,'CERTAINTY'),website=val(p,'WEBSITE'),source='Pennsylvania Department of Health via PASDA',source_vintage='November 2025')
        r.update(base(p,c,dist)); rows.append(r); features.append(dict(type='Feature',geometry=g,properties=r))
    assert rows and len(rows)==len(features)
    assert len({r['site_id'] for r in rows})==len(rows),kind
    stem='central_pa_hrsa_health_centers' if kind=='hrsa' else 'central_pa_hospitals'
    with open(out/(stem+'.csv'),'w',newline='',encoding='utf-8') as fh:
        w=csv.DictWriter(fh,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (out/(stem+'.geojson')).write_text(json.dumps(dict(type='FeatureCollection',features=features),allow_nan=False,separators=(',',':')))
    return dict(source_features=len(payload['features']),retained=len(rows),inside_study=sum(r['inside_study'] for r in rows),outside_study=sum(not r['inside_study'] for r in rows),inside_county=collections.Counter(r['county'] for r in rows if r['inside_study']),by_state=collections.Counter(r['state'] for r in rows),routing_candidates=sum(r.get('routing_candidate',0) for r in rows) if kind=='hrsa' else None,exclusions=excluded)
stats={'hrsa':build('hrsa','hrsa_sites.geojson'),'hospitals':build('hospital','pa_hospitals.geojson')}
(out/'provider_validation.json').write_text(json.dumps(stats,indent=2)); print(json.dumps(stats,indent=2))
