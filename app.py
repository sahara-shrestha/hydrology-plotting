# app.py
import streamlit as st
import pandas as pd
import plotly.express as px
import numpy as np
from scipy.stats import skew, norm

import dropbox

V4_BASIN_PATH = "/basin_graphs_sahara/V4 Basin CSVs"

METADATA_PATH = (
    "/basin_graphs_sahara/"
    "Calibration_Basins_Metadata(Sheet1).csv"
)


dbx = dropbox.Dropbox(
    app_key=st.secrets["dropbox"]["app_key"],
    oauth2_refresh_token=st.secrets["dropbox"]["refresh_token"]
)
####
try:
    result = dbx.files_list_folder(V4_BASIN_PATH)

    BasinIDs = [
        item.name
        for item in result.entries
        if isinstance(item, dropbox.files.FolderMetadata)
    ]

    while result.has_more:
        result = dbx.files_list_folder_continue(result.cursor)

        BasinIDs.extend([
            item.name
            for item in result.entries
            if isinstance(item, dropbox.files.FolderMetadata)
        ])

    BasinIDs.sort()

    st.success(f"Found {len(BasinIDs)} basin folders!")

    st.write("First 10 GageIDs:")
    st.write(BasinIDs[:10])

except Exception as e:
    st.error(f"Dropbox error: {e}")
####
# Function Definitions
def lp3(Q, ppf=0.99):
    # estimate flood with nonexceedance probability `ppf`
    Q = np.log(Q)
    m = Q.mean()
    s = Q.std()
    g = skew(Q)
    
    # Frequency factor Kp, HH 18.2.29
    Kp = (2/g)*(1 + g*norm.ppf(ppf)/6 - g**2/36)**3 - 2/g
    return np.exp(m + s*Kp)

@st.cache_data
def get_metadata():
    _, response = dbx.files_download(METADATA_PATH)
    return pd.read_csv(
        BytesIO(response.content),
        dtype={"GageID": str}
    )

def getName(gage):
    metadata = get_metadata()
    match = metadata.loc[
        (metadata["GageID"] == gage) &
        (metadata["STANAME"].notna()),
        "STANAME"
    ]

    if not match.empty:
        return match.iloc[0]

    return "N/A"

# title
st.title("California Basin Runoff Plots")
"""
Program will plot: Daily Runoff, Annual Average Runoff, 10 & 50 Year Rolling Mean, Monthly Average Runoff for a given year, and 10 & 50 Year Rolling Estimates fo the 100 Year Flood.
"""

# basins/gages for dropdown
@st.cache_data
def get_basin_ids():
    result = dbx.files_list_folder(V4_BASIN_PATH)
    entries = result.entries

    while result.has_more:
        result = dbx.files_list_folder_continue(result.cursor)
        entries.extend(result.entries)

    return sorted([
        item.name for item in entries
        if isinstance(item, dropbox.files.FolderMetadata)
    ])

BasinIDs = get_basin_ids()
gage = st.selectbox("Select a gage", BasinIDs)
gage = st.selectbox("Select a gage", BasinIDs)

# ssp for dropdown
sspList = ["ssp245", "ssp585", "ssp370"]
ssps = st.multiselect("Select SSPs", sspList)

# GCM for dropdown
gcmList = ['ACCESS-CM2', 'CESM2-LENS', 'CNRM-ESM2-1', 'EC-Earth3-Veg', 'FGOALS-g3', 'GFDL-ESM4', 'HadGEM3-GC31-LL', 'INM-CM5-0', 'IPSL-CM6A-LR', 'KACE-1-0-G', 'MIROC6', 'MPI-ESM1-2-HR', 'MRI-ESM2-0', 'TaiESM1']
gcms = st.multiselect("Select GCMs", gcmList)

# graphs for dropdown
#graphsList = ["Daily Runoff Timeseries", "Average Annual Runoff", "Average Monthly Runoff", ]
#graphs = st.multiselect("Select graphs", graphsList)

"""
Choose year for monthly average runoff:
"""
year = st.number_input(
    "Pick year to plot",
    min_value=2015,
    max_value=2100,
    value=2015,
    step=1
)


# Run button
if st.button("Run"):

    # get relevant data
    dropbox_csv_path = (
        f"{V4_BASIN_PATH}/{gage}/{gage}_published_data.csv"
    )
    
    _, response = dbx.files_download(dropbox_csv_path)
    
    csv_data = BytesIO(response.content)
    
    allColumns = pd.read_csv(csv_data, nrows=0).columns.tolist()
    
    selectedColumns = [
        col for col in allColumns
        if any(ssp in col for ssp in ssps)
        and any(gcm in col for gcm in gcms)
    ]
    
    csv_data.seek(0)
    
    df = pd.read_csv(
        csv_data,
        usecols=["Date_Time"] + selectedColumns
    )
            
    # my own
    df["Date_Time"] = pd.to_datetime(df["Date_Time"], format="%Y%m%d")
    df = df.set_index("Date_Time")
    
    # Gage Name
    name = getName(gage)
    gageName = gage
    if name != "N/A":
        gageName += f" {name}"

    
    # Daily Runoff Timeseries
    fig = px.line(
        df,
        x=df.index,
        y=selectedColumns,
        title=f"Daily Runoff Timeseries - {gageName}",
        labels={
            "Date_Time": "Date",
            "value": "Runoff (cms)",
            "variable": "GCM\\SSP"
        }
    )
    fig.update_layout(
        xaxis_title="Date",
        yaxis_title="Runoff (cms)",
        legend_title="GCM\\SSP",
        hovermode="x unified"
    )
    # Mean line
    meanDaily = df.mean(axis=1)
    fig.add_scatter(
        x=meanDaily.index,
        y=meanDaily,
        mode="lines",
        name="Mean Line",
        line=dict(color="white", width=5)
    )
    st.plotly_chart(fig, use_container_width=True)

    
    # Average Annual Runoff
    yearly = (
        df[selectedColumns]
        .resample("YS-OCT")
        .mean()
    )
    fig = px.line(
        yearly,
        x=yearly.index,
        y=selectedColumns,
        title=f"Average Annual Runoff - {gageName}",
        labels={
            "Date_Time": "Water Year",
            "value": "Runoff (cms)",
            "variable": "GCM\\SSP"
        }
    )
    fig.update_layout(
        xaxis_title="Water Year",
        yaxis_title="Runoff (cms)",
        legend_title="GCM\\SSP",
        hovermode="x unified"
    )
    # Mean line
    meanYearly = yearly.mean(axis=1)
    fig.add_scatter(
        x=meanYearly.index,
        y=meanYearly,
        mode="lines",
        name="Mean Line",
        line=dict(color="white", width=5)
    )
    st.plotly_chart(fig, use_container_width=True)

    
    # 10 Year Rolling Annual Mean
    rolling10 = yearly.rolling(window=10).mean()
    fig = px.line(
        rolling10,
        x=rolling10.index,
        y=selectedColumns,
        title=f"10 Year Rolling Annual Mean - {gageName}",
        labels={
            "Date_Time": "Water Year",
            "value": "Runoff (cms)",
            "variable": "GCM\\SSP"
        }
    )
    fig.update_layout(
        xaxis_title="Water Year",
        yaxis_title="Runoff (cms)",
        legend_title="GCM\\SSP",
        hovermode="x unified"
    )
    # Mean line
    meanRolling10 = rolling10.mean(axis=1)
    fig.add_scatter(
        x=meanRolling10.index,
        y=meanRolling10,
        mode="lines",
        name="Mean Line",
        line=dict(color="white", width=5)
    )
    st.plotly_chart(fig, use_container_width=True)
    
    
    # 50 Year Rolling Annual Mean
    rolling50 = yearly.rolling(window=50).mean()
    fig = px.line(
        rolling50,
        x=rolling50.index,
        y=selectedColumns,
        title=f"50 Year Rolling Annual Mean - {gageName}",
        labels={
            "Date_Time": "Water Year",
            "value": "Runoff (cms)",
            "variable": "GCM\\SSP"
        }
    )
    fig.update_layout(
        xaxis_title="Water Year",
        yaxis_title="Runoff (cms)",
        legend_title="GCM\\SSP",
        hovermode="x unified"
    )
    # Mean line
    meanRolling50 = rolling50.mean(axis=1)
    fig.add_scatter(
        x=meanRolling50.index,
        y=meanRolling50,
        mode="lines",
        name="Mean Line",
        line=dict(color="white", width=5)
    )
    st.plotly_chart(fig, use_container_width=True)


    # Monthly Average Runoff (given year)
    yearDf = df[selectedColumns].loc[str(year)]
    monthly = yearDf.resample("MS").mean()
    fig = px.line(
        monthly,
        x=monthly.index,
        y=selectedColumns,
        title=f"{year} Average Monthly Runoff - {gageName}",
        labels={
            "Date_Time": "Month",
            "value": "Runoff (cms)",
            "variable": "GCM\\SSP"
        }
    )
    fig.update_layout(
        xaxis_title="Month",
        yaxis_title="Runoff (cms)",
        legend_title="GCM\\SSP",
        hovermode="x unified"
    )
    # Mean line
    meanMonthly = monthly.mean(axis=1)
    fig.add_scatter(
        x=meanMonthly.index,
        y=meanMonthly,
        mode="lines",
        name="Mean Line",
        line=dict(color="white", width=5)
    )
    st.plotly_chart(fig, use_container_width=True)


    # Rolling 10 Year Estimate of 100 Year Flood using LP3
    Q100_10 = df[selectedColumns].resample('YS-OCT').max().iloc[1:-1].rolling(window=10).apply(lp3, raw=True) # raw=True passes numpy array to lp3 function
    fig = px.line(
        Q100_10,
        x=Q100_10.index,
        y=selectedColumns,
        title=f"Rolling 10 Year Estimate of 100 Year Flood (LP3) - {gageName}",
        labels={
            "Date_Time": "Time",
            "value": "Q100 Runoff (cms)",
            "variable": "GCM\\SSP"
        }
    )
    fig.update_layout(
        xaxis_title="Water Year",
        yaxis_title="Q100 Runoff (cms)",
        legend_title="GCM\\SSP",
        hovermode="x unified"
    )
    # Mean line
    meanQ100_10 = Q100_10.mean(axis=1)
    fig.add_scatter(
        x=meanQ100_10.index,
        y=meanQ100_10,
        mode="lines",
        name="Mean Line",
        line=dict(color="white", width=5)
    )
    st.plotly_chart(fig, use_container_width=True)
    
    
    # Rolling 50 Year Estimate of 100 Year Flood using LP3
    Q100_50 = df[selectedColumns].resample('YS-OCT').max().iloc[1:-1].rolling(window=50).apply(lp3, raw=True) # raw=True passes numpy array to lp3 function
    fig = px.line(
        Q100_50,
        x=Q100_50.index,
        y=selectedColumns,
        title=f"Rolling 50 Year Estimate of 100 Year Flood (LP3) - {gageName}",
        labels={
            "Date_Time": "Time",
            "value": "Q100 Runoff (cms)",
            "variable": "GCM\\SSP"
        }
    )
    fig.update_layout(
        xaxis_title="Water Year",
        yaxis_title="Q100 Runoff (cms)",
        legend_title="GCM\\SSP",
        hovermode="x unified"
    )
    # Mean line
    meanQ100_50 = Q100_50.mean(axis=1)
    fig.add_scatter(
        x=meanQ100_50.index,
        y=meanQ100_50,
        mode="lines",
        name="Mean Line",
        line=dict(color="white", width=5)
    )
    st.plotly_chart(fig, use_container_width=True)
    
