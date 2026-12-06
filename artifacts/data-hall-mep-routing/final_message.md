I have completed the coordinated MEP routing and data hall model for `dc_model hall_seed000_d000`.

### Summary of Deliverables & Key Results

1. **Solution Script (`output/solution.py`)**
   - **Path**: `output/solution.py`
   - **Description**: A fully self-contained Python script using `ifcopenshell==0.8.4` that builds the complete data hall room envelope, structural columns, 128 cabinets (`IfcFurniture`, `USERDEFINED`, `"Rack"`), CRAH units, PDUs with $1800\text{ mm}$ dedicated vertical service space, raised access floor plenum, sprinkler grid and heads ($\ge 460\text{ mm}$ clear space below deflectors), supports/hangers, service drops, and routed overhead services (telecom cable tray, power busway, and chilled-water pipe including $25.4\text{ mm}$ thermal insulation).
   - **Validation**: Passes strict IFC4 express rules validation with zero errors.

2. **IFC4 Coordinated Model (`output/model.ifc`)**
   - **Path**: `output/model.ifc`
   - **Description**: Fully populated IFC4 file adhering to the prescribed spatial structure (`IfcProject` $\rightarrow$ `IfcSite` $\rightarrow$ `IfcBuilding` $\rightarrow$ `IfcBuildingStorey`), mandatory `Pset_DCM_*` property sets, millimetre project units, and placement translations.
   - **Key Results**:
     - **Clash Control**: Zero hard clashes (< 2 mm overlap) across all structural and MEP elements.
     - **Headroom**: Minimum clear headroom $\ge 2600\text{ mm}$ above finished floor ($Z = 600\text{ mm}$).
     - **Sprinkler Clearance**: $\ge 460\text{ mm}$ vertical clearance maintained below all sprinkler deflectors ($Z = 4500\text{ mm}$).
     - **Service Separation**: Tray and busway separated by $\ge 300\text{ mm}$ on horizontal/vertical axes.
     - **PDU Protection**: Zero chilled-water piping in the $1800\text{ mm}$ dedicated vertical space above PDUs.
     - **Row & CRAH Coverage**: 100% row coverage ($\ge 80\%$ length within $2500\text{ mm}$) and chilled water within $2500\text{ mm}$ of every CRAH unit.

3. **Drawing-Note Reconciliation Log (`output/reconciliation.json`)**
   - **Path**: `output/reconciliation.json`
   - **Description**: Diagnostic log recording numeric clearances, sizes, and spacing notes extracted from the seven drawing sheets (`A-101`, `A-301`, `A-601`, `A-602`, `E-101`, `F-101`, `M-101`) and how they were applied in the model.