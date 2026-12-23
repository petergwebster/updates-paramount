#!/usr/bin/env python3
"""
build_yearend.py  ->  2026 Year End Close.xlsx   (for Jen / finance)

A tab for each of the 15 items on Jen's year-end pull list, from live Supabase
data. Yardage/sales items carry a Jan-Dec tie-out; inventory, HTI and
procurement carry their listings. Values-only, regenerated each refresh — once
wired into the hourly pipeline it self-refreshes in ShareFile, so the year-end
numbers are just the latest version. Test company excluded upstream.
"""
import os, json
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

DATA=os.environ.get("DATA_DIR","."); OUT=os.environ.get("OUT_DIR",".")
def load(n):
    with open(os.path.join(DATA,n)) as f: return json.load(f)
S=load("yearend_summary.json"); proc=load("yearend_procurement.json")
onh=load("yearend_onhand.json"); hti=load("yearend_hti.json")
meta=load("yearend_meta.json"); M=load("yearend_monthly.json")
AS_OF=meta["as_of"]; YR=meta["year"]; GRATE=float(meta["ground_cost_per_yd"])
MON=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]

def inv_series(site,ct,key): return M["inv"].get(f"{site}|{ct}",{}).get(key,[0]*12)
def prod_series(site): return M["prod"].get(site,[0]*12)

NAVY="1F3A5F"; GREY="7A8A99"; AMBER="9C6500"; AMBERF="FFF4CE"
F_T=Font(name="Calibri",size=14,bold=True,color=NAVY)
F_S=Font(name="Calibri",size=9,italic=True,color=GREY)
F_H=Font(name="Calibri",size=10,bold=True,color="FFFFFF")
F=Font(name="Calibri",size=10); FB=Font(name="Calibri",size=10,bold=True)
F_TOT=Font(name="Calibri",size=11,bold=True,color=NAVY)
F_N=Font(name="Calibri",size=8.5,italic=True,color=GREY)
F_FL=Font(name="Calibri",size=11,bold=True,color=AMBER)
HF=PatternFill("solid",fgColor=NAVY); FLF=PatternFill("solid",fgColor=AMBERF)
R=Alignment("right"); L=Alignment("left")
USD='$#,##0'; USD2='$#,##0.00'; NUM='#,##0'

wb=openpyxl.Workbook()

def hdr_row(ws,row,labels,rightfrom=1):
    for ci,h in enumerate(labels,1):
        c=ws.cell(row,ci,h); c.font=F_H; c.fill=HF; c.alignment=L if ci<rightfrom else R

def title(ws,t,sub):
    ws.sheet_view.showGridLines=False
    ws.cell(1,1,t).font=F_T; ws.cell(2,1,sub).font=F_S

def monthly_tab(name, heading, unit, series, note=None):
    ws=wb.create_sheet(name); title(ws,heading,f"Monthly tie-out, FY{YR} (as of {AS_OF}).")
    hdr_row(ws,4,["Month", unit]);
    fmt=USD if unit.endswith("$") else NUM
    tot=0
    for i,m in enumerate(MON):
        ws.cell(5+i,1,m).font=F; ws.cell(5+i,1).alignment=L
        c=ws.cell(5+i,2,round(series[i])); c.number_format=fmt; c.alignment=R; c.font=F; tot+=series[i]
    tr=5+len(MON)
    ws.cell(tr,1,"FY Total").font=F_TOT
    c=ws.cell(tr,2,round(tot)); c.number_format=fmt; c.alignment=R; c.font=F_TOT
    ws.column_dimensions["A"].width=14; ws.column_dimensions["B"].width=18
    if note: ws.cell(tr+2,1,note).font=F_N
    return tot

def ground_tab(name, heading, site, ct, note):
    ws=wb.create_sheet(name); title(ws,heading,f"Ground yards x ${GRATE:.2f}/yd (blended rate) — confirm basis. FY{YR} (as of {AS_OF}).")
    hdr_row(ws,4,["Month","Ground Yds","Ground Cost $"])
    gy=inv_series(site,ct,"ground"); ty=tc=0
    for i,m in enumerate(MON):
        ws.cell(5+i,1,m).font=F; ws.cell(5+i,1).alignment=L
        c1=ws.cell(5+i,2,round(gy[i])); c1.number_format=NUM; c1.alignment=R; c1.font=F
        c2=ws.cell(5+i,3,round(gy[i]*GRATE)); c2.number_format=USD; c2.alignment=R; c2.font=F
        ty+=gy[i]; tc+=gy[i]*GRATE
    tr=5+len(MON)
    ws.cell(tr,1,"FY Total").font=F_TOT
    c1=ws.cell(tr,2,round(ty)); c1.number_format=NUM; c1.alignment=R; c1.font=F_TOT
    c2=ws.cell(tr,3,round(tc)); c2.number_format=USD; c2.alignment=R; c2.font=F_TOT
    for col,w in zip("ABC",[14,14,16]): ws.column_dimensions[col].width=w
    ws.cell(tr+2,1,note).font=F_N
    return round(tc)

def listing_tab(name, heading, sub, headers, rows, fmts, rightfrom):
    ws=wb.create_sheet(name); title(ws,heading,sub)
    hdr_row(ws,4,headers,rightfrom); rr=5
    for row in rows:
        for ci,v in enumerate(row,1):
            c=ws.cell(rr,ci,v); c.font=F; c.alignment=L if ci<rightfrom else R
            if fmts.get(ci): c.number_format=fmts[ci]
        rr+=1
    ws.auto_filter.ref=f"A4:{openpyxl.utils.get_column_letter(len(headers))}{rr-1}"
    ws.freeze_panes="A5"
    return ws, rr

def note_tab(name, heading, lines):
    ws=wb.create_sheet(name); title(ws,heading,f"As of {AS_OF}.")
    for i,(t,fl) in enumerate(lines):
        c=ws.cell(4+i,1,t); c.font=(F_FL if fl else F)
        if fl: c.fill=FLF
    ws.column_dimensions["A"].width=100

results={}  # item# -> headline for cover

# onhand site tagging
sitemap={l["location"]:l["site"] for l in S["onhand_by_loc"]}
def onh_rows(sites):
    out=[]
    for it in onh:
        if sitemap.get(it["location_name"],"Other") in sites:
            out.append([it["location_name"],it["item_number"],it["mcat"],it["msub"],it["stype"],
                        float(it["qty"]),float(it["unit_cost"]),float(it["value"]),it["vendor"],it["status"]])
    return out
OH_HDR=["Location","Item #","Material Cat","Sub-Cat","Storage","Qty","Unit Cost","Value $","Vendor","Status"]
OH_FMT={6:NUM,7:USD2,8:USD}
shared_note=("Shared warehouses not included here — Global $%s, Contract $%s, Procurement $%s — confirm how they split BNY/Para."
             % (f"{next(l['value'] for l in S['onhand_by_loc'] if l['location'].startswith('Global')):,}",
                f"{next(l['value'] for l in S['onhand_by_loc'] if l['location'].startswith('Contract')):,}",
                f"{next((l['value'] for l in S['onhand_by_loc'] if l['location'].startswith('Procurement')),0):,}"))

# 01 BNY inventory
r=onh_rows({"BNY"}); ws,rr=listing_tab("01 BNY Inv on Hand", "BNY Inventory on Hand",
    f"BNY warehouses, as of {AS_OF}. With cycle-count adjustments as fed from LIFT.", OH_HDR, r, OH_FMT, 6)
bny_val=sum(x[7] for x in r); ws.cell(rr+1,1,f"Total value: ${bny_val:,.0f}   ({len(r):,} items)").font=F_TOT
ws.cell(rr+2,1,shared_note).font=F_N; results[1]=bny_val
for col,w in zip("ABCDEFGHIJ",[26,14,16,16,10,9,11,13,22,10]): ws.column_dimensions[col].width=w

# 02 Para inventory
r=onh_rows({"Para"}); ws,rr=listing_tab("02 Para Inv on Hand", "Paramount Inventory on Hand",
    f"Paramount Available warehouse, as of {AS_OF}. With cycle-count adjustments as fed.", OH_HDR, r, OH_FMT, 6)
para_val=sum(x[7] for x in r); ws.cell(rr+1,1,f"Total value: ${para_val:,.0f}   ({len(r):,} items)").font=F_TOT
ws.cell(rr+2,1,shared_note).font=F_N; results[2]=para_val
for col,w in zip("ABCDEFGHIJ",[26,14,16,16,10,9,11,13,22,10]): ws.column_dimensions[col].width=w

# 03 transfer
note_tab("03 Haruki Sisal Transfer","Haruki Sisal Ivory (5004716) — Transfer Para -> BNY",
 [("Purpose: reclass the inventory cost of Haruki Sisal Ivory (SKU 5004716) from BNY to Paramount.",False),
  ("",False),
  ("This transfer/movement detail is NOT in the data feed we mirror — there is no transfers table.",True),
  ("It needs a manual pull from LIFT (inventory movement history for SKU 5004716), which we can add",False),
  ("once the LIFT connector is back up. Tell us the period and we'll chase the movement records.",False)])
results[3]=None

# 04 / 05 HTI
def hti_tab(name, heading, seg, key):
    rows=[[o["ordno"],o["customer"],o["pattern"],o["printed"],int(o["age_d"]),float(o["yds"]),float(o["value"])]
          for o in hti if o["segment"]==seg]
    ws,rr=listing_tab(name, heading, f"Printed, not yet invoiced, as of {AS_OF}. Value = written value (confirm if COGS cost wanted).",
        ["Order #","Customer","Pattern","Printed","Age (d)","Yds","Value $"], rows, {6:NUM,7:USD}, 5)
    ty=sum(x[5] for x in rows); tv=sum(x[6] for x in rows)
    ws.cell(rr+1,1,f"Total: {ty:,.0f} yds  /  ${tv:,.0f}   ({len(rows)} orders)").font=F_TOT
    for col,w in zip("ABCDEFG",[11,30,26,12,8,9,13]): ws.column_dimensions[col].width=w
    results[key]=(ty,tv)
hti_tab("04 BNY Held to Invoice","BNY — Yards & Cost Held to Invoice","609 BNY",4)
hti_tab("05 Para Held to Invoice","Paramount — Yards & Cost Held to Invoice","610 Passaic",5)

# 06 / 10 produced
results[6]=monthly_tab("06 BNY Yards Produced","BNY — Total Yards Produced","Yards", prod_series("bny"),
    note="Printed qty x yield.")
results[10]=monthly_tab("10 Para Yards Produced","Paramount — Total Yards Produced (not color)","Yards", prod_series("passaic"),
    note="Printed qty x yield. Plain yards, not color-multiplied.")

# 07 BNY 3rd party ground cost (no BNY ground yds in feed)
note_tab("07 BNY 3P Ground Cost","BNY — 3rd Party Ground Cost Invoiced",
 [("BNY has no ground yards in the data feed (digital grounds aren't tracked in the ground field).",True),
  ("",False),
  ("This needs the ground cost figure from LIFT. Once the LIFT connector is back, we'll pull BNY",False),
  ("3rd-party ground cost directly. For now there is nothing in the mirror to compute it from.",False)])
results[7]=None

# 08 / 09 BNY invoiced yards
results[8]=monthly_tab("08 BNY 3P Yds Invoiced","BNY — 3rd Party Yards Invoiced","Yards",
    inv_series("bny","3rd Party","yds"))
results[9]=monthly_tab("09 BNY ICo Yds Invoiced","BNY — Intercompany Yards Invoiced","Yards",
    inv_series("bny","Schumacher","yds"), note="customer_type = Schumacher (intercompany).")

# 11 Para 3rd party ground cost
results[11]=ground_tab("11 Para 3P Ground Cost","Paramount — 3rd Party Ground Cost Invoiced","passaic","3rd Party",
    "Estimate at blended all-grounds rate; confirm whether you want per-SKU ground cost from LIFT.")

# 12 / 13 Para color yards
results[12]=monthly_tab("12 Para 3P Color Yds","Paramount — 3rd Party Color Yards Invoiced","Color Yds",
    inv_series("passaic","3rd Party","color"), note="Color yards = yards x number of colors.")
results[13]=monthly_tab("13 Para ICo Color Yds","Paramount — Intercompany Color Yards Invoiced","Color Yds",
    inv_series("passaic","Schumacher","color"), note="Color yards = yards x colors. customer_type = Schumacher.")

# 14 Procurement sales (monthly + listing)
ws=wb.create_sheet("14 Procurement Sales"); title(ws,"Procurement — Total Sales (invoiced)",
    f"Monthly summary then full invoice listing. FY{YR} (as of {AS_OF}).")
hdr_row(ws,4,["Month","Revenue $"]); rev=inv_series("procurement","Schumacher","rev"); tot=0
for i,m in enumerate(MON):
    ws.cell(5+i,1,m).font=F; ws.cell(5+i,1).alignment=L
    c=ws.cell(5+i,2,round(rev[i])); c.number_format=USD; c.alignment=R; c.font=F; tot+=rev[i]
ws.cell(17,1,"FY Total").font=F_TOT; c=ws.cell(17,2,round(tot)); c.number_format=USD; c.alignment=R; c.font=F_TOT
ws.column_dimensions["A"].width=14; ws.column_dimensions["B"].width=16
# listing below
lr=20; ws.cell(lr-1,1,"Invoice listing").font=FB
hdr_row(ws,lr,["Invoice Date","Order #","Customer","Pattern","Item SKU","Yards","Revenue $","Ground Yds"],6)
rr=lr+1
for o in proc:
    for ci,v in enumerate([o["invoice_date"],o["order_number"],o["customer_name"],o["pattern"],o["item_sku"],
                           float(o["yds"]),float(o["revenue"]),float(o["ground_yds"])],1):
        c=ws.cell(rr,ci,v); c.font=F; c.alignment=L if ci<6 else R
        if ci==6: c.number_format=NUM
        if ci==7: c.number_format=USD2
        if ci==8: c.number_format=NUM
    rr+=1
ws.auto_filter.ref=f"A{lr}:H{rr-1}"
for col,w in zip("ABCDEFGH",[13,11,30,24,16,9,13,10]): ws.column_dimensions[col].width=w
results[14]=round(tot)

# 15 Procurement ground cost
results[15]=ground_tab("15 Procurement Ground Cost","Procurement — Ground Cost Invoiced","procurement","Schumacher",
    "Procurement is resale; ground yards are near zero in the feed. Confirm the intended ground-cost basis.")

# ---------- Cover (move to front) ----------
cov=wb.create_sheet("Cover",0); title(cov,"2026 Year End Close",
    f"Paramount year-end pull — all figures from live data, as of {AS_OF}. One tab per item. Refreshable.")
hdr_row(cov,4,["#","Item","Value","Tab / status"],2)
cov_items=[
 (1,"Final BNY Inventory on Hand",results[1],"$","01 BNY Inv on Hand"),
 (2,"Final Paramount Inventory on Hand",results[2],"$","02 Para Inv on Hand"),
 (3,"Transfer — Haruki Sisal Ivory (5004716)",None,"","03 — needs LIFT/manual"),
 (4,"BNY — Yards & Cost Held to Invoice",results[4][1],"$","04 (also "+f"{results[4][0]:,.0f} yds)"),
 (5,"Paramount — Yards & Cost Held to Invoice",results[5][1],"$","05 (also "+f"{results[5][0]:,.0f} yds)"),
 (6,"BNY — Total Yards Produced",results[6],"yds","06 BNY Yards Produced"),
 (7,"BNY — 3rd Party Ground Cost Invoiced",None,"","07 — needs LIFT"),
 (8,"BNY — 3rd Party Yards Invoiced",results[8],"yds","08 BNY 3P Yds Invoiced"),
 (9,"BNY — Intercompany Yards Invoiced",results[9],"yds","09 BNY ICo Yds Invoiced"),
 (10,"Paramount — Total Yards Produced (not color)",results[10],"yds","10 Para Yards Produced"),
 (11,"Paramount — 3rd Party Ground Cost Invoiced",results[11],"$","11 (est @ blended rate)"),
 (12,"Paramount — 3rd Party Color Yards Invoiced",results[12],"yds","12 Para 3P Color Yds"),
 (13,"Paramount — Intercompany Color Yards Invoiced",results[13],"yds","13 Para ICo Color Yds"),
 (14,"Procurement — Total Sales (invoiced)",results[14],"$","14 Procurement Sales"),
 (15,"Procurement — Ground Cost Invoiced",results[15],"$","15 (est @ blended rate)"),
]
rr=5
for n,item,val,unit,tab in cov_items:
    cov.cell(rr,1,n).font=F
    cov.cell(rr,2,item).font=F; cov.cell(rr,2).alignment=L
    c=cov.cell(rr,3)
    if val is None: c.value="—"; c.font=F_FL; c.alignment=R; cov.cell(rr,1).fill=FLF; cov.cell(rr,2).fill=FLF; cov.cell(rr,3).fill=FLF; cov.cell(rr,4).fill=FLF
    else: c.value=val; c.number_format=(USD if unit=="$" else NUM); c.alignment=R; c.font=F
    cov.cell(rr,4,tab).font=F_N; cov.cell(rr,4).alignment=L
    rr+=1
cov.cell(rr+1,1,"Open items (amber): #3 transfer and #7 BNY ground cost need LIFT; ground costs #11/#15 are estimates at the blended $%.2f/yd rate; HTI value = written value." % GRATE).font=F_N
cov.cell(rr+2,1,"Refreshable: once wired into the hourly pipeline this updates itself in ShareFile — at year-end just open the latest version.").font=F_N
for col,w in zip("ABCD",[4,46,16,30]): cov.column_dimensions[col].width=w

if "Sheet" in wb.sheetnames: del wb["Sheet"]
order=["Cover","01 BNY Inv on Hand","02 Para Inv on Hand","03 Haruki Sisal Transfer",
 "04 BNY Held to Invoice","05 Para Held to Invoice","06 BNY Yards Produced","07 BNY 3P Ground Cost",
 "08 BNY 3P Yds Invoiced","09 BNY ICo Yds Invoiced","10 Para Yards Produced","11 Para 3P Ground Cost",
 "12 Para 3P Color Yds","13 Para ICo Color Yds","14 Procurement Sales","15 Procurement Ground Cost"]
wb._sheets.sort(key=lambda s: order.index(s.title) if s.title in order else 99)

os.makedirs(OUT,exist_ok=True)
path=os.path.join(OUT,"2026 Year End Close.xlsx")
wb.save(path)
print("saved:",path); print("tabs:",wb.sheetnames)
