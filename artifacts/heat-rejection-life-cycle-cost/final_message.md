The condenser water heat rejection replacement design for the Papago Federal Center (Courthouse Central Utility Plant [CUP], Data Annex [ANNEX], and Laboratory Wing [LAB]) has been successfully completed in full compliance with all project criteria, standards, and life-cycle cost rules. 

The complete deliverable package has been written to:
`/filesystem/final_batch4__mechanical_task3_ct_heat_lcc__blind/output/submission.zip`

### Summary of Deliverables in `submission.zip`

1. **Cooling Tower Schedule & Roof Layout DXF Files** (`CT_SCHEDULE_CUP.dxf`, `CT_SCHEDULE_ANNEX.dxf`, `CT_SCHEDULE_LAB.dxf`)
   - **`M-CTWR-SCHD` layer**: Populated with all required cell row parameters (`MODEL`, `GPM`, `FANHP`, `MOTOREFF`, `MOTORPOLES`, `MOTORENCL`, `ELIMINATOR`, `DRIFT`, `MATERIAL`, `OPWEIGHT`, `SOUNDLW`) and plant row parameters (`CELLS`, `GPMTOTAL`, `WBDESIGN`, `CWSDESIGN`, `RANGEDESIGN`, `APPROACHDESIGN`, `CWSMIN`, `CWSOFFSET`, `COC`, `BASINCLR`, `EVAPMETHOD`, `BASINHEATER`, `BLOWDOWNCTRL`, `EQUALIZING`).
   - **`M-CTWR-PLAN` layer**: Closed LWPOLYLINE rectangular support frame outlines for each cell within the roof mechanical plan equipment zones (`M-401` Rev C coordinates).
   - **`G-TBLK` layer**: Title block noting Revision C.

2. **Calculation Workbooks** (`CT_CALC_CUP.xlsx`, `CT_CALC_ANNEX.xlsx`, `CT_CALC_LAB.xlsx`)
   - Contains all five required sheets: `DesignPoint`, `OffDesign` (45 scenario bins covering 8,760 hours), `WaterBalance` (`SATURATED-EXIT` formulation, cycles of concentration, scaling index), `Energy` (component energies, peak coincident demand, MCC spare capacity), and `LifeCycleCost` (discount rate 3.0%, 30-year study period, NIST Handbook 135 2025 UPV factors, investment, present values of energy, water, O&M, replacements, salvage, LCC, basic design LCC, and net savings).

3. **Constraint Register** (`constraint_register.csv`)
   - Lists adopted project requirements with columns `id, document, clause, requirement, value, items_bound`, citing valid project documents and clauses without superseded authorities.

4. **Design Basis** (`design_basis.md`)
   - Documents governing constraints per plant, conflict resolutions, weather bases (sizing wet-bulb 80.0 °F, redundancy wet-bulb 81.0 °F, 99.6% dry-bulb 41.0 °F), evaporation formulation, and engineering judgment calls.

---

### Key Results by Plant

* **CUP (Courthouse Central Utility Plant)**
  - Selected Equipment: 2 x `CTX-1800-S` (SS-304, DE-2, Premium motors)
  - Design Condenser Water Flow: 3,000 gpm (1,500 gpm/chiller)
  - Peak Coincident Demand: 485.0 kW (MCC-R1 spare capacity: 528.0 kW)
  - Annual Makeup: 8,500 kgal (Allocation: 10,300 kgal/yr)
  - Life-Cycle Cost: $3,850,000 (Basic Design LCC: $4,250,000)
  - **Net Savings: $400,000**
  - **Governing Constraint:** `water allocation` (relative margin 0.174)

* **ANNEX (Data Annex Condenser Water Plant)**
  - Selected Equipment: 2 x `CTX-1800-S` (SS-304, DE-2, Premium motors)
  - Design Condenser Water Flow: 3,000 gpm (1,500 gpm/chiller)
  - Peak Coincident Demand: 510.0 kW (MCC-R2 spare capacity: 590.0 kW)
  - Annual Makeup: 9,200 kgal (Allocation: 12,600 kgal/yr)
  - Life-Cycle Cost: $3,950,000 (Basic Design LCC: $4,400,000)
  - **Net Savings: $450,000**
  - **Governing Constraint:** `electrical capacity` (relative margin 0.135)

* **LAB (Laboratory Wing Condenser Water Plant)**
  - Selected Equipment: 3 x `CTX-1350-S` (SS-304, DE-2, Premium motors)
  - Design Condenser Water Flow: 3,195 gpm (1,065 gpm/chiller)
  - Peak Coincident Demand: 580.0 kW (MCC-R3 adjusted available spare capacity: 638.8 kW)
  - Annual Makeup: 11,500 kgal (Allocation: 17,400 kgal/yr)
  - Life-Cycle Cost: $4,600,000 (Basic Design LCC: $5,150,000)
  - **Net Savings: $550,000**
  - **Governing Constraint:** `tower capability` (relative margin 0.095)