import pandas as pd
import json

"""
convert this file from function to a class that contains functions :
    1-finding metrics function,finding dimenssions function,finding dates function
    2-  elif pd.api.types.is_numeric_dtype(df[col]):
            inventory['metrics'].append(col)

        elif df[col].nunique() < 25:
            inventory['dimensions'].append(col) 
            for the above conditions check if they are feasable condition that we can rely on on our project 

    3- try to find trends through dates or trends for a specific category like adding a custom function for certain cloumns that can
    provide us with valuable insights 

"""


def leadirioum_engine(file_path):
    # 1. Load data safely (Simplified for Excel)
    try:
        # read_excel handles encoding automatically!
        df = pd.read_excel(file_path)
    except Exception as e:
        return {"error": f"Error loading file: {e}"}

    # 2. HEURISTIC DETECTION: Categorize columns by behavior
    inventory = {
        'metrics': [],
        'dimensions': [],
        'dates': []
    }

    for col in df.columns:
        if df[col].isnull().all():
            continue

        if 'date' in col.lower() or 'تاريخ' in col or pd.api.types.is_datetime64_any_dtype(df[col]):
            try:
                df[col] = pd.to_datetime(df[col])
                inventory['dates'].append(col)
            except:
                pass

        elif pd.api.types.is_numeric_dtype(df[col]):
            inventory['metrics'].append(col)

        elif df[col].nunique() < 25:
            inventory['dimensions'].append(col)

    # 3. DYNAMIC ANALYSIS MODULES
    final_report = {
        "detected_schema": inventory,
        "insights": {}
    }

    if inventory['metrics']:
        final_report['insights']['overall_totals'] = df[inventory['metrics']].sum().to_dict()

    if inventory['dimensions'] and inventory['metrics']:
        breakdowns = {}
        for dim in inventory['dimensions']:
            # Drop NaN dimensions and group
            grouped = df.dropna(subset=[dim]).groupby(dim)[inventory['metrics']].sum()
            breakdowns[dim] = grouped.to_dict(orient='index')
        final_report['insights']['category_breakdowns'] = breakdowns

    if inventory['dates'] and inventory['metrics']:
        date_col = inventory['dates'][0]
        # Group by Date (Year-Month) for cleaner trend lines
        df['year_month'] = df[date_col].dt.to_period('M').astype(str)
        trends = df.groupby('year_month')[inventory['metrics']].sum()
        final_report['insights']['time_trends'] = trends.to_dict(orient='index')

    return final_report


# --- Execution ---
# Put your exact path here when calling the function
my_file = r"C:\Users\User\Desktop\Camgain data.xlsx"

# Use a raw string (r"...") for Windows paths to avoid \U escape errors
result = leadirioum_engine(my_file)

# Print the result in a clean, readable JSON format
print(json.dumps(result, indent=4, ensure_ascii=False))