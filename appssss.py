import streamlit as st
import math
import pandas as pd
import matplotlib.pyplot as plt

# =========================================================
# PAGE CONFIG
# =========================================================
st.set_page_config(page_title="Pavement Design Tool", layout="wide")

st.title("🏗️ Pavement Design Tool")
st.subheader("JKR ATJ 5/85 vs AASHTO 1993 (Improved Engine)")

# =========================================================
# INPUTS
# =========================================================
st.sidebar.header("Traffic Inputs")

aadt = st.sidebar.number_input("AADT (veh/day)", value=1000.0, min_value=0.0)
growth = st.sidebar.number_input("Growth Rate (%)", value=3.0, min_value=0.0)
years = st.sidebar.number_input("Design Life (years)", value=20, min_value=1)
hv = st.sidebar.number_input("Heavy Vehicle (%)", value=20.0, min_value=0.0, max_value=100.0)

dd = st.sidebar.number_input("Directional Distribution (DD)", value=0.5)
ld = st.sidebar.number_input("Lane Distribution (LD)", value=0.8)
truck_factor = st.sidebar.number_input("Truck Factor", value=1.5)

st.sidebar.header("Subgrade")
cbr = st.sidebar.number_input("CBR (%)", value=5.0, min_value=1.0)

st.sidebar.header("AASHTO Inputs")
reliability = st.sidebar.selectbox("Reliability (%)", [50,75,85,90,95,99], index=3)
So = st.sidebar.number_input("Standard Deviation So", value=0.45)
Pi = st.sidebar.number_input("Initial Serviceability Pi", value=4.2)
Pt = st.sidebar.number_input("Terminal Serviceability Pt", value=2.5)

run = st.sidebar.button("Run Design")

# =========================================================
# JKR CATALOG
# =========================================================
JKR = {
    "T1": {"SG1": (50,150,150), "SG2": (50,200,150), "SG3": (50,200,100), "SG4": (50,250,100)},
    "T2": {"SG1": (50,150,200), "SG2": (50,200,200), "SG3": (50,250,150), "SG4": (50,300,150)},
    "T3": {"SG1": (75,200,200), "SG2": (75,250,200), "SG3": (75,300,150), "SG4": (75,350,150)},
    "T4": {"SG1": (100,250,250), "SG2": (100,300,250), "SG3": (100,350,200), "SG4": (100,400,200)},
    "T5": {"SG1": (125,300,300), "SG2": (125,350,300), "SG3": (125,400,250), "SG4": (125,450,250)},
}

ZR_TABLE = {50:0.0,75:-0.674,85:-1.037,90:-1.282,95:-1.645,99:-2.327}

# =========================================================
# FUNCTIONS
# =========================================================
def traffic_class(esal):
    if esal < 1e6: return "T1"
    elif esal < 3e6: return "T2"
    elif esal < 1e7: return "T3"
    elif esal < 3e7: return "T4"
    return "T5"

def subgrade_class(cbr):
    if cbr <= 5: return "SG1"
    elif cbr <= 10: return "SG2"
    elif cbr <= 20: return "SG3"
    return "SG4"

def cbr_to_mr(cbr):
    return max(3000, 10.34 * (cbr ** 0.64) * 1000)

# =========================================================
# ESAL
# =========================================================
def calculate_esal(aadt, growth, years, hv, dd, ld, tf):
    r = growth / 100
    esal = 0

    for i in range(int(years)):
        traffic = aadt * 365 * ((1 + r) ** (i + 0.5))
        hv_traffic = traffic * (hv / 100)
        esal += hv_traffic * tf * dd * ld

    return esal

# =========================================================
# SN SOLVER
# =========================================================
def solve_sn(W18, Mr, ZR, So, Pi, Pt):

    W18 = max(W18, 1000)
    Mr = max(Mr, 3000)

    delta_psi = max(Pi - Pt, 0.5)
    SN = 3.0

    for _ in range(80):
        try:
            term = (
                ZR * So +
                9.36 * math.log10(SN + 1) -
                0.20 +
                (math.log10(delta_psi / 2.7) /
                 (0.40 + (1094 / ((SN + 1) ** 5.19)))) +
                2.32 * math.log10(Mr) -
                8.07
            )

            error = math.log10(W18) - term
            SN += error * 0.01

            SN = max(SN, 0.1)

            if abs(error) < 1e-4:
                break
        except:
            break

    return SN

# =========================================================
# AASHTO LAYER DESIGN
# =========================================================
def aashto_design(SN_req):

    a1, a2, a3 = 0.44, 0.14, 0.11
    m2, m3 = 1.0, 1.0

    D1, D2, D3 = 75, 150, 150

    for _ in range(800):

        SN = (
            a1 * (D1 / 25.4) +
            a2 * (D2 / 25.4) * m2 +
            a3 * (D3 / 25.4) * m3
        )

        if SN >= SN_req:
            break

        if D1 < 150:
            D1 += 5
        elif D2 < 400:
            D2 += 5
        else:
            D3 += 5

    return {"surface": D1, "base": D2, "subbase": D3, "SN": SN}

# =========================================================
# RUN
# =========================================================
if run:

    esal = calculate_esal(aadt, growth, years, hv, dd, ld, truck_factor)

    tclass = traffic_class(esal)
    sclass = subgrade_class(cbr)

    Mr = cbr_to_mr(cbr)
    ZR = ZR_TABLE[reliability]

    SN_req = solve_sn(esal, Mr, ZR, So, Pi, Pt)
    aashto = aashto_design(SN_req)
    jkr = JKR[tclass][sclass]

    # =====================================================
    # SUMMARY
    # =====================================================
    st.subheader("Results Summary")

    c1, c2, c3 = st.columns(3)
    c1.metric("ESAL", f"{esal:,.0f}")
    c2.metric("Traffic Class", tclass)
    c3.metric("Subgrade Class", sclass)

    st.metric("Required SN", round(SN_req, 3))
    st.metric("Achieved SN", round(aashto["SN"], 3))

    # =====================================================
    # TABLE
    # =====================================================
    st.subheader("JKR vs AASHTO Comparison")

    df = pd.DataFrame({
        "Layer": ["Surface", "Base", "Subbase", "Total"],
        "JKR (mm)": [jkr[0], jkr[1], jkr[2], sum(jkr)],
        "AASHTO (mm)": [
            aashto["surface"],
            aashto["base"],
            aashto["subbase"],
            aashto["surface"] + aashto["base"] + aashto["subbase"]
        ]
    })

    st.dataframe(df, use_container_width=True)

    # =====================================================
    # BAR CHART
    # =====================================================
    st.subheader("Thickness Comparison")

    layers = ["Surface", "Base", "Subbase"]
    x = range(len(layers))

    fig, ax = plt.subplots()

    ax.bar([i - 0.2 for i in x], [jkr[0], jkr[1], jkr[2]], width=0.4, label="JKR")
    ax.bar([i + 0.2 for i in x], [aashto["surface"], aashto["base"], aashto["subbase"]],
           width=0.4, label="AASHTO")

    ax.set_xticks(list(x))
    ax.set_xticklabels(layers)
    ax.set_ylabel("Thickness (mm)")
    ax.legend()

    st.pyplot(fig)

    # =====================================================
    # CROSS SECTION (FIXED: SURFACE ALWAYS TOP)
    # =====================================================
    st.subheader("Pavement Cross Section")

    def draw(ax, data, title):

        # bottom → top order (important)
        layers = [
            ("Subbase", "subbase"),
            ("Base", "base"),
            ("Surface", "surface")
        ]

        y = 0

        for name, key in layers:
            ax.bar(0, data[key], bottom=y, edgecolor="black")
            ax.text(
                0,
                y + data[key] / 2,
                f"{name} {data[key]} mm",
                ha="center",
                va="center",
                fontsize=9
            )
            y += data[key]

        ax.set_title(title)
        ax.set_xticks([])
        ax.set_ylim(0, y)

    fig, ax = plt.subplots(1, 2, figsize=(10, 5))

    draw(ax[0], {"surface": jkr[0], "base": jkr[1], "subbase": jkr[2]}, "JKR")
    draw(ax[1], aashto, "AASHTO")

    st.pyplot(fig)