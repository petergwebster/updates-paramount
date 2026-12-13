import json, csv, os
from datetime import date
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

DATA=os.environ.get("DATA_DIR",".")
OUT=os.environ.get("OUT_DIR",".")
P=json.load(open(f"{DATA}/prod_data.json"))
C=json.load(open(f"{DATA}/cogs_data.json"))  # for labor
NAVY="1F3250"; SUB="3A4A63"; MGREY="E8ECF2"; QGREY="C9D4E3"; BRASS="B08D57"
TXT="2B384B"; MUTE="5A6B82"; RULE="B7C2D2"; PART="8A93A3"
USD='$#,##0;($#,##0);-'; NUM='#,##0;(#,##0);-'
AR="Arial"; MON=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
thinb=Side(style="thin",color=RULE)
def F(sz=9,b=False,it=False,c=TXT): return Font(name=AR,size=sz,bold=b,italic=it,color=c)
def fill(c): return PatternFill("solid",fgColor=c)
wb=Workbook()

# ---- Read Me ----
ws=wb.active; ws.title="Read Me"; ws.sheet_view.showGridLines=False
ws.column_dimensions["A"].width=2; ws.column_dimensions["B"].width=104
def rm(r,t,sz=10,b=False,it=False,c=TXT,h=16):
    cc=ws.cell(r,2,t); cc.font=F(sz,b,it,c); cc.alignment=Alignment(wrap_text=True,vertical="top"); ws.row_dimensions[r].height=h
rm(2,"Paramount Production",18,True,c=NAVY,h=26)
rm(3,"Yards produced, by plant and colour — parallel-run copy of the production pivots.",11,it=True,c=MUTE,h=18)
rm(5,"Read this first — produced yards is modelled",11,True,c="B23A3A")
rm(6,"LIFT has no “yards produced” field, so produced yards here = printed quantity × product yield. It's a sound estimate and tracks production well, but it is not a measured number. This is the definition we flagged to revisit — if the shop floor captures actual yards off the machine, we swap it in and every tab updates.",10,h=58)
rm(8,"The tabs",11,True,c=NAVY)
for i,(t,d) in enumerate([
    ("Produced Weekly","Company produced yards & orders by 445 week, rolling into month / quarter / year (weeks start collapsed)."),
    ("Yards by Plant","Produced yards by plant per month; BNY + Passaic = Plants, Procurement is resale throughput (shown separately)."),
    ("Produced by Color","Passaic produced yards by colour count, months across — the hand-screen workload mix."),
    ("Ground Produced","Passaic ground (substrate) yards prepared per month."),
    ("Labor by Plant","Actual monthly labour $ by plant. * = month with labour not yet posted. Variable-vs-fixed split still to be defined."),
    ("Data","One row per printed order — filter, sort, pivot."),
]):
    rm(9+i,f"•  {t} — {d}",10,h=15); ws.cell(9+i,2).font=F(10)
rm(16,"Notes",11,True,c=NAVY)
rm(17,"•  Produced is keyed to print date on the 445 calendar; invoiced (in the Sales file) is keyed to invoice date, so the two won't tie week to week — you make it, then bill it.",9,c=MUTE,h=28)
rm(18,"•  December is partial. 445 weeks begin Sunday.",9,c=MUTE,h=14)
ws.sheet_properties.tabColor=NAVY

def title_band(ws,ncol,title,sub):
    last=get_column_letter(ncol)
    ws.merge_cells(f"A1:{last}1"); c=ws["A1"]; c.value=title; c.font=F(13,True,c="FFFFFF"); c.fill=fill(NAVY)
    c.alignment=Alignment(horizontal="left",vertical="center",indent=1); ws.row_dimensions[1].height=26
    ws.merge_cells(f"A2:{last}2"); c=ws["A2"]; c.value=sub; c.font=F(9,it=True,c=MUTE); c.alignment=Alignment(indent=1); ws.row_dimensions[2].height=15

# ---- Produced Weekly (weekly drill, collapsed) ----
rows=P["weekly"]
ws=wb.create_sheet("Produced Weekly"); ws.sheet_view.showGridLines=False
title_band(ws,3,"Produced — Weekly (445, FY2026)","Weeks start collapsed. + opens a month into its weeks. Produced yards are modelled (print qty × yield).")
HEAD=["445 Period","Produced Yds","Produced Orders"]; fmts=[None,NUM,NUM]; hr=3
for j,h in enumerate(HEAD,1):
    c=ws.cell(hr,j,h); c.font=F(9,True,c="FFFFFF"); c.fill=fill(SUB)
    c.alignment=Alignment(horizontal=("left" if j==1 else "right"),vertical="center",indent=1)
ws.row_dimensions[hr].height=20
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
        c.font=F(9,b=(kind!="week"),c=("FFFFFF" if kind=="year" else SUB)); c.alignment=Alignment(horizontal="right",indent=1)
        if fl: c.fill=fl
        c.border=Border(bottom=thinb)
    ws.row_dimensions[r].outline_level=level
    if hidden: ws.row_dimensions[r].hidden=True
r=hr+1
for q in ["Qtr1","Qtr2","Qtr3","Qtr4"]:
    qr=[x for x in rows if x["ql"]==q]
    for mn in sorted(set(x["mn"] for x in qr)):
        mr=[x for x in qr if x["mn"]==mn]
        for x in mr: wrow(r,f"Wk {x['wk']}  ({x['s']})",[x["yd"],x["o"]],2,"week",hidden=True); r+=1
        wrow(r,f"{MON[mn-1]} total",[wsum(mr,'yd'),wsum(mr,'o')],1,"month"); ws.row_dimensions[r].collapsed=True; r+=1
    wrow(r,f"{q} total",[wsum(qr,'yd'),wsum(qr,'o')],0,"quarter"); r+=1
wrow(r,"FY2026 YTD",[wsum(rows,'yd'),wsum(rows,'o')],0,"year"); r+=1
ws.sheet_properties.outlinePr.summaryBelow=True
ws.column_dimensions["A"].width=22
for col in "BC": ws.column_dimensions[col].width=16
ws.freeze_panes="A4"

# ---- generic months-across ----
def col_scheme():
    cm={}; cq={}; c=2
    for qi in range(4):
        for mi in range(qi*3,qi*3+3): cm[mi]=c; c+=1
        cq[qi]=c; c+=1
    return cm,cq,c
def months_across(sheet,title,sub,label_hdr,rows,fmt=NUM,partial=None):
    # rows: list of dict {label, kind(detail/sub/total), vals(12)}
    ws=wb.create_sheet(sheet); ws.sheet_view.showGridLines=False
    cm,cq,FY=col_scheme(); title_band(ws,FY,title,sub)
    hr=3; ws.cell(hr,1,label_hdr).font=F(9,True,c="FFFFFF"); ws.cell(hr,1).fill=fill(SUB); ws.cell(hr,1).alignment=Alignment(indent=1)
    for mi in range(12):
        lbl=MON[mi]+("*" if (partial and not partial.get(mi+1)) else "")
        cc=ws.cell(hr,cm[mi],lbl); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(SUB); cc.alignment=Alignment(horizontal="right",indent=1)
    for qi in range(4):
        cc=ws.cell(hr,cq[qi],f"Q{qi+1}"); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(BRASS); cc.alignment=Alignment(horizontal="right",indent=1)
    cc=ws.cell(hr,FY,"FY YTD"); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(NAVY); cc.alignment=Alignment(horizontal="right",indent=1)
    ws.row_dimensions[hr].height=20
    r=hr+1
    for row in rows:
        kind=row["kind"]; vals=row["vals"]
        lc=ws.cell(r,1,row["label"]); lc.border=Border(bottom=thinb)
        if kind=="detail": lc.font=F(9,c=TXT); lc.alignment=Alignment(indent=3); fl=None
        elif kind=="sub": lc.font=F(9,True,c=NAVY); lc.alignment=Alignment(indent=1); fl=fill(MGREY)
        else: lc.font=F(10,True,c="FFFFFF"); lc.alignment=Alignment(indent=1); fl=fill(NAVY)
        if fl: lc.fill=fl
        for mi in range(12):
            v=vals[mi]; part=(partial and not partial.get(mi+1))
            cc=ws.cell(r,cm[mi], v if v else None); cc.number_format=fmt; cc.border=Border(bottom=thinb)
            cc.font=F(9,b=(kind!="detail"),it=bool(part),c=(PART if part else ("FFFFFF" if kind=="total" else (NAVY if kind=="sub" else TXT))))
            cc.alignment=Alignment(horizontal="right",indent=1)
            if fl: cc.fill=fl
        for qi in range(4):
            qv=sum((vals[qi*3+k] or 0) for k in range(3))
            cc=ws.cell(r,cq[qi], qv if qv else None); cc.number_format=fmt; cc.border=Border(bottom=thinb)
            cc.font=F(9,True,c=("FFFFFF" if kind=="total" else NAVY)); cc.alignment=Alignment(horizontal="right",indent=1)
            cc.fill=fill(NAVY if kind=="total" else QGREY)
        fyv=sum((v or 0) for v in vals)
        cc=ws.cell(r,FY, fyv if fyv else None); cc.number_format=fmt; cc.border=Border(bottom=thinb)
        cc.font=F(9,True,c="FFFFFF"); cc.alignment=Alignment(horizontal="right",indent=1); cc.fill=fill(NAVY if kind=="total" else BRASS)
        r+=1
    ws.sheet_properties.outlinePr.summaryRight=True
    for qi in range(4):
        ws.column_dimensions.group(get_column_letter(cm[qi*3]),get_column_letter(cm[qi*3+2]),outline_level=1,hidden=False)
    ws.column_dimensions["A"].width=20
    for mi in range(12): ws.column_dimensions[get_column_letter(cm[mi])].width=10
    for qi in range(4): ws.column_dimensions[get_column_letter(cq[qi])].width=11
    ws.column_dimensions[get_column_letter(FY)].width=12
    ws.freeze_panes="B4"
    return ws,r

# Yards by Plant
def plant_series(site):
    v=[0]*12
    for d in P["byplant"]:
        if d["site"]==site: v[d["mn"]-1]=d["yd"]
    return v
bny=plant_series("bny"); pas=plant_series("passaic"); proc=plant_series("procurement")
plants=[ (bny[i]+pas[i]) for i in range(12)]
total=[ (bny[i]+pas[i]+proc[i]) for i in range(12)]
rows=[
 {"label":"BNY (Digital)","kind":"detail","vals":bny},
 {"label":"Passaic (Screen)","kind":"detail","vals":pas},
 {"label":"Plants — produced","kind":"sub","vals":plants},
 {"label":"Procurement (resale)","kind":"detail","vals":proc},
 {"label":"TOTAL throughput","kind":"total","vals":total},
]
months_across("Yards by Plant","Yards by Plant — Produced (FY2026)",
  "Produced yards by month (print qty × yield). Procurement is resale throughput, not plant production.","Plant",rows,fmt=NUM)

# Produced by Color
rows=[]
allv=[0]*12
for d in P["color"]:
    rows.append({"label":f"{d['cc']}-color","kind":"detail","vals":d["v"]})
    for i in range(12): allv[i]+=(d["v"][i] or 0)
rows.append({"label":"ALL (Passaic)","kind":"total","vals":allv})
months_across("Produced by Color","Produced by Colour Count — Passaic (FY2026)",
  "Hand-screen produced yards by number of colours. The workload mix that drives screens, ink and labour.","Colours",rows,fmt=NUM)

# Ground Produced (single series, months across)
gv=[0]*12
for d in P["ground"]: gv[d["mn"]-1]=d["gy"]
rows=[{"label":"Passaic ground yds","kind":"sub","vals":gv}]
months_across("Ground Produced","Ground (Substrate) Produced — Passaic (FY2026)",
  "Ground/substrate yards prepared per month ahead of screen printing.","Series",rows,fmt=NUM)

# Labor by Plant (actual $, partial-flagged)
labor_comp={m:(True if m>=3 else False) for m in range(1,13)}  # labor posts Mar onward; Dec partial
labor_comp[12]=False
bny_lab=[0]*12; pas_lab=[0]*12
for d in C["bysite"]:
    arr=bny_lab if d["site"]=="bny" else pas_lab
    arr[d["mo"]-1]=d["lab"] if d["lab"] else 0
tot_lab=[bny_lab[i]+pas_lab[i] for i in range(12)]
rows=[
 {"label":"BNY (Digital)","kind":"detail","vals":bny_lab},
 {"label":"Passaic (Screen)","kind":"detail","vals":pas_lab},
 {"label":"TOTAL labour","kind":"total","vals":tot_lab},
]
ws_lab,_=months_across("Labor by Plant","Labour by Plant — Actual $ (FY2026)",
  "Actual monthly labour cost by plant (payroll). * = month not yet posted. Variable-vs-fixed split pending a definition.","Plant",rows,fmt=USD,partial=labor_comp)

# ---- Data (flat produced) ----
ws=wb.create_sheet("Data"); ws.sheet_view.showGridLines=False
rdr=list(csv.reader(open(f"{DATA}/prod_flat.csv",encoding="utf-8"),delimiter="|"))
hdr=rdr[0]; data=rdr[1:]
nice={"printed_date":"Printed Date","month_445":"445 Month","week_445":"445 Week","site":"Site","customer_type":"Customer Type",
 "product_type":"Product Type","pattern":"Pattern","colors":"Colours","qty_printed":"Qty Printed","produced_yards":"Produced Yds","ground_yards":"Ground Yds"}
for j,h in enumerate(hdr,1):
    cc=ws.cell(1,j,nice.get(h,h)); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(SUB); cc.alignment=Alignment(horizontal="left",indent=1)
numcols={"qty_printed","produced_yards","ground_yards","week_445","colors"}
for i,row in enumerate(data,2):
    for j,val in enumerate(row,1):
        h=hdr[j-1]
        if h in ("qty_printed","produced_yards","ground_yards"):
            try: v=float(val)
            except: v=None
            cc=ws.cell(i,j,v); cc.number_format=NUM
        elif h in ("week_445","colors"):
            try: v=int(val)
            except: v=(val or None)
            cc=ws.cell(i,j,v)
        elif h=="printed_date":
            try: y,m,d=val.split("-"); cc=ws.cell(i,j,date(int(y),int(m),int(d))); cc.number_format="yyyy-mm-dd"
            except: cc=ws.cell(i,j,val)
        else: cc=ws.cell(i,j,val)
        cc.font=F(9,c=TXT); cc.alignment=Alignment(horizontal=("right" if h in numcols else "left"),indent=1)
last=get_column_letter(len(hdr)); ws.auto_filter.ref=f"A1:{last}{len(data)+1}"; ws.freeze_panes="A2"
widths=[12,9,8,13,13,12,26,8,11,12,11]
for j,w in enumerate(widths,1):
    if j<=len(hdr): ws.column_dimensions[get_column_letter(j)].width=w

out=f"{OUT}/Paramount Production.xlsx"; wb.save(out)
print("saved:",out); print("tabs:",wb.sheetnames); print("data rows:",len(data))
