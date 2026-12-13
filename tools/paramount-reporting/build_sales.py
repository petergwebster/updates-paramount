import json, csv, os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.protection import SheetProtection
from openpyxl.utils import get_column_letter

DATA = os.environ.get("DATA_DIR", ".")
OUT  = os.environ.get("OUT_DIR", ".")

# ---------- palette ----------
NAVY="1F3250"; SUB="3A4A63"; MGREY="E8ECF2"; QGREY="C9D4E3"; BRASS="B08D57"
GREEN="1E7A46"; RED="B23A3A"; TXT="2B384B"; MUTE="5A6B82"; RULE="B7C2D2"
USD='$#,##0;($#,##0);-'; NUM='#,##0;(#,##0);-'; PCT='0.0%;(0.0%);-'; USD2='$#,##0.00'
thinb=Side(style="thin",color=RULE)
AR="Arial"
MON=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]

def F(sz=9,b=False,it=False,c=TXT): return Font(name=AR,size=sz,bold=b,italic=it,color=c)
def fill(c): return PatternFill("solid",fgColor=c)

wb=Workbook()

# =======================================================================
# READ ME
# =======================================================================
ws=wb.active; ws.title="Read Me"; ws.sheet_view.showGridLines=False
ws.column_dimensions["A"].width=2; ws.column_dimensions["B"].width=104
def rm(r,txt,sz=10,b=False,it=False,c=TXT,h=16):
    cell=ws.cell(r,2,txt); cell.font=F(sz,b,it,c); cell.alignment=Alignment(wrap_text=True,vertical="top"); ws.row_dimensions[r].height=h
rm(2,"Paramount Sales",18,True,c=NAVY,h=26)
rm(3,"Clean, auto-current reporting — parallel-run copy of the team's sales pivots.",11,it=True,c=MUTE,h=18)
rm(5,"What this file is",11,True,c=NAVY)
rm(6,"A view-only, always-current rebuild of the sales tabs the team reads today. The numbers come straight from the live data spine (LIFT order ledger on the 445 calendar), so a refresh re-pulls everything — no manual Power Pivot refresh, no formulas to break.",10,h=44)
rm(8,"How to use the drill",11,True,c=NAVY)
rm(9,"Tabs with a time axis (WPI, Customer Monthly) use Excel's native grouping. Click the − / + buttons in the margins to roll weeks into months, months into quarters, quarters into the year. On WPI the weeks start collapsed — open a month to see its weeks.",10,h=44)
rm(11,"The tabs",11,True,c=NAVY)
for i,(t,d) in enumerate([
    ("WPI Weekly","Written · Produced · Invoiced by 445 week, rolling up to month / quarter / year."),
    ("Customer Monthly","Invoiced revenue by customer, grouped under customer type, months across (collapse to quarters)."),
    ("Best Sellers","Top patterns year-to-date by invoiced revenue, with yards and $/yd."),
    ("Year over Year","2024 vs 2025 vs 2026 by month, revenue and yards, with YoY growth."),
    ("Data","One row per invoiced order line — filter, sort, or build your own pivot here."),
]):
    rm(12+i,f"•  {t} — {d}",10,h=15)
    ws.cell(12+i,2).font=F(10)
rm(18,"Notes",11,True,c=NAVY)
rm(19,"•  December 2026 is a partial month (data through the latest refresh); partial months are marked with *.",9,c=MUTE,h=14)
rm(20,"•  Figures are invoiced unless a column says otherwise. 445 weeks begin Sunday.",9,c=MUTE,h=14)
rm(21,"•  This is the parallel-run copy. The live team workbook stays in place until the team blesses this one.",9,c=MUTE,h=14)
ws.sheet_properties.tabColor=NAVY

# =======================================================================
# helper: standard title band on a sheet
# =======================================================================
def title_band(ws,ncol,title,sub):
    last=get_column_letter(ncol)
    ws.merge_cells(f"A1:{last}1")
    c=ws["A1"]; c.value=title; c.font=F(13,True,c="FFFFFF"); c.fill=fill(NAVY)
    c.alignment=Alignment(horizontal="left",vertical="center",indent=1); ws.row_dimensions[1].height=26
    ws.merge_cells(f"A2:{last}2")
    c=ws["A2"]; c.value=sub; c.font=F(9,it=True,c=MUTE); c.alignment=Alignment(indent=1); ws.row_dimensions[2].height=15

# =======================================================================
# WPI WEEKLY (weekly drill, weeks collapsed)
# =======================================================================
rows=json.load(open(f"{DATA}/wpi_weekly.json"))
ws=wb.create_sheet("WPI Weekly"); ws.sheet_view.showGridLines=False
title_band(ws,5,"Written · Produced · Invoiced — Weekly (445, FY2026)",
           "Weeks start collapsed. Click + at left to open a month into its weeks; − to roll back up.")
HEAD=["445 Period","Written Income","Produced Yds","Invoiced Rev","Invoiced Yds"]
fmts=[None,USD,NUM,USD,NUM]
hr=3
for j,h in enumerate(HEAD,1):
    c=ws.cell(hr,j,h); c.font=F(9,True,c="FFFFFF"); c.fill=fill(SUB)
    c.alignment=Alignment(horizontal=("left" if j==1 else "right"),vertical="center",indent=1)
ws.row_dimensions[hr].height=20
KEYS=["wi","py","ir","iy"]
def wsum(items,k): return sum(x[k] for x in items)
def wrow(r,label,vals,level,kind,hidden=False):
    lc=ws.cell(r,1,label)
    if kind=="week": lc.font=F(9,c=SUB); lc.alignment=Alignment(indent=3); fl=None
    elif kind=="month": lc.font=F(9,True,c=NAVY); lc.alignment=Alignment(indent=2); fl=fill(MGREY)
    elif kind=="quarter": lc.font=F(10,True,c=NAVY); lc.alignment=Alignment(indent=1); fl=fill(QGREY)
    else: lc.font=F(10,True,c="FFFFFF"); lc.alignment=Alignment(indent=1); fl=fill(NAVY)
    if fl: lc.fill=fl
    lc.border=Border(bottom=thinb)
    for j,v in enumerate(vals,2):
        c=ws.cell(r,j,v); c.number_format=fmts[j-1]
        c.font=F(9,b=(kind!="week"),c=("FFFFFF" if kind=="year" else SUB))
        c.alignment=Alignment(horizontal="right",indent=1)
        if fl: c.fill=fl
        c.border=Border(bottom=thinb)
    ws.row_dimensions[r].outline_level=level
    if hidden: ws.row_dimensions[r].hidden=True
r=hr+1
QS=["Qtr1","Qtr2","Qtr3","Qtr4"]
for q in QS:
    qr=[x for x in rows if x["q"]==q]
    if not qr: continue
    for mlabel,mn in [(m,i+1) for i,m in enumerate(MON)]:
        mr=[x for x in qr if x["mn"]==mn]
        if not mr: continue
        for x in mr:
            wrow(r,f"Wk {x['wk']}  ({x['s']})",[x[k] for k in KEYS],2,"week",hidden=True); r+=1
        mtot=r; wrow(r,f"{mlabel} total",[wsum(mr,k) for k in KEYS],1,"month");
        ws.row_dimensions[r].collapsed=True; r+=1
    wrow(r,f"{q} total",[wsum(qr,k) for k in KEYS],0,"quarter"); r+=1
wrow(r,"FY2026 YTD",[wsum(rows,k) for k in KEYS],0,"year"); r+=1
ws.sheet_properties.outlinePr.summaryBelow=True
ws.column_dimensions["A"].width=22
for col in "BCDE": ws.column_dimensions[col].width=15
ws.freeze_panes="A4"

# =======================================================================
# CUSTOMER MONTHLY (customers under type; months -> quarters)
# =======================================================================
cust=json.load(open(f"{DATA}/sales_cust.json"))
ws=wb.create_sheet("Customer Monthly"); ws.sheet_view.showGridLines=False
# columns: A cust | Jan Feb Mar Q1 | Apr May Jun Q2 | Jul Aug Sep Q3 | Oct Nov Dec Q4 | FY
col_month={}  # month idx(0-11)-> excel col
col_q={}      # quarter 0-3 -> excel col
c=2
for qi in range(4):
    for mi in range(qi*3,qi*3+3):
        col_month[mi]=c; c+=1
    col_q[qi]=c; c+=1
FYCOL=c
NCOL=FYCOL
title_band(ws,NCOL,"Customer Monthly — Invoiced Revenue (FY2026)",
           "Customers grouped under type. Collapse months into quarter totals with the − buttons above the columns.")
hr=3
ws.cell(hr,1,"Customer").font=F(9,True,c="FFFFFF"); ws.cell(hr,1).fill=fill(SUB)
ws.cell(hr,1).alignment=Alignment(indent=1,vertical="center")
for mi in range(12):
    lbl=MON[mi]+("*" if mi==11 else "")
    cc=ws.cell(hr,col_month[mi],lbl); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(SUB); cc.alignment=Alignment(horizontal="right",indent=1)
for qi in range(4):
    cc=ws.cell(hr,col_q[qi],f"Q{qi+1}"); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(BRASS); cc.alignment=Alignment(horizontal="right",indent=1)
cc=ws.cell(hr,FYCOL,"FY YTD"); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(NAVY); cc.alignment=Alignment(horizontal="right",indent=1)
ws.row_dimensions[hr].height=20

def money_row(r,vals12,kind,label,indent=1):
    # label
    lc=ws.cell(r,1,label); lc.border=Border(bottom=thinb)
    if kind=="cust": lc.font=F(9,c=TXT); lc.alignment=Alignment(indent=3); fl=None
    elif kind=="type": lc.font=F(10,True,c=NAVY); lc.alignment=Alignment(indent=1); fl=fill(MGREY)
    else: lc.font=F(10,True,c="FFFFFF"); lc.alignment=Alignment(indent=1); fl=fill(NAVY)
    if fl: lc.fill=fl
    # months
    for mi in range(12):
        v=vals12[mi]
        cc=ws.cell(r,col_month[mi], v if v else None); cc.number_format=USD
        cc.font=F(9,b=(kind!="cust"),c=(("FFFFFF") if kind=="grand" else TXT)); cc.alignment=Alignment(horizontal="right",indent=1); cc.border=Border(bottom=thinb)
        if fl: cc.fill=fl
    # quarter sums
    for qi in range(4):
        qv=sum(vals12[qi*3:qi*3+3])
        cc=ws.cell(r,col_q[qi], qv if qv else None); cc.number_format=USD
        cc.font=F(9,True,c=(("FFFFFF") if kind=="grand" else NAVY)); cc.alignment=Alignment(horizontal="right",indent=1)
        cc.fill=fill(NAVY if kind=="grand" else QGREY); cc.border=Border(bottom=thinb)
    # FY
    fy=sum(vals12)
    cc=ws.cell(r,FYCOL, fy if fy else None); cc.number_format=USD
    cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(NAVY if kind=="grand" else BRASS); cc.alignment=Alignment(horizontal="right",indent=1); cc.border=Border(bottom=thinb)
    return r

r=hr+1
grand=[0.0]*12
for typ in ["Schumacher","3rd Party"]:
    members=[x for x in cust if x["t"]==typ]
    members.sort(key=lambda x:-x["tot"])
    trow=r; money_row(r,[0]*12,"type",typ); r+=1  # placeholder, fill after
    tvals=[0.0]*12
    first=r
    for m in members:
        money_row(r,m["v"],"cust",m["n"]); ws.row_dimensions[r].outline_level=1
        for i in range(12): tvals[i]+=m["v"][i]
        r+=1
    # rewrite the type band row with totals
    money_row(trow,tvals,"type",f"{typ} — total")
    for i in range(12): grand[i]+=tvals[i]
money_row(r,grand,"grand","ALL CUSTOMERS"); r+=1
# column groups: months under quarter (summary to the right)
ws.sheet_properties.outlinePr.summaryRight=True
ws.sheet_properties.outlinePr.summaryBelow=True
for qi in range(4):
    start=get_column_letter(col_month[qi*3]); end=get_column_letter(col_month[qi*3+2])
    ws.column_dimensions.group(start,end,outline_level=1,hidden=False)
ws.column_dimensions["A"].width=34
for mi in range(12): ws.column_dimensions[get_column_letter(col_month[mi])].width=11
for qi in range(4): ws.column_dimensions[get_column_letter(col_q[qi])].width=12
ws.column_dimensions[get_column_letter(FYCOL)].width=13
ws.freeze_panes="B4"
# footnote
fn=r+1; ws.cell(fn,1,"* December is a partial month (through latest refresh).").font=F(8,it=True,c=MUTE)

# =======================================================================
# BEST SELLERS
# =======================================================================
best=json.load(open(f"{DATA}/sales_best.json"))
ws=wb.create_sheet("Best Sellers"); ws.sheet_view.showGridLines=False
title_band(ws,6,"Best Sellers — Top Patterns (FY2026 YTD)","Ranked by invoiced revenue. $/yd blank where the pattern invoices as panels/sets rather than yardage.")
HEAD=["#","Pattern","Invoiced Rev","Yards","Orders","$ / Yd"]
hr=3
for j,h in enumerate(HEAD,1):
    c=ws.cell(hr,j,h); c.font=F(9,True,c="FFFFFF"); c.fill=fill(SUB)
    c.alignment=Alignment(horizontal=("left" if j in(1,2) else "right"),vertical="center",indent=1)
ws.row_dimensions[hr].height=20
r=hr+1
for i,b in enumerate(best,1):
    ws.cell(r,1,i).font=F(9,c=MUTE); ws.cell(r,1).alignment=Alignment(horizontal="center")
    ws.cell(r,2,b["p"]).font=F(9,c=TXT); ws.cell(r,2).alignment=Alignment(indent=1)
    ws.cell(r,3,b["rev"]).number_format=USD; ws.cell(r,3).font=F(9,c=TXT); ws.cell(r,3).alignment=Alignment(horizontal="right",indent=1)
    ws.cell(r,4, b["yd"] or None).number_format=NUM; ws.cell(r,4).font=F(9,c=TXT); ws.cell(r,4).alignment=Alignment(horizontal="right",indent=1)
    ws.cell(r,5,b["o"]).number_format=NUM; ws.cell(r,5).font=F(9,c=TXT); ws.cell(r,5).alignment=Alignment(horizontal="right",indent=1)
    ppy = (b["rev"]/b["yd"]) if b["yd"] else None
    ws.cell(r,6, ppy).number_format=USD2; ws.cell(r,6).font=F(9,c=MUTE); ws.cell(r,6).alignment=Alignment(horizontal="right",indent=1)
    for j in range(1,7): ws.cell(r,j).border=Border(bottom=thinb)
    r+=1
ws.column_dimensions["A"].width=5; ws.column_dimensions["B"].width=38
for col in "CDEF": ws.column_dimensions[col].width=13
ws.freeze_panes="A4"

# =======================================================================
# YEAR OVER YEAR
# =======================================================================
yoy=json.load(open(f"{DATA}/sales_yoy.json"))
ws=wb.create_sheet("Year over Year"); ws.sheet_view.showGridLines=False
title_band(ws,8,"Year over Year — Invoiced (2024 · 2025 · 2026)","Revenue and yards by month, with 2026-vs-2025 growth. December 2026 is partial (*).")
HEAD=["Month","2024 Rev","2025 Rev","2026 Rev","YoY %","2025 Yds","2026 Yds","Yds YoY %"]
hr=3
for j,h in enumerate(HEAD,1):
    c=ws.cell(hr,j,h); c.font=F(9,True,c="FFFFFF"); c.fill=fill(SUB)
    c.alignment=Alignment(horizontal=("left" if j==1 else "right"),vertical="center",indent=1)
ws.row_dimensions[hr].height=20
by={}
for row in yoy: by.setdefault(row["mo"],{})[row["yr"]]=row
r=hr+1
tot={2024:[0,0],2025:[0,0],2026:[0,0]}  # [rev,yd]
for mo in range(1,13):
    d=by[mo]; lbl=MON[mo-1]+("*" if mo==12 else "")
    r24=d.get(2024,{}).get("rev",0); r25=d.get(2025,{}).get("rev",0); r26=d.get(2026,{}).get("rev",0)
    y25=d.get(2025,{}).get("yd",0); y26=d.get(2026,{}).get("yd",0)
    tot[2024][0]+=r24; tot[2025][0]+=r25; tot[2026][0]+=r26; tot[2025][1]+=y25; tot[2026][1]+=y26
    vals=[lbl,r24,r25,r26,(r26/r25-1 if r25 else None),y25,y26,(y26/y25-1 if y25 else None)]
    ws.cell(r,1,lbl).font=F(9,c=TXT); ws.cell(r,1).alignment=Alignment(indent=1)
    for j,fmt in [(2,USD),(3,USD),(4,USD),(6,NUM),(7,NUM)]:
        ws.cell(r,j,vals[j-1]).number_format=fmt; ws.cell(r,j).font=F(9,c=TXT); ws.cell(r,j).alignment=Alignment(horizontal="right",indent=1)
    for j in (5,8):
        g=vals[j-1]; cc=ws.cell(r,j,g); cc.number_format=PCT; cc.alignment=Alignment(horizontal="right",indent=1)
        cc.font=F(9,b=True,c=(GREEN if (g or 0)>=0 else RED))
    for j in range(1,9): ws.cell(r,j).border=Border(bottom=thinb)
    r+=1
# FY total
g_rev=(tot[2026][0]/tot[2025][0]-1) if tot[2025][0] else None
g_yd=(tot[2026][1]/tot[2025][1]-1) if tot[2025][1] else None
vals=["FY YTD*",tot[2024][0],tot[2025][0],tot[2026][0],g_rev,tot[2025][1],tot[2026][1],g_yd]
for j in range(1,9):
    cc=ws.cell(r,j,vals[j-1]); cc.fill=fill(NAVY); cc.border=Border(bottom=thinb)
    if j==1: cc.font=F(10,True,c="FFFFFF"); cc.alignment=Alignment(indent=1)
    elif j in(5,8): cc.number_format=PCT; cc.font=F(9,True,c="FFFFFF"); cc.alignment=Alignment(horizontal="right",indent=1)
    else: cc.number_format=(USD if j in(2,3,4) else NUM); cc.font=F(9,True,c="FFFFFF"); cc.alignment=Alignment(horizontal="right",indent=1)
ws.column_dimensions["A"].width=12
for col in "BCDEFGH": ws.column_dimensions[col].width=13
ws.freeze_panes="A4"

# =======================================================================
# DATA (flat, pivot-ready)
# =======================================================================
ws=wb.create_sheet("Data"); ws.sheet_view.showGridLines=False
with open(f"{DATA}/sales_flat.csv",encoding="utf-8") as f:
    rdr=list(csv.reader(f,delimiter="|"))
hdr=rdr[0]; data=rdr[1:]
nice={"invoice_date":"Invoice Date","month_445":"445 Month","week_445":"445 Week","site":"Site",
      "customer_type":"Customer Type","customer_name":"Customer","product_type":"Product Type",
      "pattern":"Pattern","color":"Color","yards":"Yards","revenue":"Revenue"}
for j,h in enumerate(hdr,1):
    c=ws.cell(1,j,nice.get(h,h)); c.font=F(9,True,c="FFFFFF"); c.fill=fill(SUB); c.alignment=Alignment(horizontal="left",indent=1)
from datetime import date
for i,row in enumerate(data,2):
    for j,val in enumerate(row,1):
        h=hdr[j-1]
        if h in ("yards","revenue"):
            try: v=float(val)
            except: v=None
            cc=ws.cell(i,j,v); cc.number_format=(USD if h=="revenue" else NUM)
        elif h=="week_445":
            try: v=int(val)
            except: v=val
            cc=ws.cell(i,j,v)
        elif h=="invoice_date":
            try:
                y,m,d=val.split("-"); cc=ws.cell(i,j,date(int(y),int(m),int(d))); cc.number_format="yyyy-mm-dd"
            except: cc=ws.cell(i,j,val)
        else:
            cc=ws.cell(i,j,val)
        cc.font=F(9,c=TXT); cc.alignment=Alignment(horizontal=("right" if h in("yards","revenue","week_445") else "left"),indent=1)
last=get_column_letter(len(hdr))
ws.auto_filter.ref=f"A1:{last}{len(data)+1}"
ws.freeze_panes="A2"
widths=[12,9,8,8,13,30,12,26,16,10,12]
for j,w in enumerate(widths,1): ws.column_dimensions[get_column_letter(j)].width=w

# workbook structure lock only (keeps outline buttons working)
wb.security = type(wb.security)(workbookPassword=None, lockStructure=False)
out=f"{OUT}/Paramount Sales.xlsx"
wb.save(out)
print("saved:",out)
print("tabs:",wb.sheetnames)
print("data rows:",len(data))
