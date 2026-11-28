"""
Frozen copy of the notebook's post-analysis (the test oracle for etdac_editprinter.etdac_terms).

Copied verbatim in step 6b.2 from the package before it was rewritten:
- crop_heatmap_byatm from src/qm_etdac_calculator/etdac_operations.py;
- the term loop and the DataFrame of src/qm_etdac_calculator/etdac_editprinter.py (the cell
  "Calculating the 4 (more) terms of the transition intensities"), wrapped in notebook_terms()
  whose parameters are the notebook's own variable names.
Do not edit (same rule as notebook_reference.py, ADR 0002).
"""

import pandas as pd


def crop_heatmap_byatm(etdac_m, row_cond, col_cond):
    """
    Crop the electron transition density atomic 
     contribution matrix by using a range of atoms
     that are in the core space and in the virtual
     space.
    Args:
    etdac_m (pd.frame): Electron transition density atomic 
     contribution matrix.
    row_cond (lambda): if-statement using the range of 
     atoms of the core space.
    col_cond (lambda): if-statement using the range of
     atoms of the virtual space.
    Outputs:
     etdac_m cropped by using two lambda functions.
    """
    return etdac_m.loc[
    [i for i in etdac_m.index.values if row_cond(i)],
    [i for i in etdac_m.columns.values if col_cond(i)]
    ]


def notebook_terms(heatmap, atomAi, atomAf, atomBi, atomBf, atomFi, atomFf, atomYi, atomYf, atomYf2):
    inter_fosce = []
    all_fosce = []
    FYpi_inter_fosce = []
    YFpi_inter_fosce = []
    aropi_inter_fosce = []
    keys = []

    for key in heatmap.keys():
        keys.append(key)
        row_cond_1, col_cond_1 = lambda i: i > atomAf, lambda i: i < atomBi
        row_cond_2, col_cond_2 = lambda i: i <= atomAf, lambda i: i >= atomBi
        inter_fosce.append(
            crop_heatmap_byatm(heatmap[key], row_cond_1, col_cond_1).sum().sum() +
            crop_heatmap_byatm(heatmap[key], row_cond_2, col_cond_2).sum().sum()
        )
        row_cond_1 = lambda i: i >= atomFi and i <= atomFf
        col_cond_1 = lambda i: (i >= atomYi and i <= atomYf) or i == atomYf2
        FYpi_inter_fosce.append(
            crop_heatmap_byatm(heatmap[key], row_cond_1, col_cond_1).sum().sum()
            )
        row_cond_1 = lambda i: (i >= atomYi and i <= atomYf) or i == atomYf2
        col_cond_1 = lambda i: i >= atomFi and i <= atomFf
        YFpi_inter_fosce.append(
            crop_heatmap_byatm(heatmap[key], row_cond_1, col_cond_1).sum().sum()
            )
        
        aropi_inter_fosce = [FYpi_inter_fosce[i] + YFpi_inter_fosce[i] for i in range(len(inter_fosce))]
        
        all_fosce.append(heatmap[key].sum().sum())
        
    intra_fosce = [all_fosce[i] - inter_fosce[i] for i in range(len(inter_fosce))]

    dfftotal_fosce = pd.DataFrame({'hash': [i for i in keys],\
                                   'inter_fosce': [i for i in inter_fosce],\
                                   'intra_fosce': [i for i in intra_fosce],\
                                   'all_fosce': [i for i in all_fosce],\
                                   'FY_pi':[i/max(inter_fosce) for i in FYpi_inter_fosce],\
                                   'YF_pi':[i/max(inter_fosce) for i in YFpi_inter_fosce],\
                                   'pi_pi':[i/max(inter_fosce) for i in aropi_inter_fosce],\
                                   'abs_pi_pi':[i for i in aropi_inter_fosce]
                                  })
    return dfftotal_fosce
