#!/usr/bin/env python3
"""
fetch_extras.py — pulls the Segment Scorecard and Year-End Close inputs from
Supabase and writes them into DATA_DIR as JSON for build_scorecard.py /
build_yearend.py. Self-contained (own DB connection) so it doesn't touch
fetch_data.py. "F. Schumacher Test Company" excluded as a customer throughout.

Runs in GitHub Actions. Needs SUPABASE_DB_URL (+ optional SUPABASE_DB_PASSWORD).
Output dir: DATA_DIR env (default ".").
"""
import os, sys, json, datetime, urllib.parse, decimal
import psycopg2
from psycopg2.extras import RealDictCursor

def _json_default(o):
    if isinstance(o, decimal.Decimal):
        f = float(o); return int(f) if f == int(f) else round(f, 2)
    if isinstance(o, (datetime.date, datetime.datetime)):
        return o.isoformat()
    raise TypeError(f"not serializable: {type(o).__name__}")

DATA_DIR = os.environ.get("DATA_DIR", ".")
DB_URL   = os.environ.get("SUPABASE_DB_URL")
DB_PW    = os.environ.get("SUPABASE_DB_PASSWORD")
YR = 2026  # 445 year and calendar year both 2026 for this close
GROUND_RATE = 8.22  # blended all-grounds $/yd (matches the delivered Scorecard)

if not DB_URL:
    sys.exit("FATAL: SUPABASE_DB_URL not set")
if DB_PW:
    enc = urllib.parse.quote(DB_PW, safe="")
    for ph in ("[YOUR-DATABASE-PASSWORD]", "[YOUR-PASSWORD]",
               "%5BYOUR-DATABASE-PASSWORD%5D", "%5BYOUR-PASSWORD%5D"):
        DB_URL = DB_URL.replace(ph, enc)
os.makedirs(DATA_DIR, exist_ok=True)
conn = psycopg2.connect(DB_URL); conn.set_session(readonly=True, autocommit=True)

def q(sql):
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(sql); return [dict(r) for r in cur.fetchall()]
def num(v):
    if v is None: return None
    f = float(v); return int(f) if f == int(f) else round(f, 2)
def jdump(name, obj):
    with open(os.path.join(DATA_DIR, name), "w") as f:
        f.write(json.dumps(obj, default=_json_default))
    print("  wrote", name)
def clean(s):
    if s is None: return ""
    return (str(s).replace("|", " ").replace("\r", " ").replace("\n", " ")
            .replace("\\", "/").replace('"', ""))

NOTEST = "and coalesce(ol.customer_name,'') not ilike '%test company%'"

# ============================= SEGMENT SCORECARD =============================
print("scorecard ...")
seg = q(f"""
with spine as (select s.site, m.mn from (values ('bny'),('passaic'),('procurement')) s(site) cross join generate_series(1,12) m(mn)),
produced as (select ol.site, pc.month_number mn, sum(coalesce(ol.qty_printed,0)*coalesce(y.yield,1)) v
  from order_ledger ol left join ref_product_yield y on y.item_sku=ol.item_sku
  join ref_calendar pc on pc.date=ol.printed_date
  where pc.year_445={YR} {NOTEST} group by ol.site, pc.month_number),
gross as (select ol.site, ic.month_number mn, sum(ol.invoiced_revenue) v
  from order_ledger ol join ref_calendar ic on ic.date=ol.invoice_date
  where ic.year_445={YR} {NOTEST} group by ol.site, ic.month_number),
credits as (select ol.site, cc.month_number mn, sum(oc.extended_price_change) v
  from order_credits oc join order_ledger ol on ol.order_number=oc.order_number
  join ref_calendar cc on cc.date=oc.cancelled_date
  where cc.year_445={YR} {NOTEST} group by ol.site, cc.month_number),
bny_waste as (select 'bny'::text site, ic.month_number mn,
  sum(greatest(0,(coalesce(ol.qty_printed,0)-coalesce(ol.qty_invoiced,0))*coalesce(y.yield,1)))*{GROUND_RATE} v
  from order_ledger ol left join ref_product_yield y on y.item_sku=ol.item_sku
  join ref_calendar ic on ic.date=ol.invoice_date
  where ol.site='bny' and ic.year_445={YR} {NOTEST} group by ic.month_number),
passaic_waste as (select 'passaic'::text site, c.month_number mn,
  sum(coalesce(nullif(p.nj_data->'fabric'->>'waste','')::numeric,0)+coalesce(nullif(p.nj_data->'fabric'->>'postWaste','')::numeric,0)
     +coalesce(nullif(p.nj_data->'grass'->>'waste','')::numeric,0)+coalesce(nullif(p.nj_data->'grass'->>'postWaste','')::numeric,0)
     +coalesce(nullif(p.nj_data->'paper'->>'waste','')::numeric,0)+coalesce(nullif(p.nj_data->'paper'->>'postWaste','')::numeric,0))*{GROUND_RATE} v
  from production p join ref_calendar c on c.date=p.week_start where c.year_445={YR} group by c.month_number),
waste as (select site,mn,v from bny_waste union all select site,mn,v from passaic_waste)
select sp.site, sp.mn, round(coalesce(pr.v,0)) produced, round(coalesce(g.v,0)) gross,
  round(coalesce(cr.v,0)) credits, round(coalesce(w.v,0)) waste
from spine sp
left join produced pr on pr.site=sp.site and pr.mn=sp.mn
left join gross g on g.site=sp.site and g.mn=sp.mn
left join credits cr on cr.site=sp.site and cr.mn=sp.mn
left join waste w on w.site=sp.site and w.mn=sp.mn
order by sp.site, sp.mn""")
jdump("scorecard_segment.json", [{"site": r["site"], "mn": r["mn"], "produced": num(r["produced"]),
    "gross": num(r["gross"]), "credits": num(r["credits"]), "waste": num(r["waste"])} for r in seg])

cred = q(f"""
select to_char(oc.cancelled_date,'YYYY-MM-DD') dt,
  case ol.site when 'bny' then '609 BNY' when 'passaic' then '610 Passaic' when 'procurement' then '612 Procurement' else coalesce(ol.site,'?') end segment,
  coalesce(oc.customer_name, ol.customer_name,'') customer, oc.order_number ordno, coalesce(oc.item_sku,'') sku,
  oc.qty_change qty, round(oc.extended_price_change,2) amount
from order_credits oc
left join order_ledger ol on ol.order_number=oc.order_number
join ref_calendar cc on cc.date=oc.cancelled_date
where cc.year_445={YR}
  and coalesce(ol.customer_name,'') not ilike '%test company%'
  and coalesce(oc.customer_name,'') not ilike '%test company%'
order by oc.cancelled_date, ol.site, oc.order_number""")
jdump("scorecard_credits.json", [{"dt": r["dt"], "segment": r["segment"], "customer": clean(r["customer"]),
    "ordno": r["ordno"], "sku": clean(r["sku"]), "qty": num(r["qty"]), "amount": num(r["amount"])} for r in cred])

hti = q(f"""
select ol.order_number ordno,
  case ol.site when 'bny' then '609 BNY' when 'passaic' then '610 Passaic' when 'procurement' then '612 Procurement' else coalesce(ol.site,'?') end segment,
  coalesce(ol.customer_name,'') customer, coalesce(ol.pattern,'') pattern,
  to_char(ol.printed_date,'YYYY-MM-DD') printed, (current_date - ol.printed_date) age_d,
  round(coalesce(ol.yards_written,0)) yds, round(coalesce(ol.income_written,0)) value
from order_ledger ol
where ol.printed_date is not null and ol.invoice_date is null {NOTEST}
order by ol.printed_date""")
hti_rows = [{"ordno": r["ordno"], "segment": r["segment"], "customer": clean(r["customer"]),
    "pattern": clean(r["pattern"]), "printed": r["printed"], "age_d": r["age_d"],
    "yds": num(r["yds"]), "value": num(r["value"])} for r in hti]
jdump("scorecard_hti.json", hti_rows)

wst = q(f"""
select to_char(p.week_start,'YYYY-MM-DD') week, c.month_label_445 mo445, c.week_number wk,
  round(coalesce(nullif(p.nj_data->'fabric'->>'yards','')::numeric,0)) fab_y,
  round(coalesce(nullif(p.nj_data->'fabric'->>'waste','')::numeric,0)+coalesce(nullif(p.nj_data->'fabric'->>'postWaste','')::numeric,0)) fab_w,
  round(coalesce(nullif(p.nj_data->'grass'->>'yards','')::numeric,0)) grass_y,
  round(coalesce(nullif(p.nj_data->'grass'->>'waste','')::numeric,0)+coalesce(nullif(p.nj_data->'grass'->>'postWaste','')::numeric,0)) grass_w,
  round(coalesce(nullif(p.nj_data->'paper'->>'yards','')::numeric,0)) paper_y,
  round(coalesce(nullif(p.nj_data->'paper'->>'waste','')::numeric,0)+coalesce(nullif(p.nj_data->'paper'->>'postWaste','')::numeric,0)) paper_w
from production p join ref_calendar c on c.date=p.week_start
where c.year_445={YR} order by p.week_start""")
jdump("scorecard_waste.json", [{"week": r["week"], "mo445": r["mo445"], "wk": r["wk"],
    "fab_y": num(r["fab_y"]), "fab_w": num(r["fab_w"]), "grass_y": num(r["grass_y"]),
    "grass_w": num(r["grass_w"]), "paper_y": num(r["paper_y"]), "paper_w": num(r["paper_w"])} for r in wst])

cur445 = q("select month_number mn from ref_calendar where date = current_date")
cur_mn = cur445[0]["mn"] if cur445 else 12
lastwk = q(f"select to_char(max(week_start),'YYYY-MM-DD') w from production p join ref_calendar c on c.date=p.week_start where c.year_445={YR}")
jdump("scorecard_meta.json", {"as_of": datetime.date.today().isoformat(), "grounds_cost_per_yd": GROUND_RATE,
    "waste_target_pct": 0.10, "year_445": YR, "waste_last_week": (lastwk[0]["w"] if lastwk else None),
    "cur_month_445": cur_mn})

# ============================= YEAR-END CLOSE ================================
print("year-end ...")
# Ground Cost Invoiced = ground yards x avg sisal cost/yd (per-material, via order_ledger.material),
# per the validated old-dashboard COGS formula: Digital(bny) ground yards = invoiced yards;
# Hospitality = 0; Rotary +$10/yd.
GC = ("case when ol.product_type ilike '%hospitality%' then 0 "
      "when ol.product_type ilike '%rotary%' then (case when ol.site='bny' then coalesce(ol.yards_invoiced,0) else coalesce(ol.ground_yards,0) end)*(coalesce(mc.sisal,0)+10) "
      "else (case when ol.site='bny' then coalesce(ol.yards_invoiced,0) else coalesce(ol.ground_yards,0) end)*coalesce(mc.sisal,0) end")
MC_CTE = "with mc as (select material, max(avg_sisal_cost_per_yard) sisal from ref_material_cost where avg_sisal_cost_per_yard is not null group by material)"

inv = q(f"""
{MC_CTE}
select ol.site, ol.customer_type ct,
  round(sum(coalesce(ol.yards_invoiced,0))) yds,
  round(sum(coalesce(ol.yards_invoiced,0)*coalesce(ol.colors_count,1))) color_yds,
  round(sum(coalesce(ol.ground_yards,0))) ground_yds,
  round(sum({GC})) ground_cost,
  round(sum(coalesce(ol.invoiced_revenue,0))) rev, count(*) lines
from order_ledger ol
left join mc on mc.material = ol.material
where ol.invoice_date >= '{YR}-01-01' and ol.invoice_date < '{YR+1}-01-01' {NOTEST}
group by ol.site, ol.customer_type order by ol.site, ol.customer_type""")
prod = q(f"""
select ol.site, round(sum(coalesce(ol.qty_printed,0)*coalesce(y.yield,1))) yds
from order_ledger ol left join ref_product_yield y on y.item_sku=ol.item_sku
where ol.printed_date >= '{YR}-01-01' and ol.printed_date < '{YR+1}-01-01' {NOTEST}
group by ol.site""")
htis = q(f"""
select ol.site, count(*) n, round(sum(coalesce(ol.yards_written,0))) yds, round(sum(coalesce(ol.income_written,0))) val
from order_ledger ol where ol.printed_date is not null and ol.invoice_date is null {NOTEST}
group by ol.site""")
loc = q("""
select location_name,
  case when location_name ilike 'BNY%' then 'BNY' when location_name ilike 'Paramount%' then 'Para'
       when location_name ilike 'Procurement%' then 'Proc' else 'Other' end site,
  location_type, count(*) items, round(sum(coalesce(qty,0))) qty, round(sum(coalesce(total_value,0))) value
from lift_onhand where coalesce(qty,0)>0 and location_name not ilike '%testing%'
group by location_name, location_type order by value desc nulls last""")
jdump("yearend_summary.json", {
  "invoiced":[{"site":r["site"],"ct":r["ct"],"yds":num(r["yds"]),"color_yds":num(r["color_yds"]),
    "ground_yds":num(r["ground_yds"]),"ground_cost":num(r["ground_cost"]),"rev":num(r["rev"]),"lines":r["lines"]} for r in inv],
  "produced":{r["site"]:num(r["yds"]) for r in prod},
  "hti":{r["site"]:{"n":r["n"],"yds":num(r["yds"]),"val":num(r["val"])} for r in htis},
  "onhand_by_loc":[{"location":r["location_name"],"site":r["site"],"type":r["location_type"],
    "items":r["items"],"qty":num(r["qty"]),"value":num(r["value"])} for r in loc],
})

mrows = q(f"""
{MC_CTE}
select 'inv' metric, extract(month from ol.invoice_date)::int mo, ol.site, ol.customer_type ct,
  round(sum(coalesce(ol.yards_invoiced,0))) yds,
  round(sum(coalesce(ol.yards_invoiced,0)*coalesce(ol.colors_count,1))) color_yds,
  round(sum(coalesce(ol.ground_yards,0))) ground_yds, round(sum({GC})) ground_cost,
  round(sum(coalesce(ol.invoiced_revenue,0))) rev
from order_ledger ol left join mc on mc.material = ol.material
where ol.invoice_date >= '{YR}-01-01' and ol.invoice_date < '{YR+1}-01-01' {NOTEST}
group by 2,3,4
union all
select 'prod', extract(month from ol.printed_date)::int, ol.site, null,
  round(sum(coalesce(ol.qty_printed,0)*coalesce(y.yield,1))), null, null, null, null
from order_ledger ol left join ref_product_yield y on y.item_sku=ol.item_sku
where ol.printed_date >= '{YR}-01-01' and ol.printed_date < '{YR+1}-01-01' {NOTEST}
group by 2,3""")
minv = {}; mprod = {}
def z(): return [0]*12
for r in mrows:
    mo = int(r["mo"])-1
    if r["metric"]=="inv":
        d = minv.setdefault(f"{r['site']}|{r['ct']}", {"yds":z(),"color":z(),"ground":z(),"groundcost":z(),"rev":z()})
        d["yds"][mo]=float(r["yds"] or 0); d["color"][mo]=float(r["color_yds"] or 0)
        d["ground"][mo]=float(r["ground_yds"] or 0); d["groundcost"][mo]=float(r["ground_cost"] or 0); d["rev"][mo]=float(r["rev"] or 0)
    else:
        mprod.setdefault(r["site"], z())[mo]=float(r["yds"] or 0)
jdump("yearend_monthly.json", {"inv": minv, "prod": mprod})

proc = q(f"""
select to_char(ol.invoice_date,'YYYY-MM-DD') invoice_date, ol.order_number, ol.customer_name,
  coalesce(ol.pattern,'') pattern, coalesce(ol.item_sku,'') item_sku,
  round(coalesce(ol.yards_invoiced,0)) yds, round(coalesce(ol.invoiced_revenue,0),2) revenue,
  round(coalesce(ol.ground_yards,0)) ground_yds
from order_ledger ol
where ol.site='procurement' and ol.invoice_date >= '{YR}-01-01' and ol.invoice_date < '{YR+1}-01-01' {NOTEST}
order by ol.invoice_date, ol.order_number""")
jdump("yearend_procurement.json", [{"invoice_date":r["invoice_date"],"order_number":r["order_number"],
  "customer_name":clean(r["customer_name"]),"pattern":clean(r["pattern"]),"item_sku":clean(r["item_sku"]),
  "yds":num(r["yds"]),"revenue":num(r["revenue"]),"ground_yds":num(r["ground_yds"])} for r in proc])

onh = q("""
select location_name, location_type, item_number, coalesce(material_category,'') mcat,
  coalesce(material_sub_category,'') msub, coalesce(storage_type,'') stype,
  round(coalesce(qty,0)) qty, round(coalesce(unit_cost,0),4) unit_cost,
  round(coalesce(total_value,0),2) value, coalesce(vendor_name,'') vendor, coalesce(status,'') status
from lift_onhand where coalesce(qty,0)>0 and location_name not ilike '%testing%'
order by location_name, total_value desc nulls last""")
jdump("yearend_onhand.json", [{"location_name":r["location_name"],"item_number":clean(r["item_number"]),
  "mcat":clean(r["mcat"]),"msub":clean(r["msub"]),"stype":clean(r["stype"]),"qty":num(r["qty"]),
  "unit_cost":num(r["unit_cost"]),"value":num(r["value"]),"vendor":clean(r["vendor"]),
  "status":clean(r["status"])} for r in onh])

jdump("yearend_hti.json", hti_rows)
jdump("yearend_meta.json", {"as_of": datetime.date.today().isoformat(), "year": YR, "ground_cost_per_yd": GROUND_RATE,
    "ground_rate_note": "blended all-grounds avg"})

conn.close()
print("DONE extras.")
