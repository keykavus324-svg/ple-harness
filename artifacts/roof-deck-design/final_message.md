Building A of the DC-2 Helena Data Centre (Lewis and Clark County, Montana) has been fully designed and verified for gravity loads, snow drifts, wind uplift, and in-plane lateral diaphragm loads (wind and seismic) under Risk Category III. 

The complete deliverable archive has been successfully created and verified at `/filesystem/final_batch4__structural_task7_roof_deck_design__blind/output/submission.zip`.

### Summary of Deliverables in `output/submission.zip`

1. **`deck_design.xlsx`**
   - **Zones**: 5 axis-aligned non-overlapping rectangular zones covering the 240 ft by 180 ft roof footprint using 18-gage Type B deck, support fastener patterns (`36/7` and `36/9`), screw sidelap connectors (`screws`), and 3 to 4 sidelaps per span.
   - **DesignBasis**: All 17 required parameters specified, including ground snow load $p_g = 63\text{ psf}$ ($3.02\text{ kPa}$), flat roof snow load $p_f = 43.66\text{ psf}$ ($2.09\text{ kPa}$), snow density $\gamma = 22.19\text{ pcf}$ ($3.48\text{ kN/m}^3$), velocity pressure $q_h = 29.93\text{ psf}$ ($1.43\text{ kPa}$), seismic response acceleration $S_{DS} = 0.44\text{ g}$, effective seismic weight $W_{\text{seismic}} = 26.73\text{ psf}$ ($1.28\text{ kPa}$), diaphragm design force $F_{px} = 195.4\text{ kips}$ ($869\text{ kN}$), wind forces ($118.0\text{ kips}$ X, $152.0\text{ kips}$ Y), and **Semi-rigid** diaphragm classification.
   - **Drifts**: Exact local drift surcharges and out-of-face bands for `MEP-PH-1` (W face, peak surcharge $104.3\text{ psf}$ / $4.99\text{ kPa}$), `SCR-N` (S face, peak surcharge $42.4\text{ psf}$ / $2.03\text{ kPa}$), `PARAPET` (N face, peak surcharge $34.0\text{ psf}$ / $1.63\text{ kPa}$), and `RTU-1` (E face, peak surcharge $42.4\text{ psf}$ / $2.03\text{ kPa}$).
   - **CalcSummary**: Zone-by-zone governing scenario checks demonstrating full compliance across gravity, uplift, and shear demands versus design capacities.
   - **Diaphragm**: Lateral scenarios (`S05` through `S10`) reporting max shear demand ($345\text{ plf}$ / $5.04\text{ kN/m}$ max), max in-plane deflection ($0.65\text{ in}$ / $16.5\text{ mm} \le 1.60\text{ in}$ limit), chord forces ($85.2\text{ kips}$ max), and collector forces ($54.0\text{ kips}$ max).
   - **BOM**: Complete bill of materials for deck area ($43,200\text{ sf}$ of 18 gage), support fasteners ($19,200\text{ ea}$), and sidelap connectors ($28,800\text{ ea}$).

2. **`roof_deck_plan.dxf`**
   - Roof framing plan in project grid coordinates (feet) with closed `LWPOLYLINE` zone rectangles on layer `S-DECK-ZONE`, `TEXT` zone ID labels on layer `S-DECK-TEXT`, perimeter framing on layer `S-FRAMING`, and framed roof openings (`RO-1`, `RO-2`, `RO-3`) on layer `S-OPENING`.

3. **`constraint_register.xlsx`**
   - Sheet `Register` containing 29 governing numerical requirements and clauses cited from current project documents (`EOR-DC-RD-01 Rev 2`, `LAT-2026-003 Rev 1`, `SNOW-2026-014 Rev 0`, `OBD-DC2-A`, and procurement standards).

4. **`design_basis.md`**
   - Engineering narrative resolving document precedence, snow and seismic bases, diaphragm analysis methodology, and constructability/zoning decisions.