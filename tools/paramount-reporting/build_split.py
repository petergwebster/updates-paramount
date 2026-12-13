import json, csv, os
from datetime import date
from collections import defaultdict
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

DATA=os.environ.get("DATA_DIR",".")
OUT=os.environ.get("OUT_DIR",".")
D=json.load(open(f"{DATA}/cogs_data.json"))
META=json.load(open(f"{DATA}/meta.json"))
QLABEL=META.get("complete_label","complete quarter")
NAVY="1F3250"; SUB="3A4A63"; MGREY="E8ECF2"; QGREY="C9D4E3"; BRASS="B08D57"
GREEN="1E7A46"; AMBER="9A6A00"; RED="B23A3A"; TXT="2B384B"; MUTE="5A6B82"; RULE="B7C2D2"; PART="8A93A3"
USD='$#,##0;($#,##0);-'; NUM='#,##0;(#,##0);-'; PCT='0.0%;(0.0%);-'; USD2='$#,##0.00'
AR="Arial"; MON=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
thinb=Side(style="thin",color=RULE)
def F(sz=9,b=False,it=False,c=TXT): return Font(name=AR,size=sz,bold=b,italic=it,color=c)
def fill(c): return PatternFill("solid",fgColor=c)
def gmcolor(p):
    if p is None: return TXT
    if p>=0.40: return GREEN
    if p>=0.20: return AMBER
    return RED

def title_band(ws,ncol,title,sub):
    last=get_column_letter(ncol)
    ws.merge_cells(f"A1:{last}1"); c=ws["A1"]; c.value=title; c.font=F(13,True,c="FFFFFF"); c.fill=fill(NAVY)
    c.alignment=Alignment(horizontal="left",vertical="center",indent=1); ws.row_dimensions[1].height=26
    ws.merge_cells(f"A2:{last}2"); c=ws["A2"]; c.value=sub; c.font=F(9,it=True,c=MUTE); c.alignment=Alignment(indent=1); ws.row_dimensions[2].height=15

def readme(wb,title,subtitle,blocks):
    ws=wb.active; ws.title="Read Me"; ws.sheet_view.showGridLines=False
    ws.column_dimensions["A"].width=2; ws.column_dimensions["B"].width=104
    r=[2]
    def rm(t,sz=10,b=False,it=False,c=TXT,h=16):
        cc=ws.cell(r[0],2,t); cc.font=F(sz,b,it,c); cc.alignment=Alignment(wrap_text=True,vertical="top"); ws.row_dimensions[r[0]].height=h; r[0]+=1
    rm(title,18,True,c=NAVY,h=26); rm(subtitle,11,it=True,c=MUTE,h=18); r[0]+=1
    for blk in blocks:
        kind=blk[0]
        if kind=="h": rm(blk[1],11,True,c=blk[2] if len(blk)>2 else NAVY);
        elif kind=="p": rm(blk[1],blk[2] if len(blk)>2 else 10,c=blk[3] if len(blk)>3 else TXT,h=blk[4] if len(blk)>4 else 28)
        elif kind=="b": rm("•  "+blk[1],10,h=15)
        elif kind=="sp": r[0]+=1
    ws.sheet_properties.tabColor=NAVY

# ---------- COGS P&L stack ----------
def col_scheme():
    col_month={}; col_q={}; c=2
    for qi in range(4):
        for mi in range(qi*3,qi*3+3): col_month[mi]=c; c+=1
        col_q[qi]=c; c+=1
    return col_month,col_q,c
LINES=[("rev","Net Revenue",False),("mat","Material",False),("ink","Ink",False),("frt","Freight",False),
       ("lab","Labor",False),("occ","Occupancy",False),("cogs","Total COGS",True),("gm","Gross Margin",True)]
def build_pl(wb,sheet,title,rows_by_mo,comp_by_mo):
    ws=wb.create_sheet(sheet); ws.sheet_view.showGridLines=False
    cm,cq,FY=col_scheme(); NCOL=FY
    title_band(ws,NCOL,title,"Months collapse into quarter totals (− above the columns). * = partial month (an actual component not yet posted).")
    hr=3
    ws.cell(hr,1,"").fill=fill(SUB)
    for mi in range(12):
        lbl=MON[mi]+("" if comp_by_mo.get(mi+1) else "*")
        cc=ws.cell(hr,cm[mi],lbl); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(SUB); cc.alignment=Alignment(horizontal="right",indent=1)
    for qi in range(4):
        qcomp=all(comp_by_mo.get(qi*3+k+1) for k in range(3))
        cc=ws.cell(hr,cq[qi],f"Q{qi+1}"+("" if qcomp else "*")); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(BRASS); cc.alignment=Alignment(horizontal="right",indent=1)
    cc=ws.cell(hr,FY,"FY YTD*"); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(NAVY); cc.alignment=Alignment(horizontal="right",indent=1)
    ws.cell(hr,1,"($)").font=F(9,True,c="FFFFFF"); ws.cell(hr,1).fill=fill(SUB); ws.cell(hr,1).alignment=Alignment(indent=1)
    ws.row_dimensions[hr].height=20
    r=hr+1
    def getv(mo,key):
        d=rows_by_mo.get(mo); return (d.get(key) if d else None)
    for key,label,bold in LINES:
        lc=ws.cell(r,1,label); lc.border=Border(bottom=thinb); lc.alignment=Alignment(indent=1)
        total_line = key in("cogs","gm")
        lc.font=F(9,b=bold or total_line,c=NAVY if total_line else TXT)
        if total_line: lc.fill=fill(MGREY)
        for mi in range(12):
            v=getv(mi+1,key); part=not comp_by_mo.get(mi+1)
            cc=ws.cell(r,cm[mi], v if v else None); cc.number_format=USD; cc.border=Border(bottom=thinb)
            cc.font=F(9,b=total_line,it=part,c=(PART if part else (NAVY if total_line else TXT))); cc.alignment=Alignment(horizontal="right",indent=1)
            if total_line: cc.fill=fill(MGREY)
        for qi in range(4):
            qv=sum((getv(qi*3+k+1,key) or 0) for k in range(3)); qcomp=all(comp_by_mo.get(qi*3+k+1) for k in range(3))
            cc=ws.cell(r,cq[qi], qv if qv else None); cc.number_format=USD; cc.border=Border(bottom=thinb)
            cc.font=F(9,True,it=not qcomp,c=(PART if not qcomp else NAVY)); cc.alignment=Alignment(horizontal="right",indent=1); cc.fill=fill(QGREY)
        fyv=sum((getv(m,key) or 0) for m in range(1,13))
        cc=ws.cell(r,FY, fyv if fyv else None); cc.number_format=USD; cc.border=Border(bottom=thinb)
        cc.font=F(9,True,c="FFFFFF"); cc.alignment=Alignment(horizontal="right",indent=1); cc.fill=fill(BRASS)
        r+=1
    lc=ws.cell(r,1,"Gross Margin %"); lc.fill=fill(NAVY); lc.alignment=Alignment(indent=1); lc.font=F(9,True,c="FFFFFF")
    def pct(mo):
        rev=getv(mo,"rev"); gm=getv(mo,"gm"); return (gm/rev) if (rev and gm is not None) else None
    for mi in range(12):
        p=pct(mi+1); part=not comp_by_mo.get(mi+1)
        cc=ws.cell(r,cm[mi], p); cc.number_format=PCT; cc.fill=fill(NAVY)
        cc.font=F(9,b=True,it=part,c=(PART if part else "FFFFFF")); cc.alignment=Alignment(horizontal="right",indent=1)
    for qi in range(4):
        qrev=sum((getv(qi*3+k+1,"rev") or 0) for k in range(3)); qgm=sum((getv(qi*3+k+1,"gm") or 0) for k in range(3))
        p=(qgm/qrev) if qrev else None; qcomp=all(comp_by_mo.get(qi*3+k+1) for k in range(3))
        cc=ws.cell(r,cq[qi], p); cc.number_format=PCT; cc.fill=fill(NAVY)
        cc.font=F(9,b=True,it=not qcomp,c=(PART if not qcomp else "FFFFFF")); cc.alignment=Alignment(horizontal="right",indent=1)
    fyrev=sum((getv(m,"rev") or 0) for m in range(1,13)); fygm=sum((getv(m,"gm") or 0) for m in range(1,13))
    cc=ws.cell(r,FY,(fygm/fyrev) if fyrev else None); cc.number_format=PCT; cc.fill=fill(NAVY)
    cc.font=F(9,b=True,c="FFFFFF"); cc.alignment=Alignment(horizontal="right",indent=1)
    r+=1
    ws.sheet_properties.outlinePr.summaryRight=True
    for qi in range(4):
        ws.column_dimensions.group(get_column_letter(cm[qi*3]),get_column_letter(cm[qi*3+2]),outline_level=1,hidden=False)
    ws.column_dimensions["A"].width=16
    for mi in range(12): ws.column_dimensions[get_column_letter(cm[mi])].width=11
    for qi in range(4): ws.column_dimensions[get_column_letter(cq[qi])].width=12
    ws.column_dimensions[get_column_letter(FY)].width=13
    ws.freeze_panes="B4"
    ws.cell(r+1,1,"* partial month — an actual cost component not yet posted; COGS understated, margin overstated.").font=F(8,it=True,c=MUTE)

def breakdown(wb,sheet,title,sub,headers,rows,colfmts,colaligns,gmcol=None):
    ws=wb.create_sheet(sheet); ws.sheet_view.showGridLines=False
    ncol=len(headers); title_band(ws,ncol,title,sub)
    hr=3
    for j,h in enumerate(headers,1):
        cc=ws.cell(hr,j,h); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(SUB)
        cc.alignment=Alignment(horizontal=(colaligns[j-1]),vertical="center",indent=1)
    ws.row_dimensions[hr].height=20
    r=hr+1
    for row in rows:
        kind=row.get("_kind","row")
        for j,(val,fmt,al) in enumerate(zip(row["cells"],colfmts,colaligns),1):
            cc=ws.cell(r,j,val)
            if fmt: cc.number_format=fmt
            is_tot = kind in("type","grand")
            if gmcol and j==gmcol and isinstance(val,(int,float)):
                cc.font=F(9,b=is_tot,c=gmcolor(val))
            else:
                cc.font=F(9,b=is_tot,c=("FFFFFF" if kind=="grand" else (NAVY if kind=="type" else TXT)))
            cc.alignment=Alignment(horizontal=al,indent=1); cc.border=Border(bottom=thinb)
            if kind=="type": cc.fill=fill(MGREY)
            elif kind=="grand": cc.fill=fill(NAVY)
        if row.get("_indent"): ws.cell(r,1).alignment=Alignment(indent=3)
        r+=1
    ws.column_dimensions["A"].width=36
    for j in range(2,ncol+1): ws.column_dimensions[get_column_letter(j)].width=13
    ws.freeze_panes="B4"

def simple_table(wb,name,title,sub,headers,rows,fmts,aligns,widths,colorcol=None,colorfn=None,group_from=None):
    ws=wb.create_sheet(name); ws.sheet_view.showGridLines=False
    nc=len(headers); last=get_column_letter(nc)
    title_band(ws,nc,title,sub)
    for j,h in enumerate(headers,1):
        c=ws.cell(3,j,h); c.font=F(9,True,c="FFFFFF"); c.fill=fill(SUB); c.alignment=Alignment(horizontal=aligns[j-1],indent=1)
    r=4
    if group_from is not None: ws.sheet_properties.outlinePr.summaryBelow=False
    for row in rows:
        if isinstance(row,tuple): kind,cells=row
        else: kind,cells="row",row
        for j,(val,fmt,al) in enumerate(zip(cells,fmts,aligns),1):
            c=ws.cell(r,j,val)
            if fmt and isinstance(val,(int,float)): c.number_format=fmt
            istot=(kind=="total"); isband=(kind in("band","loc"))
            if colorcol==j and colorfn and isinstance(val,(int,float)): c.font=F(9,b=istot or isband,c=colorfn(val))
            else:
                col=("FFFFFF" if (istot or kind=="loc") else (NAVY if kind=="band" else TXT))
                c.font=F(9,b=(istot or isband),c=col)
            c.alignment=Alignment(horizontal=al,indent=(3 if kind=="sub" else 1)); c.border=Border(bottom=thinb)
            if istot: c.fill=fill(NAVY)
            elif kind=="loc": c.fill=fill(SUB)
            elif isband: c.fill=fill(MGREY)
        if group_from is not None and kind=="sub":
            ws.row_dimensions[r].outline_level=1
        r+=1
    ws.freeze_panes="A4"
    for j,w in enumerate(widths,1): ws.column_dimensions[get_column_letter(j)].width=w
    return ws

def flat_data(wb,name,csv_path,spec,title=None):
    # spec: list of (header, nice, kind, width); kind in money/money2/num/int/date/text
    ws=wb.create_sheet(name); ws.sheet_view.showGridLines=False
    rdr=list(csv.reader(open(csv_path,encoding="utf-8"),delimiter="|",quoting=csv.QUOTE_NONE))
    hdr=rdr[0]; data=[x for x in rdr[1:] if len(x)==len(hdr)]
    idx={h:i for i,h in enumerate(hdr)}
    for j,(h,nice,kind,w) in enumerate(spec,1):
        cc=ws.cell(1,j,nice); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(SUB); cc.alignment=Alignment(horizontal="left",indent=1)
    for i,row in enumerate(data,2):
        for j,(h,nice,kind,w) in enumerate(spec,1):
            raw=row[idx[h]] if h in idx and idx[h]<len(row) else ""
            if kind in("money","money2","num"):
                try: v=float(raw)
                except: v=None
                cc=ws.cell(i,j,v); cc.number_format=(USD2 if kind=="money2" else (USD if kind=="money" else NUM)); al="right"
            elif kind=="int":
                try: v=int(float(raw))
                except: v=(raw or None)
                cc=ws.cell(i,j,v); al="right"
            elif kind=="date":
                try: y,m,d=raw.split("-"); cc=ws.cell(i,j,date(int(y),int(m),int(d))); cc.number_format="yyyy-mm-dd"
                except: cc=ws.cell(i,j,raw or None)
                al="left"
            else:
                cc=ws.cell(i,j,raw or None); al="left"
            cc.font=F(9,c=TXT); cc.alignment=Alignment(horizontal=al,indent=1)
    last=get_column_letter(len(spec)); ws.auto_filter.ref=f"A1:{last}{len(data)+1}"; ws.freeze_panes="A2"
    for j,(h,nice,kind,w) in enumerate(spec,1): ws.column_dimensions[get_column_letter(j)].width=w
    return len(data)

def reorder(wb,order):
    present=[wb[n] for n in order if n in wb.sheetnames]
    leftover=[s for s in wb._sheets if s not in present]
    wb._sheets=present+leftover

# =================================================================================
# FILE 1 — COGS & Margin
# =================================================================================
wb=Workbook()
readme(wb,"Paramount COGS & Margin","Actuals-based cost & margin — for Finance review.",[
 ("h","Read this first — completeness",RED),
 ("p","COGS is a closed-month number. Each month's cost is only whole once its actual material (inventory draw), labor (payroll) and occupancy (Vena) have posted. JULY, AUGUST and SEPTEMBER 2026 are complete. Other months are missing one or more components and are marked * — their COGS is understated and margin overstated. Do not read a * month as final.",10,TXT,58),
 ("p",f"The margin breakdown tabs (Customer, Color, Order Size, 3rd-Party vs House) are built on the complete quarter, {QLABEL} — the honest window for margin analysis today; it widens a month each close.",10,TXT,30),
 ("h","The tabs"),
 ("b","COGS — Company / BNY / Passaic — monthly P&L stack, months collapsing into quarters. Full year; * = partial."),
 ("b","Customer Margin — gross margin by customer (under type), complete quarter."),
 ("b","Margin by Color — Passaic hand-screen margin by colour count."),
 ("b","3rd-Party vs House — Schumacher vs 3rd-party margin, complete quarter."),
 ("b","COGS by Order Size — margin and cost-per-yard by order-size band."),
 ("b","Margin Trend — monthly gross-margin % by site."),
 ("b","Data — one row per invoiced order with its cost components; filter Complete = Y and pivot."),
 ("sp",),
 ("h","How cost is built"),
 ("p","Material = actual substrate consumed. Labor & occupancy = each plant's actual monthly total distributed to its orders by estimated-cost share. Ink & freight = actual GL. Reproduces the old model's structure from real spend, so it reconciles to Vena at the plant level. Vena stays the book of record (adjusted after Paramount's numbers land), so treat these as Paramount's view, reconciled to — not replacing — Vena.",9,MUTE,58),
 ("p","Companion files: Paramount Inventory (on hand / on order / in transit / bolt size) and Paramount Payroll (weekly labour detail).",9,MUTE,16),
])
comp_company={d["mo"]:d["complete"] for d in D["company"]}
build_pl(wb,"COGS — Company","COGS — Company (P&L view, FY2026)", {d["mo"]:d for d in D["company"]}, comp_company)
bny={d["mo"]:d for d in D["bysite"] if d["site"]=="bny"}; comp_bny={m:bny[m]["complete"] for m in bny}
build_pl(wb,"COGS — BNY (Digital)","COGS — BNY Digital (FY2026)", bny, comp_bny)
pas={d["mo"]:d for d in D["bysite"] if d["site"]=="passaic"}; comp_pas={m:pas[m]["complete"] for m in pas}
build_pl(wb,"COGS — Passaic (Screen)","COGS — Passaic Hand-Screen (FY2026)", pas, comp_pas)
# breakdowns
rows=[]
for typ in ["Schumacher","3rd Party"]:
    members=[x for x in D["by_customer"] if x["ct"]==typ]; members.sort(key=lambda x:-x["rev"])
    to=sum(m["o"] for m in members); tr=sum(m["rev"] for m in members); tc=sum(m["cogs"] for m in members); tg=tr-tc
    rows.append({"_kind":"type","cells":[f"{typ} — total",to,tr,tc,tg,(tg/tr if tr else None)]})
    for m in members: rows.append({"_kind":"row","_indent":True,"cells":[m["cn"],m["o"],m["rev"],m["cogs"],m["gm"],(m["gmp"]/100.0)]})
gr=sum(x["rev"] for x in D["by_customer"]); gc=sum(x["cogs"] for x in D["by_customer"]); go=sum(x["o"] for x in D["by_customer"]); gg=gr-gc
rows.append({"_kind":"grand","cells":["ALL CUSTOMERS",go,gr,gc,gg,(gg/gr if gr else None)]})
breakdown(wb,"Customer Margin",f"Customer Margin — Complete Quarter ({QLABEL})","Gross margin by customer, grouped under type. Complete-cost period only.",
  ["Customer","Orders","Revenue","COGS","Gross Margin","GM %"],rows,[None,NUM,USD,USD,USD,PCT],["left","right","right","right","right","right"],gmcol=6)
rows=[]
for x in sorted(D["by_type"],key=lambda z:-z["rev"]):
    lbl="House (Schumacher)" if x["ct"]=="Schumacher" else "3rd Party"
    rows.append({"_kind":"row","cells":[lbl,x["o"],x["rev"],x["cogs"],x["gm"],x["gmp"]/100.0]})
tr=sum(x["rev"] for x in D["by_type"]); tc=sum(x["cogs"] for x in D["by_type"]); to=sum(x["o"] for x in D["by_type"]); tg=tr-tc
rows.append({"_kind":"grand","cells":["TOTAL",to,tr,tc,tg,(tg/tr if tr else None)]})
breakdown(wb,"3rd-Party vs House",f"3rd-Party vs House — Complete Quarter ({QLABEL})","House = Schumacher internal; 3rd Party = outside brands.",
  ["Segment","Orders","Revenue","COGS","Gross Margin","GM %"],rows,[None,NUM,USD,USD,USD,PCT],["left","right","right","right","right","right"],gmcol=6)
rows=[]
for x in D["by_color"]:
    rows.append({"_kind":"row","cells":[f"{x['cc']}-color",x["o"],x["rev"],x["cogs"],x["rev"]-x["cogs"],x["gmp"]/100.0]})
tr=sum(x["rev"] for x in D["by_color"]); tc=sum(x["cogs"] for x in D["by_color"]); to=sum(x["o"] for x in D["by_color"]); tg=tr-tc
rows.append({"_kind":"grand","cells":["ALL (Passaic)",to,tr,tc,tg,(tg/tr if tr else None)]})
breakdown(wb,"Margin by Color",f"Margin by Colour Count — Passaic, Complete Quarter ({QLABEL})","Hand-screen margin by number of colours.",
  ["Colours","Orders","Revenue","COGS","Gross Margin","GM %"],rows,[None,NUM,USD,USD,USD,PCT],["left","right","right","right","right","right"],gmcol=6)
rows=[]
for x in D["by_size"]:
    rows.append({"_kind":"row","cells":[x["sb"],x["o"],x["rev"],x["cogs"],x["rev"]-x["cogs"],x["gmp"]/100.0,(x["cpy"] if x["cpy"] else None)]})
tr=sum(x["rev"] for x in D["by_size"]); tc=sum(x["cogs"] for x in D["by_size"]); to=sum(x["o"] for x in D["by_size"]); tg=tr-tc
rows.append({"_kind":"grand","cells":["ALL ORDERS",to,tr,tc,tg,(tg/tr if tr else None),None]})
breakdown(wb,"COGS by Order Size",f"COGS by Order Size — Complete Quarter ({QLABEL})","Gross margin and cost-per-yard by order-size band.",
  ["Order Size (yds)","Orders","Revenue","COGS","Gross Margin","GM %","COGS / Yd"],rows,[None,NUM,USD,USD,USD,PCT,USD2],["left","right","right","right","right","right","right"],gmcol=6)
# Margin Trend
ws=wb.create_sheet("Margin Trend"); ws.sheet_view.showGridLines=False
title_band(ws,5,"Margin Trend — Gross Margin % by Month","Company and by plant. * = partial month; pre-Jul-2026 COGS not available.")
for j,h in enumerate(["Month","Company GM %","BNY GM %","Passaic GM %","Note"],1):
    cc=ws.cell(3,j,h); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(SUB); cc.alignment=Alignment(horizontal=("left" if j in(1,5) else "right"),indent=1)
ws.row_dimensions[3].height=20
compc={d["mo"]:d for d in D["company"]}; r=4
for mi in range(12):
    mo=mi+1; c=compc[mo]; part=not c["complete"]
    cgm=(c["gm"]/c["rev"]) if c["rev"] else None
    b=bny.get(mo); p=pas.get(mo)
    bgm=(b["gm"]/b["rev"]) if (b and b["rev"]) else None; pgm=(p["gm"]/p["rev"]) if (p and p["rev"]) else None
    ws.cell(r,1,MON[mi]+("*" if part else "")).font=F(9,c=TXT); ws.cell(r,1).alignment=Alignment(indent=1)
    for j,val in [(2,cgm),(3,bgm),(4,pgm)]:
        cc=ws.cell(r,j,val); cc.number_format=PCT; cc.alignment=Alignment(horizontal="right",indent=1)
        cc.font=F(9,b=True,it=part,c=(PART if part else gmcolor(val)))
    ws.cell(r,5,"complete" if c["complete"] else "partial").font=F(8,it=True,c=(GREEN if c["complete"] else MUTE)); ws.cell(r,5).alignment=Alignment(indent=1)
    for j in range(1,6): ws.cell(r,j).border=Border(bottom=thinb)
    r+=1
ws.column_dimensions["A"].width=10
for col in "BCD": ws.column_dimensions[col].width=15
ws.column_dimensions["E"].width=12; ws.freeze_panes="A4"
# Data Sources & Gaps (updated)
ws=wb.create_sheet("Data Sources & Gaps"); ws.sheet_view.showGridLines=False
ws.column_dimensions["A"].width=30
for col in "BCD": ws.column_dimensions[col].width=26
title_band(ws,4,"Data Sources & Gaps — for Finance review","What reproduces automatically from LIFT + the GL, and the few inputs only Finance / the shop floor can supply.")
r=[4]
def sec(t): ws.cell(r[0],1,t).font=F(11,True,c=NAVY); r[0]+=1
def hd(cols):
    for j,h in enumerate(cols,1):
        c=ws.cell(r[0],j,h); c.font=F(9,True,c="FFFFFF"); c.fill=fill(SUB); c.alignment=Alignment(indent=1,horizontal="left")
    r[0]+=1
def ln(cells,status=False):
    for j,v in enumerate(cells,1):
        c=ws.cell(r[0],j,v); c.alignment=Alignment(indent=1,wrap_text=True,vertical="top")
        if status and j==len(cells):
            col={"Automated":GREEN,"Reproducible":AMBER,"Manual — Finance":RED}.get(v,TXT); c.font=F(9,b=True,c=col)
        else: c.font=F(9,c=TXT)
        c.border=Border(bottom=thinb)
    r[0]+=1
def note(txt,c=TXT):
    ws.merge_cells(start_row=r[0],start_column=1,end_row=r[0],end_column=4)
    cc=ws.cell(r[0],1,txt); cc.font=F(9,it=True,c=c); cc.alignment=Alignment(indent=1,wrap_text=True,vertical="top"); ws.row_dimensions[r[0]].height=28; r[0]+=1
sec("1 — How each COGS input is sourced today"); hd(["Component","Source","Cadence","Status"])
for cmp,src,cad,stt in [
 ("Material (substrate consumed)","inventory_snapshot (sold × cost/yd)","Monthly","Automated"),
 ("Ink","GL acct 6312 (Daily Report)","~Daily","Automated"),
 ("Freight","GL / 3% planning factor","~Daily","Automated"),
 ("Labour","Payroll (people_weekly)","Weekly (Wed)","Automated"),
 ("Occupancy","Vena","Monthly at close","Automated"),
 ("Credits (net revenue)","order_credits (LIFT)","Hourly","Automated"),
 ("Waste","production entries + LIFT proxy","Weekly","Automated"),
 ("Shrink","formula (gross yds × 1%)","Rule","Automated")]:
    ln([cmp,src,cad,stt],status=True)
r[0]+=1
sec("2 — Month-end COGS workpaper, line by line"); hd(["Workpaper line","Live source","","Status"])
for l,src,stt in [
 ("On-Hand Cost","lift_onhand (live hourly)","Automated"),
 ("Accounting Purchases","GL acct 1437","Automated"),
 ("Freight / Ink","GL (6312 etc.)","Automated"),
 ("Grounds Est","ground yds × sisal rate","Reproducible"),
 ("COGS GAP roll-forward","on-hand Δ + purchases − COGS","Reproducible"),
 ("PO in inventory, not in purchases","po_lines received-not-invoiced","Reproducible"),
 ("Yardage not invoiced in shipping","Held-to-Invoice (printed, no invoice)","Reproducible"),
 ("Rolls on the tables (physical count)","— no system has this","Manual — Finance"),
 ("One-off COGS reclass (e.g. Twill/Haruki)","— accounting entry","Manual — Finance"),
 ("Variance to Est COGS","our COGS vs estimate","Reproducible")]:
    ln([l,src,"",stt],status=True)
r[0]+=1
sec("3 — What we need from Finance (ideally a weekly input)")
for b in [
 "•  Weekly WIP physical roll count — rolls on the print tables by location. The one number in no system.",
 "•  Any one-off COGS adjustments / reclasses booked at close, with the reason.",
 "•  Sign-off on the per-yard cost rates and the COGS method, so our actuals model matches Finance's workpaper.",
 "•  Confirmation the monthly Inventory Report and weekly waste/post-waste entries keep flowing (we auto-pull them)."]:
    note(b)
r[0]+=1
sec("4 — Data gaps — status")
for b,c in [
 ("✓  On-hand is now LIVE — pulled hourly from LIFT (lift_onhand), by location; the Oct-stuck monthly snapshot is retired. (See the Inventory file.)",GREEN),
 ("✓  Bolt size now parsed for the domestic coated goods (~14% of on-hand) and carried on the inventory data.",GREEN),
 ("∘  Full bolt-size coverage needs Paul (LIFT) to export the BOLT_SIZE field — ongoing; P+W imports are by the yard (no discrete bolt).",AMBER),
 ("∘  inv_cogs_summary (month-end COGS roll-forward) is Excel-only — load from the current Inventory Report for the Finance packet.",AMBER),
 ("∘  Some BNY substrates carry no cost/yd in the master (e.g. DG-2053 35,160 yds at $0) — cost-master gap.",AMBER)]:
    note(b,c)
# COGS Data
flat_data(wb,"Data",f"{DATA}/cogs_flat.csv",[
 ("invoice_date","Invoice Date","date",12),("month","Month","text",8),("site","Site","text",10),
 ("customer_type","Customer Type","text",14),("customer","Customer","text",28),("product_type","Product Type","text",14),
 ("pattern","Pattern","text",24),("colors","Colours","int",8),("yards","Yards","num",9),("revenue","Revenue","money",12),
 ("material","Material","money",11),("ink","Ink","money",9),("freight","Freight","money",9),("labor","Labor","money",10),
 ("occupancy","Occupancy","money",11),("total_cogs","Total COGS","money",12),("margin","Margin","money",11),("complete","Complete","text",9)])
reorder(wb,["Read Me","Data Sources & Gaps","COGS — Company","COGS — BNY (Digital)","COGS — Passaic (Screen)",
  "Customer Margin","3rd-Party vs House","Margin by Color","COGS by Order Size","Margin Trend","Data"])
wb.save(f"{OUT}/Paramount COGS & Margin.xlsx")
print("saved COGS & Margin:",wb.sheetnames)

# =================================================================================
# FILE 2 — Inventory  (live, derived from the flats)
# =================================================================================
def rdcsv(p):
    rr=list(csv.reader(open(p,encoding="utf-8"),delimiter="|",quoting=csv.QUOTE_NONE)); n=len(rr[0]); return rr[0],[x for x in rr[1:] if len(x)==n]
oh_hdr,oh=rdcsv(f"{DATA}/inv_onhand_flat.csv"); oi={h:i for i,h in enumerate(oh_hdr)}
def ofloat(x):
    try: return float(x)
    except: return 0.0
# aggregate on hand by location + category
loc_tot=defaultdict(lambda:[0,0,0.0])  # skus(set via count later), yds, val  -> use dict of sets
loc_sku=defaultdict(set); loc_yds=defaultdict(float); loc_val=defaultdict(float)
lc_sku=defaultdict(set); lc_yds=defaultdict(float); lc_val=defaultdict(float)
for row in oh:
    loc=row[oi["location_name"]] or "(unassigned)"; cat=row[oi["material_category"]] or "(uncat)"
    q=ofloat(row[oi["qty"]]); v=ofloat(row[oi["total_value"]]); it=row[oi["item_number"]]
    loc_sku[loc].add(it); loc_yds[loc]+=q; loc_val[loc]+=v
    lc_sku[(loc,cat)].add(it); lc_yds[(loc,cat)]+=q; lc_val[(loc,cat)]+=v
locs=sorted(loc_yds, key=lambda L:-loc_val[L])
wb=Workbook()
readme(wb,"Paramount Inventory","On hand, on order, in transit & bolt size — live from LIFT.",[
 ("h","What this is"),
 ("p","A live view of substrate inventory, pulled from LIFT every hour. Supersedes the month-end Inventory Report as the current on-hand source. On-hand values are at LIFT unit cost.",10,TXT,30),
 ("h","The tabs"),
 ("b","On Hand — on-hand yards & value by warehouse location, with material categories under each (click − to collapse)."),
 ("b","Open POs — on order / in transit by vendor (P+W International is the bulk). Ordered minus received."),
 ("b","Schu On Hand (P+W) — Schumacher-owned procurement goods on hand, P+W / Asia, FOB vs DDP."),
 ("b","On-Hand Data — one row per item per location (qty, cost, value, width, bolt size); filter & pivot."),
 ("b","PO Data — one row per open PO line (ordered / received / open, due date, in-transit flag); filter & pivot."),
 ("sp",),
 ("h","Bolt size"),
 ("p","Bolt size (roll put-up, in yards) and roll width are carried on the On-Hand Data tab. Bolt size is parsed from the item name, so it is present for the domestic coated goods (~14% of on-hand lines) and blank for P+W imports, which are bought by the yard. Full structured coverage is pending a LIFT export of the field.",9,MUTE,44),
])
# On Hand tab (grouped)
rows=[]; g_yds=0.0; g_val=0.0
for L in locs:
    rows.append(("loc",[L, len(loc_sku[L]), round(loc_yds[L]), round(loc_val[L])]))
    g_yds+=loc_yds[L]; g_val+=loc_val[L]
    cats=sorted([c for (ll,c) in lc_yds if ll==L], key=lambda c:-lc_val[(L,c)])
    for c in cats:
        rows.append(("sub",[c, len(lc_sku[(L,c)]), round(lc_yds[(L,c)]), round(lc_val[(L,c)])]))
rows.append(("total",["ALL LOCATIONS", sum(len(loc_sku[L]) for L in locs), round(g_yds), round(g_val)]))
simple_table(wb,"On Hand","Inventory — On Hand by Location (live)",
  "Live from LIFT (OnHandYards). Location totals in bold; material categories under each collapse with the − at left.",
  ["Location / Material","SKUs","On-Hand Yds","On-Hand $"],rows,[None,NUM,NUM,USD],["left","right","right","right"],[34,8,13,14],group_from=4)
# Open POs by vendor (from po_flat)
po_hdr,po=rdcsv(f"{DATA}/po_flat.csv"); pix={h:i for i,h in enumerate(po_hdr)}
v_lines=defaultdict(int); v_qty=defaultdict(float); v_val=defaultdict(float)
it_lines=it_qty=0; it_val=0.0
for row in po:
    vn=row[pix["vendor_name"]] or "(none)"; q=ofloat(row[pix["open_qty"]]); uc=ofloat(row[pix["unit_cost"]])
    v_lines[vn]+=1; v_qty[vn]+=q; v_val[vn]+=q*uc
    if (row[pix["in_transit"]] or "")=="Y": it_lines+=1; it_qty+=q; it_val+=q*uc
vends=sorted(v_val,key=lambda v:-v_val[v]); TOP=15
rows=[]
for v in vends[:TOP]: rows.append([v, v_lines[v], round(v_qty[v]), round(v_val[v])])
if len(vends)>TOP:
    orl=sum(v_lines[v] for v in vends[TOP:]); orq=sum(v_qty[v] for v in vends[TOP:]); orv=sum(v_val[v] for v in vends[TOP:])
    rows.append(("band",[f"All other vendors ({len(vends)-TOP})",orl,round(orq),round(orv)]))
rows.append(("total",["TOTAL open POs (all vendors)",sum(v_lines.values()),round(sum(v_qty.values())),round(sum(v_val.values()))]))
rows.append(("band",[f"— of which IN TRANSIT ({it_lines} lines)",it_lines,round(it_qty),round(it_val)]))
simple_table(wb,"Open POs","Open POs — On Order / In Transit (live)",
  "Ordered minus received, by vendor. P+W International (Asia) is the bulk. In-transit = PO lines tagged 'IN TRANSIT'. Full lines on the PO Data tab.",
  ["Vendor","Open Lines","Open Yds","Open $"],rows,[None,NUM,NUM,USD],["left","right","right","right"],[36,11,12,14])
# (Schu On Hand (P+W) FOB/DDP tab omitted from the live build — those per-item FOB/DDP
#  $/yd figures come from the monthly Inventory Report, not a live feed. P+W on-hand is
#  still fully covered by the On Hand tab and the On-Hand Data tab, filterable by vendor.)
# On-Hand Data
flat_data(wb,"On-Hand Data",f"{DATA}/inv_onhand_flat.csv",[
 ("item_number","Item","text",30),("material_category","Category","text",18),("material_sub_category","Sub-Category","text",16),
 ("storage_type","Storage Type","text",13),("width","Width (in)","num",9),("bolt_size","Bolt Size (yd)","num",12),
 ("qty","On-Hand Yds","num",11),("unit_cost","Unit Cost","money2",10),("total_value","On-Hand $","money",12),
 ("location_name","Location","text",26),("vendor_name","Vendor","text",24)])
# PO Data
flat_data(wb,"PO Data",f"{DATA}/po_flat.csv",[
 ("po_number","PO #","text",10),("line_number","Line","int",6),("vendor_name","Vendor","text",24),("material","Material","text",30),
 ("storage_type","Storage Type","text",13),("uom","UOM","text",7),("ordered_qty","Ordered","num",10),("received_qty","Received","num",10),
 ("open_qty","Open","num",9),("unit_cost","Unit Cost","money2",10),("due_date","Due Date","date",12),("status","Status","text",16),
 ("in_transit","In Transit","text",10),("description","Description","text",30)])
reorder(wb,["Read Me","On Hand","Open POs","On-Hand Data","PO Data"])
wb.save(f"{OUT}/Paramount Inventory.xlsx")
print("saved Inventory:",wb.sheetnames)

# =================================================================================
# FILE 3 — Payroll
# =================================================================================
wb=Workbook()
readme(wb,"Paramount Payroll","Actual labour by plant — weekly & monthly.",[
 ("h","What this is"),
 ("p","Actual payroll by plant from the weekly feed (people_weekly, received each Wednesday for the prior week). This is the same labour that feeds the COGS labour line. Jan–Feb pre-date the feed; December is partial.",10,TXT,30),
 ("h","The tabs"),
 ("b","Payroll — monthly actual labour $ by plant, months collapsing into quarters."),
 ("b","Data — one row per week (headcount, regular / OT / PTO / holiday hours, pay, hires & exits) by plant; filter & pivot."),
 ("sp",),
 ("p","Sensitive — contains labour dollars. Kept in its own file so it can be shared independently of COGS and inventory.",9,MUTE,16),
])
# Monthly labor by plant (from D bysite lab) with quarter grouping
bny_lab=[0]*12; pas_lab=[0]*12
for d in D["bysite"]:
    (bny_lab if d["site"]=="bny" else pas_lab)[d["mo"]-1]= d["lab"] if d.get("lab") else 0
tot_lab=[bny_lab[i]+pas_lab[i] for i in range(12)]
ws=wb.create_sheet("Payroll"); ws.sheet_view.showGridLines=False
cm,cq,FY=col_scheme()
title_band(ws,FY,"Payroll — Actual Labour $ by Plant (FY2026)","Monthly actual labour from the weekly feed. Months collapse into quarters (− above).")
hr=3; ws.cell(hr,1,"($)").font=F(9,True,c="FFFFFF"); ws.cell(hr,1).fill=fill(SUB); ws.cell(hr,1).alignment=Alignment(indent=1)
for mi in range(12):
    cc=ws.cell(hr,cm[mi],MON[mi]); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(SUB); cc.alignment=Alignment(horizontal="right",indent=1)
for qi in range(4):
    cc=ws.cell(hr,cq[qi],f"Q{qi+1}"); cc.font=F(9,True,c="FFFFFF"); cc.fill=fill(BRASS); cc.alignment=Alignment(horizontal="right",indent=1)
ws.cell(hr,FY,"FY").font=F(9,True,c="FFFFFF"); ws.cell(hr,FY).fill=fill(NAVY); ws.cell(hr,FY).alignment=Alignment(horizontal="right",indent=1)
ws.row_dimensions[hr].height=20
def payline(r,label,arr,tot=False):
    lc=ws.cell(r,1,label); lc.alignment=Alignment(indent=1); lc.font=F(9,b=tot,c=("FFFFFF" if tot else TXT)); lc.border=Border(bottom=thinb)
    if tot: lc.fill=fill(NAVY)
    for mi in range(12):
        cc=ws.cell(r,cm[mi],arr[mi] or None); cc.number_format=USD; cc.alignment=Alignment(horizontal="right",indent=1); cc.border=Border(bottom=thinb)
        cc.font=F(9,b=tot,c=("FFFFFF" if tot else TXT))
        if tot: cc.fill=fill(NAVY)
    for qi in range(4):
        qv=sum(arr[qi*3:qi*3+3]); cc=ws.cell(r,cq[qi],qv or None); cc.number_format=USD; cc.alignment=Alignment(horizontal="right",indent=1); cc.border=Border(bottom=thinb)
        cc.font=F(9,b=True,c=(NAVY if not tot else "FFFFFF")); cc.fill=fill(QGREY if not tot else NAVY)
    cc=ws.cell(r,FY,sum(arr) or None); cc.number_format=USD; cc.alignment=Alignment(horizontal="right",indent=1); cc.border=Border(bottom=thinb)
    cc.font=F(9,b=True,c="FFFFFF"); cc.fill=fill(BRASS)
payline(hr+1,"BNY (Digital)",bny_lab); payline(hr+2,"Passaic (Screen)",pas_lab); payline(hr+3,"TOTAL labour",tot_lab,tot=True)
ws.sheet_properties.outlinePr.summaryRight=True
for qi in range(4): ws.column_dimensions.group(get_column_letter(cm[qi*3]),get_column_letter(cm[qi*3+2]),outline_level=1,hidden=False)
ws.column_dimensions["A"].width=18
for mi in range(12): ws.column_dimensions[get_column_letter(cm[mi])].width=10
for qi in range(4): ws.column_dimensions[get_column_letter(cq[qi])].width=12
ws.column_dimensions[get_column_letter(FY)].width=13; ws.freeze_panes="B4"
ws.cell(hr+5,1,"Monthly totals reconcile to the COGS labour line. Jan–Feb pre-date the weekly feed; Dec partial.").font=F(8,it=True,c=MUTE)
# Payroll weekly Data
nrows=flat_data(wb,"Data",f"{DATA}/payroll_flat.csv",[
 ("week_start","Week Start","date",12),
 ("bny_headcount","BNY Head","int",9),("bny_total_hrs","BNY Hrs","num",9),("bny_reg_hrs","BNY Reg","num",9),("bny_ot_hrs","BNY OT","num",8),
 ("bny_pto_hrs","BNY PTO","num",8),("bny_hol_hrs","BNY Hol","num",8),("bny_total_pay","BNY Pay $","money",11),("bny_bonus_total","BNY Bonus $","money",11),
 ("nj_headcount","NJ Head","int",8),("nj_total_hrs","NJ Hrs","num",9),("nj_reg_hrs","NJ Reg","num",9),("nj_ot_hrs","NJ OT","num",8),
 ("nj_pto_hrs","NJ PTO","num",8),("nj_hol_hrs","NJ Hol","num",8),("nj_total_pay","NJ Pay $","money",11),("nj_bonus_total","NJ Bonus $","money",11),
 ("new_hires_bny","Hires BNY","int",10),("new_hires_nj","Hires NJ","int",9),("exits_bny","Exits BNY","int",9),("exits_nj","Exits NJ","int",9)])
reorder(wb,["Read Me","Payroll","Data"])
wb.save(f"{OUT}/Paramount Payroll.xlsx")
print("saved Payroll:",wb.sheetnames,"weekly rows:",nrows)

# reconciliation check: weekly pay summed by month vs monthly labor in D
import datetime
wk_bny=defaultdict(float); wk_nj=defaultdict(float)
_,pw=rdcsv(f"{DATA}/payroll_flat.csv"); pwi={h:i for i,h in enumerate(_)}
for row in pw:
    ws_=row[0]
    try: mo=int(ws_.split("-")[1])
    except: continue
    wk_bny[mo]+=ofloat(row[7]); wk_nj[mo]+=ofloat(row[15])
print("RECON weekly-sum vs COGS-labor (BNY / Passaic) by month:")
for mo in range(3,12):
    print(f"  {MON[mo-1]}: wk_bny={wk_bny[mo]:.0f} vs cogs_bny={bny_lab[mo-1]:.0f} | wk_nj={wk_nj[mo]:.0f} vs cogs_pas={pas_lab[mo-1]:.0f}")
