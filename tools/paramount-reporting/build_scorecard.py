#!/usr/bin/env python3
"""
build_scorecard.py - Paramount Segment Scorecard.xlsx

Activity + leakage by Vena business segment (609 BNY / 610 Passaic / 612
Procurement), FY2026 on the 445 calendar. Reads the scorecard_*.json files that
fetch_data.py writes into DATA_DIR, writes a values-only workbook into OUT_DIR
(regenerated each refresh - no formulas, same convention as the sibling files).

Tabs: Read Me, Segment Scorecard, Credits Detail, HTI Detail, Waste Detail.

Measures (all reconciled against the 12/12 hand-build):
  Produced (yds)      = qty_printed * ref_product_yield.yield  (== Production file)
  Invoiced, gross ($) = order_ledger.invoiced_revenue by invoice_date
  Credits ($)         = order_credits.extended_price_change (negative), by site
  Net Invoiced ($)    = gross + credits
  Waste ($)           = BNY LIFT overprint proxy + Passaic entered waste, @ $/yd
"""
import os, json, datetime
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

DATA = os.environ.get("DATA_DIR", ".")
OUT  = os.environ.get("OUT_DIR", ".")

def load(name):
    with open(os.path.join(DATA, name)) as f:
        return json.load(f)

seg_rows = load("scorecard_segment.json")
credits  = load("scorecard_credits.json")
hti      = load("scorecard_hti.json")
waste    = load("scorecard_waste.json")
meta     = load("scorecard_meta.json")

AS_OF      = meta.get("as_of")
COST       = float(meta.get("grounds_cost_per_yd", 8.22))
WTARGET    = float(meta.get("waste_target_pct", 0.10))
WASTE_LAST = meta.get("waste_last_week")
CUR_MONTH  = int(meta.get("cur_month_445", 12))  # current 445 month (partial) -> asterisked

# ---- palette / styles (sibling-file look) -----------------------------------
NAVY   = "1F3A5F"; SLATE="30465F"; LT="EAF0F6"; BAND="F4F7FA"; RED="C0392B"
WHITE  = "FFFFFF"; GREY="7A8A99"
F_TITLE = Font(name="Calibri", size=14, bold=True, color=NAVY)
F_SUB   = Font(name="Calibri", size=9,  italic=True, color=GREY)
F_HDR   = Font(name="Calibri", size=10, bold=True, color=WHITE)
F_SEG   = Font(name="Calibri", size=11, bold=True, color=WHITE)
F_LBL   = Font(name="Calibri", size=10)
F_LBLB  = Font(name="Calibri", size=10, bold=True)
F_NET   = Font(name="Calibri", size=10, bold=True, color=NAVY)
F_NOTE  = Font(name="Calibri", size=8.5, italic=True, color=GREY)
FILL_HDR = PatternFill("solid", fgColor=NAVY)
FILL_SEG = PatternFill("solid", fgColor=SLATE)
FILL_TOT = PatternFill("solid", fgColor=LT)
FILL_BAND= PatternFill("solid", fgColor=BAND)
RIGHT = Alignment(horizontal="right")
LEFT  = Alignment(horizontal="left")
CENTER= Alignment(horizontal="center")
thin  = Side(style="thin", color="D5DEE7")
BORD  = Border(bottom=thin)

USD = '$#,##0;($#,##0)'
NUM = '#,##0'
PCT = '0.0%'

MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
# column plan: label, then per quarter (3 months + Q total), then FY YTD
COLS = ["Segment / line"]
for q in range(4):
    for mi in range(q*3, q*3+3):
        lbl = MONTHS[mi] + ("*" if (mi+1) >= CUR_MONTH else "")
        COLS.append(lbl)
    COLS.append("Q%d" % (q+1))
COLS.append("FY YTD")
NCOL = len(COLS)  # 18

# ---- reshape segment data ----------------------------------------------------
SEGS = [("bny","609 \u00b7 BNY (Digital)"),
        ("passaic","610 \u00b7 Passaic (Hand-Screen)"),
        ("procurement","612 \u00b7 Procurement (Resale)")]
by = {s:{m:{"produced":0,"gross":0,"credits":0,"waste":0} for m in range(1,13)} for s,_ in SEGS}
for r in seg_rows:
    s=r["site"]; m=int(r["mn"])
    for k in ("produced","gross","credits","waste"):
        by[s][m][k]=float(r[k])

def monthly(site, key):
    return [by[site][m][key] for m in range(1,13)]

def with_quarters(vals):
    """12 monthly values -> 17 cols (3+Q per quarter) + FY total."""
    out=[]; fy=0
    for q in range(4):
        qs=0
        for mi in range(q*3,q*3+3):
            out.append(vals[mi]); qs+=vals[mi]
        out.append(qs); fy+=qs
    out.append(fy)
    return out

LINES = [
    ("Produced (yds)",       "produced", NUM, False),
    ("Invoiced, gross ($)",  "gross",    USD, False),
    ("Credits ($)",          "credits",  USD, False),
    ("Net Invoiced ($)",     "net",      USD, True),
    ("Waste ($)",            "waste",    USD, False),
]

def seg_line(site, key):
    if key=="net":
        g=monthly(site,"gross"); c=monthly(site,"credits")
        return with_quarters([g[i]+c[i] for i in range(12)])
    return with_quarters(monthly(site,key))

# ============================ WORKBOOK ========================================
wb = openpyxl.Workbook()

# ---------- Read Me ----------
ws = wb.active; ws.title="Read Me"
ws.sheet_view.showGridLines=False
ws.column_dimensions["B"].width=112
rm=[("Paramount Segment Scorecard",F_TITLE),
    ("Activity and leakage by Vena business segment \u2014 FY%s (data as of %s)"%(meta.get("year_445"),AS_OF),F_SUB),
    ("",None),
    ("What this shows",F_LBLB),
    ("For each segment \u2014 609 BNY (Digital), 610 Passaic (Hand-Screen), 612 Procurement (Resale) \u2014 the month-by-month activity",F_LBL),
    ("(Produced yards and gross invoiced $), then the three leakage lines beneath it. Months collapse into quarters.",F_LBL),
    ("",None),
    ("The leakage lines",F_LBLB),
    ("\u2022  Credits \u2014 from order_credits, mapped to segment by site. Net Invoiced = gross + credits (credits are negative).",F_LBL),
    ("\u2022  Waste \u2014 Passaic from the weekly production entry (incl. post-waste); BNY from the LIFT overprint proxy. Dollarized at $%.2f/yd. Target 10%%."%COST,F_LBL),
    ("\u2022  HTI (Held-to-Invoice) \u2014 orders printed but not yet invoiced, aged. A live snapshot; a healthy book clears in ~1 week.",F_LBL),
    ("",None),
    ("Detail tabs",F_LBLB),
    ("Credits Detail (every credit/adjustment line), HTI Detail (every held order, oldest first), Waste Detail (Passaic weekly).",F_LBL),
    ("",None),
    ("Currency notes",F_LBLB),
    ("\u2022  * marks the current month \u2014 partial.",F_NOTE),
    ("\u2022  Waste is entered weekly by hand; it is current only through the week of %s. Weeks after that are not yet keyed,"%WASTE_LAST,F_NOTE),
    ("   so Nov\u2013Dec waste understates actual until the entry is caught up.",F_NOTE),
    ("\u2022  Produced yds uses the same print-qty \u00d7 yield measure as the Paramount Production workbook, so the two agree.",F_NOTE),
    ("\u2022  Gross = invoiced_revenue (the same field the Paramount Sales workbook uses).",F_NOTE),
]
for i,(txt,fnt) in enumerate(rm, start=2):
    c=ws.cell(i,2,txt)
    if fnt: c.font=fnt

# ---------- Segment Scorecard ----------
ss = wb.create_sheet("Segment Scorecard")
ss.sheet_view.showGridLines=False
r=1
ss.cell(r,1,"Segment Scorecard \u2014 Activity & leakage by Vena segment \u00b7 FY%s (as of %s)"%(meta.get("year_445"),AS_OF)).font=F_TITLE
r+=1
ss.cell(r,1,"Months collapse into quarters. Leakage lines (Credits, Waste, HTI) sit beneath each segment's activity. * = current/partial month.").font=F_SUB
r+=1
# header
hdr_row=r
for ci,lbl in enumerate(COLS, start=1):
    c=ss.cell(r,ci,lbl); c.font=F_HDR; c.fill=FILL_HDR
    c.alignment=LEFT if ci==1 else RIGHT
r+=1

def write_line(label, vals17, numfmt, bold=False, band=False):
    global r
    c=ss.cell(r,1,label); c.font=F_LBLB if bold else F_LBL
    if band: c.fill=FILL_BAND
    for ci,v in enumerate(vals17, start=2):
        cell=ss.cell(r,ci,round(v))
        cell.number_format=numfmt; cell.alignment=RIGHT
        cell.font=F_NET if bold else F_LBL
        if band: cell.fill=FILL_BAND
    r+=1

totals={ "produced":[0]*17,"gross":[0]*17,"credits":[0]*17,"net":[0]*17,"waste":[0]*17 }
for site,label in SEGS:
    # segment header band
    c=ss.cell(r,1,label); c.font=F_SEG; c.fill=FILL_SEG
    for ci in range(2,NCOL+1): ss.cell(r,ci).fill=FILL_SEG
    r+=1
    for llabel,key,fmt,bold in LINES:
        if site=="procurement" and key=="waste":
            continue
        vals=seg_line(site,key)
        write_line("   "+llabel, vals, fmt, bold=bold, band=(key=="net"))
        for i in range(17): totals[key][i]+=vals[i]

# TOTAL
c=ss.cell(r,1,"TOTAL \u2014 ALL SEGMENTS"); c.font=F_SEG; c.fill=FILL_SEG
for ci in range(2,NCOL+1): ss.cell(r,ci).fill=FILL_SEG
r+=1
for llabel,key,fmt,bold in LINES:
    write_line("   "+llabel, totals[key], fmt, bold=(key=="net"), band=(key=="net"))
r+=2

# ---- Waste vs 10% target panel ----
ss.cell(r,1,"Waste vs 10% target \u2014 FY YTD").font=F_LBLB; r+=1
wh=["Segment","Produced yds","Waste yds","Waste %","Target","vs target"]
for ci,h in enumerate(wh,start=1):
    c=ss.cell(r,ci,h); c.font=F_HDR; c.fill=FILL_HDR; c.alignment=LEFT if ci==1 else RIGHT
r+=1
for site,label in [("bny","609 BNY"),("passaic","610 Passaic")]:
    prod=sum(monthly(site,"produced"))
    wyd=sum(monthly(site,"waste"))/COST
    pct=(wyd/prod) if prod else 0
    vals=[label,round(prod),round(wyd),pct,WTARGET,pct-WTARGET]
    for ci,v in enumerate(vals,start=1):
        c=ss.cell(r,ci,v)
        if ci==1: c.font=F_LBL; c.alignment=LEFT
        elif ci in (4,5): c.number_format=PCT; c.alignment=RIGHT; c.font=F_LBL
        elif ci==6:
            c.number_format=PCT; c.alignment=RIGHT
            c.font=Font(name="Calibri",size=10,bold=True,color=(RED if (pct-WTARGET)>0 else "2E7D32"))
        else: c.number_format=NUM; c.alignment=RIGHT; c.font=F_LBL
    r+=1
ss.cell(r,1,"Passaic = entered waste incl. post-waste (current through %s). BNY = LIFT overprint proxy. $%.2f/yd."%(WASTE_LAST,COST)).font=F_NOTE
r+=2

# ---- HTI current panel ----
ss.cell(r,1,"Held-to-Invoice \u2014 current (printed, not yet invoiced) \u00b7 live snapshot %s"%AS_OF).font=F_LBLB; r+=1
hh=["Segment","Orders","Yards","Value $"]
for ci,h in enumerate(hh,start=1):
    c=ss.cell(r,ci,h); c.font=F_HDR; c.fill=FILL_HDR; c.alignment=LEFT if ci==1 else RIGHT
r+=1
seg_name={"609 BNY":"609 BNY","610 Passaic":"610 Passaic","612 Procurement":"612 Procurement"}
hti_by={}
for h in hti:
    s=h["segment"]; d=hti_by.setdefault(s,{"n":0,"y":0,"v":0})
    d["n"]+=1; d["y"]+=float(h["yds"]); d["v"]+=float(h["value"])
for s in ["609 BNY","610 Passaic","612 Procurement"]:
    d=hti_by.get(s,{"n":0,"y":0,"v":0})
    for ci,v in enumerate([s,d["n"],round(d["y"]),round(d["v"])],start=1):
        c=ss.cell(r,ci,v); c.alignment=LEFT if ci==1 else RIGHT; c.font=F_LBL
        if ci==3: c.number_format=NUM
        if ci==4: c.number_format=USD
    r+=1
r+=1
# aging
ss.cell(r,1,"Aging (company):").font=F_LBLB; r+=1
ah=["Age bucket","Orders","Value $"]
for ci,h in enumerate(ah,start=1):
    c=ss.cell(r,ci,h); c.font=F_HDR; c.fill=FILL_HDR; c.alignment=LEFT if ci==1 else RIGHT
r+=1
buckets=[("\u2264 7 days",0,7),("8-14 days",8,14),("15-30 days",15,30),(">30 days",31,10**9)]
for label,lo,hi in buckets:
    n=0; v=0
    for h in hti:
        a=int(h["age_d"])
        if lo<=a<=hi: n+=1; v+=float(h["value"])
    for ci,val in enumerate([label,n,round(v)],start=1):
        c=ss.cell(r,ci,val); c.alignment=LEFT if ci==1 else RIGHT; c.font=F_LBL
        if ci==3: c.number_format=USD
    r+=1
ss.cell(r,1,"Control: a healthy book clears in ~1 week; the >30-day tail is stale, uninvoiced clutter to work off.").font=F_NOTE

# widths
ss.column_dimensions["A"].width=26
for ci in range(2,NCOL+1):
    ss.column_dimensions[get_column_letter(ci)].width=11
ss.freeze_panes="B4"

# ---------- Credits Detail ----------
cd=wb.create_sheet("Credits Detail")
cd.sheet_view.showGridLines=False
cd.cell(1,1,"Credits Detail \u2014 FY%s"%meta.get("year_445")).font=F_TITLE
cd.cell(2,1,"Every credit/adjustment line, mapped to segment. Amount is negative for a credit.").font=F_SUB
chead=["Date","Segment","Customer","Order #","Item SKU","Qty \u0394","Amount $"]
for ci,h in enumerate(chead,start=1):
    c=cd.cell(3,ci,h); c.font=F_HDR; c.fill=FILL_HDR; c.alignment=LEFT if ci<6 else RIGHT
rr=4
for row in credits:
    vals=[row["dt"],row["segment"],row["customer"],row["ordno"],row["sku"],float(row["qty"]),float(row["amount"])]
    for ci,v in enumerate(vals,start=1):
        c=cd.cell(rr,ci,v); c.font=F_LBL
        c.alignment=LEFT if ci<6 else RIGHT
        if ci==6: c.number_format='#,##0.0;(#,##0.0)'
        if ci==7: c.number_format='#,##0.00;(#,##0.00)'
    rr+=1
for col,w in zip("ABCDEFG",[12,15,34,11,16,9,12]):
    cd.column_dimensions[col].width=w
cd.freeze_panes="A4"; cd.auto_filter.ref="A3:G%d"%(rr-1)

# ---------- HTI Detail ----------
hd=wb.create_sheet("HTI Detail")
hd.sheet_view.showGridLines=False
hd.cell(1,1,"Held-to-Invoice Detail \u2014 live snapshot %s"%AS_OF).font=F_TITLE
hd.cell(2,1,"Printed, not yet invoiced. Sorted oldest first. Age in days as of the snapshot date.").font=F_SUB
hhead=["Order #","Segment","Customer","Pattern","Printed","Age (d)","Yds","Value $"]
for ci,h in enumerate(hhead,start=1):
    c=hd.cell(3,ci,h); c.font=F_HDR; c.fill=FILL_HDR; c.alignment=LEFT if ci<6 else RIGHT
rr=4
for row in hti:
    age=int(row["age_d"])
    vals=[row["ordno"],row["segment"],row["customer"],row["pattern"],row["printed"],age,float(row["yds"]),float(row["value"])]
    for ci,v in enumerate(vals,start=1):
        c=hd.cell(rr,ci,v); c.font=F_LBL
        c.alignment=LEFT if ci<6 else RIGHT
        if ci==6 and age>30: c.font=Font(name="Calibri",size=10,color=RED)
        if ci==7: c.number_format=NUM
        if ci==8: c.number_format=USD
    rr+=1
for col,w in zip("ABCDEFGH",[11,15,34,26,12,8,8,12]):
    hd.column_dimensions[col].width=w
hd.freeze_panes="A4"; hd.auto_filter.ref="A3:H%d"%(rr-1)

# ---------- Waste Detail ----------
wd=wb.create_sheet("Waste Detail")
wd.sheet_view.showGridLines=False
wd.cell(1,1,"Waste Detail \u2014 Passaic weekly").font=F_TITLE
wd.cell(2,1,"Waste includes post-waste. Produced = fabric+grass+paper yards. $ at $%.2f/yd. Current through %s."%(COST,WASTE_LAST)).font=F_SUB
whead=["Week","445 Mo","Wk","Fabric yds","Fabric waste","Grass yds","Grass waste","Paper yds","Paper waste","Produced","Waste","Waste %"]
for ci,h in enumerate(whead,start=1):
    c=wd.cell(3,ci,h); c.font=F_HDR; c.fill=FILL_HDR; c.alignment=LEFT if ci<=2 else RIGHT
rr=4
for row in waste:
    produced=row["fab_y"]+row["grass_y"]+row["paper_y"]
    wtot=row["fab_w"]+row["grass_w"]+row["paper_w"]
    pct=(wtot/produced) if produced else 0
    vals=[row["week"],row["mo445"],row["wk"],row["fab_y"],row["fab_w"],row["grass_y"],row["grass_w"],
          row["paper_y"],row["paper_w"],produced,wtot,pct]
    for ci,v in enumerate(vals,start=1):
        c=wd.cell(rr,ci,v); c.font=F_LBL
        c.alignment=LEFT if ci<=2 else RIGHT
        if 4<=ci<=11: c.number_format=NUM
        if ci==12:
            c.number_format=PCT
            if pct>WTARGET: c.font=Font(name="Calibri",size=10,color=RED)
    rr+=1
for col,w in zip("ABCDEFGHIJKL",[12,8,5,11,12,11,12,11,12,11,9,9]):
    wd.column_dimensions[col].width=w
wd.freeze_panes="D4"; wd.auto_filter.ref="A3:L%d"%(rr-1)

os.makedirs(OUT, exist_ok=True)
path=os.path.join(OUT,"Paramount Segment Scorecard.xlsx")
wb.save(path)
print("saved:",path)
print("tabs:",wb.sheetnames)
print("credits lines:",len(credits),"| hti orders:",len(hti),"| waste weeks:",len(waste))
