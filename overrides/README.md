# Sub-index overrides

Drop CSV files here to override the modelled sub-indices with real data.

Filename → which model picks it up:

- `food_subindex.csv` → basket food sub-index
- `energy_subindex.csv` → basket energy sub-index
- `housing_subindex.csv` → basket housing sub-index
- `transport_subindex.csv` → basket transport sub-index
- `other_subindex.csv` → basket other sub-index
- `urban_cpi.csv` → urban CPI variant
- `rural_cpi.csv` → rural CPI variant

CSV format: header row optional, first column = year, second column = index level.
The level's absolute base doesn't matter — models rebase to their reference year.
