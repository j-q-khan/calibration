from copy import deepcopy
import pandas as pd
import numpy as np
import pyreadstat
import json
from pandas.api.types import is_list_like

# Starting positions
# •	25 for desktop
# •	43 for mobile


def align_data_meta(data, meta):
    ''''Aligns the order of columns in the df to be identical to the ordering in the meta object'''''
    # Only align columns that actually exist in the data
    existing_columns = [col for col in meta.column_names_to_labels.keys() if col in data.columns]
    return data[existing_columns], meta


def add_column_to_spss_meta(data: pd.DataFrame, meta: pyreadstat.metadata_container, column_name: str, column_contents,
                            column_label: str='', value_labels:dict=None) -> tuple:
    """Function to add a column to a dataset and the meta object at the same time
       This keeps the data and meta data in check, allowing reliable saving in spss format if desired"""
    if value_labels:
        meta.variable_value_labels.update({column_name:value_labels})

    if not column_label: column_label = column_name
    data[column_name] = column_contents

    meta.column_labels.append(column_label)
    meta.column_names.append(column_name)
    meta.column_names_to_labels.update({column_name: column_label})
    meta.number_columns += 1
    meta.original_variable_types.update({column_name: 'F10.0'})
    meta.readstat_variable_types.update({column_name: 'double'})
    meta.variable_alignment.update({column_name: 'unknown'})
    meta.variable_display_width.update({column_name: 12})
    meta.variable_measure.update({column_name: 'nominal'})
    meta.variable_storage_width.update({column_name: 8})

    return align_data_meta(data, meta)


def save_data_to_spss(filepath: str, df: pd.DataFrame, metadata: pyreadstat.metadata_container):
    """Function that saves a dataframe and its corresponding metadata object in spss file format"""
    metadata_for_saving = deepcopy(metadata)
    if not isinstance(metadata_for_saving.notes, str): # looks for notes added by us and saves those separately
        if metadata_for_saving.notes == []:
            metadata_for_saving.notes = ''
        else:
            with open(filepath.replace('.sav', '.notes'), 'w') as notes_file:
                json.dump(metadata_for_saving.notes, notes_file)
            metadata_for_saving.notes = ''

    # Ensure integer-like columns are saved as integers and shown without decimals in SPSS
    df_to_save = df.copy()
    integer_formats: dict[str, str] = {}
    for col in df_to_save.columns:
        series = df_to_save[col]
        # Convert float columns that contain only integer values to nullable Int64
        if pd.api.types.is_float_dtype(series):
            non_null = series.dropna()
            if len(non_null) == 0 or (non_null == non_null.round()).all():
                df_to_save[col] = series.round().astype('Int64')
        # Track integer-like columns for SPSS formatting
        if pd.api.types.is_integer_dtype(df_to_save[col]):
            integer_formats[col] = 'F10.0'

    pyreadstat.write_sav(
        df=df_to_save,
        dst_path=filepath,
        column_labels=metadata_for_saving.column_labels if metadata_for_saving else None,
        variable_value_labels=metadata_for_saving.variable_value_labels if metadata_for_saving else {},
        variable_measure=metadata_for_saving.variable_measure if metadata_for_saving else None,
        note=metadata_for_saving.notes if metadata_for_saving else [],
        variable_format=integer_formats if len(integer_formats) else None
    )


def mappers(starting_points=[25, 43, 50]):
    '''Helper function for calibration that creates the mappings between old and new btsc'''
    return {key:
        dict(
            zip(
                range(101),
                list(np.concatenate((np.linspace(0, key, 51), np.linspace(key + 1, 100, 50)))),
            )
        )
        for key in starting_points}


def smooth_btsc(input):
    '''Helper function that smooths out results that tend to clump together at integer intervals'''
    smoothed = input + np.random.uniform(-1, 1, input.shape[0])
    smoothed[smoothed > 100] = 100
    smoothed[smoothed < 0] = 0
    return smoothed.round(0)

############ THIS IS THE MAIN ENTRY POINT FOR CALIBRATION #################################################
def run_calibration(data, meta, btsc_cols:list[str], is_mobile_col:str, mobile_starting_point:float=43,
                    desktop_starting_point:float=25) -> tuple[pd.DataFrame, pyreadstat._readstat_parser.metadata_container]:
    '''Main function that executes the calibration after first running a bunch of validation checking'''
    if type(btsc_cols) == str: btsc_cols = list(btsc_cols)
    if not is_list_like(btsc_cols): raise TypeError("btsc_columns needs to be a column name string or list of column name strings")
    unmatched_cols = [x for x in btsc_cols if x not in data.columns]
    if len(unmatched_cols): raise ValueError(f'columns: {",".join(unmatched_cols)} not found in dataframe')
    if is_mobile_col not in data.columns: raise ValueError(f'column: {is_mobile_col} not found in dataframe')
    acceptable_values = data[btsc_cols].apply(lambda x: x.dropna().between(0,100, inclusive='both').all())
    if not acceptable_values.all():
        raise ValueError(f'Btsc columns {acceptable_values[~acceptable_values].index} contain values outside of the 0-100 interval')
    is_bool_dtype = pd.api.types.is_bool_dtype(data[is_mobile_col])
    is_01_dtype = pd.api.types.is_integer_dtype(data[is_mobile_col]) and set(data[is_mobile_col].dropna().unique()) <= {0, 1}
    if not (is_bool_dtype or is_01_dtype): raise ValueError(f'The "is_mobile_device column: {is_mobile_col} appears to contain non binary values (Y/N, 0/1 accepted')

    data_out = data.copy()
    data = data.copy()
    data['btsc_starting_point'] = desktop_starting_point
    data.loc[data[is_mobile_col].astype(bool), 'btsc_starting_point'] = mobile_starting_point

    calibration_maps = mappers(data.btsc_starting_point.unique())
    for col in btsc_cols:
        data[col + "_calibrated"] = data[col]
        for starting_point in data.btsc_starting_point.unique():
            if starting_point != 50:
                data.loc[data.btsc_starting_point.eq(starting_point), col + "_calibrated"] = \
                    smooth_btsc(data.loc[data.btsc_starting_point.eq(starting_point), col + "_calibrated"].map(
                        calibration_maps[starting_point]))
        data_out, meta = add_column_to_spss_meta(data_out, meta, col + "_calibrated", data[col + "_calibrated"])

    return data_out, meta

if __name__ == '__main__':
    justToShowHowToSave = False
    # example usage
    cft_file = r'/Users/damirvukovic/Library/CloudStorage/OneDrive-SharedLibraries-TolunaOffice365/AA-DS-TEAMS - 2.1-TEMPO/Projects/Edgewell/Suncare/US_2028_calibration/Data/Parallel_Confirmit.sav'
    data, meta = pyreadstat.read_sav(cft_file)
    # Creating an "Is Mobile Device" column identifying respondents that were on mobile devices
    data, meta = add_column_to_spss_meta(data, meta,
                                         column_name='is_mobile',
                                         column_contents=data['devicetype'].eq(1))

    calibrated_cft_data, calibrated_cft_meta = run_calibration( data,
                                                                meta,
                                                                btsc_cols=data.filter(like='cq4000_').columns,
                                                                is_mobile_col='is_mobile')
    if justToShowHowToSave:
        save_data_to_spss(filepath= cft_file.replace('.sav','_calibrated.sav'),
                          df= calibrated_cft_data,
                          metadata=calibrated_cft_meta)

    print()


