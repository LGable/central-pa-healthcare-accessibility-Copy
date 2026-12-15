# Central Pennsylvania Healthcare Accessibility — demographic data cache

## Scope and status
Created 11 December 2026. 2020–2024 ACS five-year estimates and 2024 TIGER/Line census tract polygons; Adams (42001), Cumberland (42041), Dauphin (42043), Lancaster (42071), York (42133). The original portfolio ZIP's county selection, geographic granularity, rate denominators, and density definition were retained; official bulk files replaced the API-dependent fetch.py workflow.

**Important limitation:** the requested published S1810 table could not be downloaded. The Census API redirected to its missing-key page, and two official web ZIP export attempts stalled at “Triggering Download” without returning bytes. Disability estimates in this version are calculated from the official detailed ACS B18101 table, with the same disability universe and numerator definition as S1810; published S1810-specific estimates and MOEs are NOT claimed or fabricated. All six S1810-specific columns are null. The B18101 aggregate count and proportion MOEs are approximations, not the published S1810 MOEs. The build script accepts a subsequently obtained exact S1810 CSV via --s1810.

## Files
- central_pa_tract_demographics_2024.geojson — 373 polygons with demographic attributes, WGS84 (EPSG:4326), GeoJSON longitude/latitude coordinates. TIGER full-resolution source boundaries, reprojected and rounded to GeoJSON RFC 7946 precision; no cartographic simplification.
- central_pa_tract_demographics_2024.csv — identical attribute rows without geometry; use as a table, not point features. GEOID fields are strings in GeoJSON; explicitly select text in Power BI / ArcGIS if CSV import infers numbers. Keep zero-padded county and tract codes.
- central_pa_tract_validation.json — row counts, full join coverage, missingness, source SHA-256 hashes and geometry checks.
- build_tract_demographics.py — reproducible construction script using Python standard library and preprocessed TIGER GeoJSON.

## Primary sources and raw acquisition
Census Bureau table-based summary file landing page: https://www.census.gov/programs-surveys/acs/data/summary-file.2024.html
2024 five-year file directory: https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/

Download each file below into a local raw/ directory (rename to the corresponding lower-case table ID plus .dat).
- https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b01003.dat — population
- https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b19013.dat — median household income
- https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b17001.dat — poverty status
- https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/acsdt5y2024-b18101.dat — disability status, sex, age
- https://www2.census.gov/geo/tiger/TIGER2024/TRACT/tl_2024_42_tract.zip — 2024 PA tract polygons, save as raw/tracts.zip.
- https://data.census.gov/table/ACSST5Y2024.S1810 — intended published subject table; source of field definitions only, not successfully retrieved.

Table definitions:
- https://api.census.gov/data/2024/acs/acs5/groups/B01003.html
- https://api.census.gov/data/2024/acs/acs5/groups/B19013.html
- https://api.census.gov/data/2024/acs/acs5/groups/B17001.html
- https://api.census.gov/data/2024/acs/acs5/groups/B18101.html
- https://api.census.gov/data/2024/acs/acs5/subject/groups/S1810.html
Census statistical testing guidance: https://www2.census.gov/programs-surveys/acs/tech_docs/statistical_testing/2025_Instructions_for_Stat_Testing_ACS.pdf

## Data dictionary
| Output field(s) | Definition / source |
|---|---|
| geoid, geoid_fq | TIGER GEOID (11 digits), GEOIDFQ (fully qualified summary-level key) |
| state_fips, county_fips, county, tract_code, tract_name | TIGER identifying fields; county name from starter config |
| acs_start, acs_end, tiger_year | 2020, 2024, 2024 respectively |
| aland_m2, awater_m2, land_km2 | TIGER ALAND and AWATER, land area divided by 1,000,000 |
| label_lat, label_lon | TIGER internal point, not population-weighted origin; not used for routing yet |
| population, population_moe | B01003_001E/M |
| population_density, population_density_moe | population and population MOE / land_km2, persons per km² |
| median_household_income, median_household_income_moe | B19013_001E/M, 2024 inflation-adjusted US dollars |
| poverty_universe, poverty_universe_moe | B17001_001E/M persons for whom poverty status is determined |
| poverty_count, poverty_count_moe | B17001_002E/M persons below poverty level |
| poverty_rate, poverty_pct | numerator / universe, fraction and percent respectively |
| poverty_pct_moe_approx | approximate 90% MOE in percentage points |
| disability_universe, disability_universe_moe | B18101_001E/M civilian noninstitutionalized population |
| disability_count | sum of B18101 estimate lines 004,007,010,013,016,019,023,026,029,032,035,038; mutually exclusive age/sex categories with disability |
| disability_count_moe | root-sum-square of those twelve MOEs, approximate |
| disability_rate, disability_pct | disability count / civilian noninstitutionalized population, fraction and percent |
| disability_pct_moe | approximate 90% percentage-point MOE when B18101 used; published S1810 percentage MOE if exact input provided |
| disability_source | explicitly identifies B18101 fallback or S1810 published data |
| S1810_status | exact subject table retrieval status |
| S1810_C01_001E/M | published total civilian noninstitutionalized population (unavailable in this version) |
| S1810_C02_001E/M | published population with disability (unavailable) |
| S1810_C03_001E/M | published percent with disability (unavailable) |

All published ACS MOEs are 90% confidence margins. For derived subset proportions, approximate MOE (percentage points) = 100 * sqrt(MOE_n² - p² * MOE_d²) / d; if radicand negative use plus instead of minus. A zero or missing denominator produces null. Negative Census sentinel values are converted to null, never interpreted as actual numbers. Population density MOE treats TIGER land area as fixed. A derived MOE ignores covariance and may differ from a published MOE; use published values when available.

## Validation results
373 unique GEOIDs; all four detailed source tables match all 373 TIGER tracts one-to-one. No duplicate or out-of-scope features. County counts: Adams 27; Cumberland 55; Dauphin 67; Lancaster 116; York 108. GDAL read the result as EPSG:4326 and validated every nonempty polygon with GEOS. CSV and GeoJSON GEOID lists and attributes match. Median income and MOE are null for 42041981001 and 42041981606. Tract 42041981001 has a zero poverty and disability universe, so rates and their MOEs are null, not zero. The sum of tract population estimates is 1,684,886; this is not an independently published five-county total.

## Reproduction
Extract raw/tracts.zip into raw/tiger/. Use GDAL:
```shell
ogr2ogr -f GeoJSON -t_srs EPSG:4326 -lco RFC7946=YES -where "COUNTYFP IN ('001','041','043','071','133')" raw/boundaries.geojson raw/tiger/tl_2024_42_tract.shp
python build_tract_demographics.py --raw raw --out outputs
```
To replace the fallback with the exact subject-table values, obtain the 2024 five-year S1810 flat CSV (download ZIP, extract the Data.csv) for these tracts and run the same command with `--s1810 path/to/ACSST5Y2024.S1810-Data.csv`. The script enforces a one-to-one match with all tract GEOIDs. Test after retrieval; this optional input path has not yet been exercised against live S1810 data.

## ArcGIS Online
Content > New item > Your device > select GeoJSON > create hosted feature layer (if permitted). Title: Central PA Tract Demographics 2020–2024. Add to the previously saved web map. The data are already filtered to the five study counties. Keep the old filtered tract layer as a boundary reference but hide it if redundant. Style by population_density, poverty_pct, median_household_income or disability_pct (B18101 derived). Do not use the empty S1810 columns for mapping. For the CSV, choose a hosted table or add to Power BI; do not geocode rows as points unless explicitly creating a separate point analysis.

## Interpretation
ACS estimates represent a five-year period, not a point-in-time census, and sampling uncertainty varies across tracts. Income medians should not be averaged to derive county medians. Aggregate rates using summed counts/universes; don't average tract percentages. No provider locations, shortage data, travel times, or expansion score are included in this demographic phase. No personally identifiable or patient data are included.
