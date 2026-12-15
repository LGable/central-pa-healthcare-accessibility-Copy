# Central Pennsylvania healthcare providers — source and validation notes

## Scope
Study area: Adams, Cumberland, Dauphin, Lancaster and York counties, PA, represented by 373 2024 TIGER/Line census tract polygons. Sites within the dissolved tract footprint or 50 km of it were retained using planar point-to-polygon distance in NAD83 / UTM zone 18N (EPSG:26918). This is a geographic screening buffer, NOT a drive-time catchment. Points are delivered in WGS84 longitude/latitude (EPSG:4326), with matching tabular CSV records.

## Sources (retrieved December 14, 2026)
- HRSA Health Care Facilities, Primary Health Care Facilities, layer 0 (Health Care Service Delivery Sites): https://gisportal.hrsa.gov/server/rest/services/HealthCareFacilities/PrimaryHealthCareFacilities_FS/MapServer/0
  - REST query endpoint: https://gisportal.hrsa.gov/server/rest/services/HealthCareFacilities/PrimaryHealthCareFacilities_FS/MapServer/0/query
  - Source envelope: -78.4,39.1,-75.1,41.5 (WGS84); the projected 50 km study buffer transformed to WGS84 fits entirely within this extent. Active service sites only. Live service retrieval, not a 2024 historical snapshot.
  - 395 returned; 148 retained, 35 within study area. One site with missing/suppressed address omitted; 246 outside buffer. 147 HRSA health center records and 1 look-alike retained. No claim that this dataset enumerates all primary care offices.
- Pennsylvania Department of Health, Hospitals, November 2025, via Pennsylvania Spatial Data Access (PASDA): https://www.pasda.psu.edu/uci/DataSummary.aspx?dataset=909
  - Direct GeoJSON: https://www.pasda.psu.edu/json/DOH_Hospitals202511.geojson
  - 226 source records; 63 retained, 22 within study area; 163 outside buffer. Pennsylvania only: out-of-state hospitals are not included.
- Census TIGER/Line 2024 tract boundaries: https://www2.census.gov/geo/tiger/TIGER2024/TRACT/tl_2024_42_tract.zip

## Interpretation and limitations
- inside_study: 1 if in the five-county footprint; 0 if outside but within the buffer. distance_to_study_km is distance to the footprint, not to the nearest resident or road.
- routing_candidate (HRSA): 1 is a preliminary screening flag for permanent freestanding or hospital-co-located sites with non-approximate address-level geocodes and available address. 124 records qualify. It is not proof of public access, clinical service availability, acceptance of insurance, or capacity. Review service categories and eligibility before routing.
- HRSA health centers and hospitals are distinct datasets; do not merge them indiscriminately for service-specific access estimates. The provider inventory is incomplete and vintages differ from the ACS 2020–2024 layers. No assertion of contemporaneous 2024 provider availability.
- Unique source IDs: 148 HRSA and 63 hospital records. Some records share coordinates (133 and 61 unique coordinate pairs, respectively); retained because distinct source records can represent separate services at a common location. Deduplicate by facility location for routing only after verifying service identity.
- Blank values are retained as nulls in GeoJSON and empty CSV fields. No missing values are imputed. County/geoid fields where available are source-supplied; inside_study is determined geometrically.
- Validation: GDAL opens both GeoJSON outputs and confirms expected feature counts; all point coordinates agree with latitude/longitude attributes; matching CSV row counts, attribute values, and source IDs verified. ArcGIS Map Viewer import itself has not been tested.

## Recommended workflow
Import the two GeoJSONs independently as hosted point layers. Use CSVs for Power BI tabular reporting or reproducibility, not as additional duplicate map layers. Keep outside-study sites available for subsequent network analysis. Provider density or drive-time access should be calculated for a defined clinical service type using a suitable road network, not inferred solely from visual proximity.
