#!/usr/bin/env python3
"""
fetch_data.py  --  Paramount reporting ETL

Pulls every input the five workbook builders need directly from the live
Supabase database (psycopg2) and writes them into DATA_DIR as JSON + CSV.

Runs in GitHub Actions (which CAN reach Supabase directly). Needs one secret:
    SUPABASE_DB_URL   e.g. postgresql://postgres.<ref>:<pwd>@aws-0-...pooler.supabase.com:6543/postgres

Output dir:  DATA_DIR env  (default ".")
All logic mirrors the proven Supabase views (v_cogs_monthly_actuals,
v_order_cogs, v_cogs_by_site, v_cogs_by_order_size, v_margin_by_color,
v_sales_wpi_weekly, v_sales_customer_monthly, v_sales_by_year_month,
v_production_by_plant, v_production_by_color).
"""
import os, sys, json, csv, datetime, urllib.parse, decimal
import psycopg2
from psycopg2.extras import RealDictCursor

def _json_default(o):
    """Make any stray psycopg2 Decimal (and date/datetime) JSON-serializable."""
    if isinstance(o, decimal.Decimal):
        f = float(o)
        return int(f) if f == int(f) else round(f, 2)
    if isinstance(o, (datetime.date, datetime.datetime)):
        return o.isoformat()
    raise TypeError(f"not serializable: {type(o).__name__}")

DATA_DIR = os.environ.get("DATA_DIR", ".")
DB_URL   = os.environ.get("SUPABASE_DB_URL")
DB_PW    = os.environ.get("SUPABASE_DB_PASSWORD")
YEAR     = int(os.environ.get("REPORT_YEAR", "2026"))

if not DB_URL:
    sys.exit("FATAL: SUPABASE_DB_URL not set")

# If the password is supplied as its own secret, substitute it into the URL's
# placeholder, percent-encoded, so special characters never break URI parsing.
# (If you instead embed the real password directly in SUPABASE_DB_URL, leave
#  SUPABASE_DB_PASSWORD unset and this is skipped.)
if DB_PW:
    enc = urllib.parse.quote(DB_PW, safe="")
    for ph in ("[YOUR-DATABASE-PASSWORD]", "[YOUR-PASSWORD]",
               "%5BYOUR-DATABASE-PASSWORD%5D", "%5BYOUR-PASSWORD%5D"):
        DB_URL = DB_URL.replace(ph, enc)

os.makedirs(DATA_DIR, exist_ok=True)

conn = psycopg2.connect(DB_URL)
conn.set_session(readonly=True, autocommit=True)

def q(sql, args=None):
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        # Pass params only when there are some; with no args, execute(sql) alone
        # means psycopg2 does NOT treat literal % (e.g. in LIKE patterns) as a
        # parameter marker.
        if args:
            cur.execute(sql, args)
        else:
            cur.execute(sql)
        return [dict(r) for r in cur.fetchall()]

def num(v):
    """None -> None; Decimal -> float/int."""
    if v is None:
        return None
    f = float(v)
    return int(f) if f == int(f) else round(f, 2)

def jdump(name, obj):
    p = os.path.join(DATA_DIR, name)
    s = json.dumps(obj, default=_json_default)
    with open(p, "w") as f:
        f.write(s)
    print(f"  wrote {name}  ({len(s)} bytes)")

def csvdump(name, header, rows):
    p = os.path.join(DATA_DIR, name)
    with open(p, "w", newline="") as f:
        w = csv.writer(f, delimiter="|", quoting=csv.QUOTE_NONE, escapechar="\\")
        w.writerow(header)
        for r in rows:
            w.writerow(r)
    print(f"  wrote {name}  ({len(rows)} rows)")

def clean(s):
    """Strip delimiter / newlines from a free-text field for QUOTE_NONE csv."""
    if s is None:
        return ""
    return (str(s).replace("|", " ").replace("\r", " ").replace("\n", " ")
            .replace("\\", "/").replace('"', ""))

# ----------------------------------------------------------------------------
# META: the complete-month window (drives the "Complete Quarter (...)" labels)
# ----------------------------------------------------------------------------
print("meta ...")
cm_rows = q("select month from v_cogs_monthly_actuals where complete order by month")
complete_months = [r["month"] for r in cm_rows]           # list[date]
cm_iso = [m.strftime("%Y-%m") for m in complete_months]
if complete_months:
    lo, hi = complete_months[0], complete_months[-1]
    if lo == hi:
        label = lo.strftime("%b %Y")
    elif lo.year == hi.year:
        label = f"{lo.strftime('%b')}–{hi.strftime('%b %Y')}"
    else:
        label = f"{lo.strftime('%b %Y')}–{hi.strftime('%b %Y')}"
else:
    label = "n/a"
meta = {
    "generated_at": datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z",
    "report_year": YEAR,
    "complete_months": cm_iso,
    "complete_label": label,
    "onhand_as_of": None,
}
oh = q("select max(as_of) as as_of from lift_onhand")
if oh and oh[0]["as_of"]:
    meta["onhand_as_of"] = oh[0]["as_of"].strftime("%Y-%m-%d %H:%M")
jdump("meta.json", meta)

cm_list = "(" + ",".join("'%s'" % m.isoformat() for m in complete_months) + ")" if complete_months else "('1900-01-01')"

# ----------------------------------------------------------------------------
# cogs_data.json
# ----------------------------------------------------------------------------
print("cogs_data ...")
company = []
for r in q(f"""
    select extract(month from month)::int mo, net_revenue rev, material_consumed mat,
           ink, freight frt, labor lab, occupancy occ, total_cogs cogs,
           gross_margin gm, complete
    from v_cogs_monthly_actuals
    where month >= '{YEAR}-01-01' and month < '{YEAR+1}-01-01'
    order by month"""):
    rev = num(r["rev"]) or 0
    gm  = num(r["gm"])
    company.append({
        "mo": r["mo"], "rev": num(r["rev"]), "mat": num(r["mat"]), "ink": num(r["ink"]),
        "frt": num(r["frt"]), "lab": num(r["lab"]), "occ": num(r["occ"]),
        "cogs": num(r["cogs"]), "gm": gm,
        "gmp": round(100.0*gm/rev, 1) if (gm is not None and rev) else None,
        "complete": r["complete"],
    })

bysite = []
for r in q(f"""
    select extract(month from month)::int mo, site,
           sum(revenue) rev, sum(yards) yds, sum(material) mat, sum(ink) ink,
           sum(freight) frt, sum(labor) lab, sum(occupancy) occ, sum(total_cogs) cogs,
           sum(margin) gm, bool_and(complete) complete
    from v_cogs_by_site
    where month >= '{YEAR}-01-01' and month < '{YEAR+1}-01-01' and site in ('bny','passaic')
    group by extract(month from month), site
    order by 1, site"""):
    rev = num(r["rev"]) or 0
    gm  = num(r["gm"])
    bysite.append({
        "mo": r["mo"], "site": r["site"], "rev": num(r["rev"]), "yds": num(r["yds"]),
        "mat": num(r["mat"]), "ink": num(r["ink"]), "frt": num(r["frt"]),
        "lab": num(r["lab"]), "occ": num(r["occ"]), "cogs": num(r["cogs"]), "gm": gm,
        "gmp": round(100.0*gm/rev, 1) if (gm is not None and rev) else None,
        "complete": r["complete"],
    })

by_customer = []
for r in q(f"""
    select customer_type ct, customer_name cn, count(distinct order_number) o,
           sum(revenue) rev, sum(total_cogs) cogs, sum(revenue)-sum(total_cogs) gm
    from v_order_cogs
    where complete and not is_procure and month in {cm_list}
    group by customer_type, customer_name
    order by sum(revenue) desc"""):
    rev = num(r["rev"]) or 0; gm = num(r["gm"])
    by_customer.append({"ct": r["ct"], "cn": r["cn"], "o": r["o"], "rev": num(r["rev"]),
        "cogs": num(r["cogs"]), "gm": gm,
        "gmp": round(100.0*gm/rev, 1) if (gm is not None and rev) else None})

by_type = []
for r in q(f"""
    select customer_type ct, count(distinct order_number) o,
           sum(revenue) rev, sum(total_cogs) cogs, sum(revenue)-sum(total_cogs) gm
    from v_order_cogs
    where complete and not is_procure and month in {cm_list}
    group by customer_type order by sum(revenue) desc"""):
    rev = num(r["rev"]) or 0; gm = num(r["gm"])
    by_type.append({"ct": r["ct"], "o": r["o"], "rev": num(r["rev"]), "cogs": num(r["cogs"]),
        "gm": gm, "gmp": round(100.0*gm/rev, 1) if (gm is not None and rev) else None})

by_color = []
for r in q(f"""
    select site, colors_count cc, sum(orders) o, sum(revenue) rev, sum(total_cogs) cogs
    from v_margin_by_color
    where complete and site='passaic' and month in {cm_list}
    group by site, colors_count order by colors_count"""):
    rev = num(r["rev"]) or 0; cogs = num(r["cogs"]) or 0
    by_color.append({"site": r["site"], "cc": r["cc"], "o": r["o"], "rev": num(r["rev"]),
        "cogs": num(r["cogs"]),
        "gmp": round(100.0*(rev-cogs)/rev, 1) if rev else None})

by_size = []
for r in q(f"""
    select size_bucket sb, bucket_order bo, sum(orders) o, sum(revenue) rev,
           sum(total_cogs) cogs, sum(yards) yds
    from v_cogs_by_order_size
    where complete and month in {cm_list}
    group by size_bucket, bucket_order order by bucket_order"""):
    rev = num(r["rev"]) or 0; cogs = num(r["cogs"]) or 0; yds = num(r["yds"]) or 0
    by_size.append({"sb": r["sb"], "bo": r["bo"], "o": r["o"], "rev": num(r["rev"]),
        "cogs": num(r["cogs"]),
        "gmp": round(100.0*(rev-cogs)/rev, 1) if rev else None,
        "cpy": round(cogs/yds, 2) if yds else None})

jdump("cogs_data.json", {"company": company, "bysite": bysite, "by_customer": by_customer,
    "by_type": by_type, "by_color": by_color, "by_size": by_size})

# ----------------------------------------------------------------------------
# SALES
# ----------------------------------------------------------------------------
print("sales ...")
wpi = []
for r in q(f"""
    select week_number wk, month_label_445 m, month_number mn, quarter_label_445 q,
           to_char(week_start,'MM/DD') s,
           written_income wi, produced_yards py, invoiced_revenue ir, invoiced_yards iy
    from v_sales_wpi_weekly where year_445 = {YEAR} order by week_number"""):
    wpi.append({"wk": r["wk"], "m": r["m"], "mn": r["mn"], "q": r["q"], "s": r["s"],
        "wi": num(r["wi"]), "py": num(r["py"]), "ir": num(r["ir"]), "iy": num(r["iy"])})
jdump("wpi_weekly.json", wpi)

cust = {}
for r in q(f"""
    select customer_type ct, customer_name cn, extract(month from month)::int mo, sum(revenue) rev
    from v_sales_customer_monthly
    where month >= '{YEAR}-01-01' and month < '{YEAR+1}-01-01'
    group by 1,2,3"""):
    key = (r["ct"], r["cn"])
    rec = cust.setdefault(key, {"t": r["ct"], "n": r["cn"], "v": [0]*12, "tot": 0})
    val = num(r["rev"]) or 0
    rec["v"][r["mo"]-1] = val
    rec["tot"] += val
sales_cust = sorted(cust.values(), key=lambda x: -x["tot"])
jdump("sales_cust.json", sales_cust)

best = []
for r in q(f"""
    select pattern p, sum(coalesce(invoiced_revenue,0)) rev,
           sum(coalesce(yards_invoiced,0)) yd, count(distinct order_number) o
    from order_ledger
    where invoice_date >= '{YEAR}-01-01' and invoice_date < '{YEAR+1}-01-01' and pattern is not null
      and coalesce(customer_name,'') not ilike '%test company%'
    group by pattern order by sum(coalesce(invoiced_revenue,0)) desc limit 40"""):
    best.append({"p": r["p"], "rev": num(r["rev"]), "yd": num(r["yd"]), "o": r["o"]})
jdump("sales_best.json", best)

yoy = []
for r in q(f"""
    select yr, mo_num mo, mo_label ml, invoiced_yards yd, invoiced_revenue rev
    from v_sales_by_year_month
    where yr in ({YEAR-2},{YEAR-1},{YEAR}) order by mo_num, yr"""):
    yoy.append({"yr": r["yr"], "mo": r["mo"], "ml": r["ml"], "yd": num(r["yd"]), "rev": num(r["rev"])})
jdump("sales_yoy.json", yoy)

# ----------------------------------------------------------------------------
# PRODUCTION
# ----------------------------------------------------------------------------
print("production ...")
pweekly = []
for r in q(f"""
    select rc.week_number wk, rc.month_label_445 ml, rc.month_number mn, rc.quarter_label_445 ql,
           to_char(min(rc.date),'MM/DD') s,
           count(distinct ol.order_number) o,
           round(sum(coalesce(ol.qty_printed,0)*coalesce(y.yield,1))) yd
    from order_ledger ol
    join ref_calendar rc on rc.date = ol.printed_date
    left join ref_product_yield y on y.item_sku = ol.item_sku
    where rc.year_445 = {YEAR} and ol.printed_date is not null
      and coalesce(ol.customer_name,'') not ilike '%test company%'
    group by rc.week_number, rc.month_label_445, rc.month_number, rc.quarter_label_445
    order by rc.week_number"""):
    pweekly.append({"wk": r["wk"], "ml": r["ml"], "mn": r["mn"], "ql": r["ql"], "s": r["s"],
        "o": r["o"], "yd": num(r["yd"])})

byplant = []
for r in q(f"""
    select extract(month from month)::int mn, site, produced_yards yd, produced_orders o
    from v_production_by_plant
    where month >= '{YEAR}-01-01' and month < '{YEAR+1}-01-01'
    order by 1, site"""):
    byplant.append({"mn": r["mn"], "site": r["site"], "yd": num(r["yd"]), "o": r["o"]})

ground = []
for r in q(f"""
    select extract(month from printed_date)::int mn, round(sum(coalesce(ground_yards,0))) gy
    from order_ledger
    where site='passaic' and printed_date >= '{YEAR}-01-01' and printed_date < '{YEAR+1}-01-01'
      and coalesce(customer_name,'') not ilike '%test company%'
    group by 1 order by 1"""):
    ground.append({"mn": r["mn"], "gy": num(r["gy"])})

pcolor = {}
for r in q(f"""
    select colors_count cc, extract(month from month)::int mn, produced_yards yd
    from v_production_by_color
    where site='passaic' and month >= '{YEAR}-01-01' and month < '{YEAR+1}-01-01'
      and colors_count is not null"""):
    rec = pcolor.setdefault(r["cc"], {"cc": r["cc"], "v": [0]*12, "tot": 0})
    val = num(r["yd"]) or 0
    rec["v"][r["mn"]-1] = val
    rec["tot"] += val
color = sorted(pcolor.values(), key=lambda x: (x["cc"] if x["cc"] is not None else 999))
jdump("prod_data.json", {"weekly": pweekly, "byplant": byplant, "ground": ground, "color": color})

# ----------------------------------------------------------------------------
# FLAT CSVs
# ----------------------------------------------------------------------------
print("flats ...")
rows = q(f"""
    select to_char(invoice_date,'YYYY-MM-DD') invoice_date, to_char(month,'YYYY-MM') as ym,
           site, customer_type, customer_name, product_type, pattern, colors_count,
           gross_yards, revenue, material, ink, freight, labor, occupancy, total_cogs,
           round(revenue-total_cogs) margin, complete
    from v_order_cogs
    where not is_procure and invoice_date >= '{YEAR}-01-01' and invoice_date < '{YEAR+1}-01-01'
    order by invoice_date""")
csvdump("cogs_flat.csv",
    ["invoice_date","month","site","customer_type","customer","product_type","pattern",
     "colors","yards","revenue","material","ink","freight","labor","occupancy","total_cogs",
     "margin","complete"],
    [[r["invoice_date"], r["ym"], clean(r["site"]), clean(r["customer_type"]),
      clean(r["customer_name"]), clean(r["product_type"]), clean(r["pattern"]),
      r["colors_count"], num(r["gross_yards"]), num(r["revenue"]), num(r["material"]),
      num(r["ink"]), num(r["freight"]), num(r["labor"]), num(r["occupancy"]),
      num(r["total_cogs"]), num(r["margin"]), ("Y" if r["complete"] else "N")] for r in rows])

rows = q(f"""
    select to_char(ol.invoice_date,'YYYY-MM-DD') d, rc.month_label_445 m445, rc.week_number wk,
           ol.site, ol.customer_type, ol.customer_name, ol.product_type, ol.pattern, ol.color,
           coalesce(ol.yards_invoiced,0) yds, coalesce(ol.invoiced_revenue,0) rev
    from order_ledger ol
    left join ref_calendar rc on rc.date = ol.invoice_date
    where ol.invoice_date >= '{YEAR}-01-01' and ol.invoice_date < '{YEAR+1}-01-01'
      and coalesce(ol.customer_name,'') not ilike '%test company%'
    order by ol.invoice_date""")
csvdump("sales_flat.csv",
    ["invoice_date","month_445","week_445","site","customer_type","customer_name",
     "product_type","pattern","color","yards","revenue"],
    [[r["d"], clean(r["m445"]), r["wk"], clean(r["site"]), clean(r["customer_type"]),
      clean(r["customer_name"]), clean(r["product_type"]), clean(r["pattern"]),
      clean(r["color"]), num(r["yds"]), num(r["rev"])] for r in rows])

rows = q(f"""
    select to_char(ol.printed_date,'YYYY-MM-DD') d, rc.month_label_445 m445, rc.week_number wk,
           ol.site, ol.customer_type, ol.product_type, ol.pattern, ol.colors_count,
           round(coalesce(ol.qty_printed,0)*coalesce(y.yield,1)) pyd,
           coalesce(ol.ground_yards,0) gyd
    from order_ledger ol
    left join ref_calendar rc on rc.date = ol.printed_date
    left join ref_product_yield y on y.item_sku = ol.item_sku
    where ol.printed_date >= '{YEAR}-01-01' and ol.printed_date < '{YEAR+1}-01-01'
      and coalesce(ol.customer_name,'') not ilike '%test company%'
    order by ol.printed_date""")
csvdump("prod_flat.csv",
    ["printed_date","month_445","week_445","site","customer_type","product_type","pattern",
     "colors","qty_printed","produced_yards","ground_yards"],
    [[r["d"], clean(r["m445"]), r["wk"], clean(r["site"]), clean(r["customer_type"]),
      clean(r["product_type"]), clean(r["pattern"]), r["colors_count"],
      num(r["pyd"]), num(r["pyd"]), num(r["gyd"])] for r in rows])

rows = q("""
    select item_number, material_category, material_sub_category, storage_type,
           width, bolt_size, qty, unit_cost, total_value, location_name, vendor_name
    from lift_onhand where coalesce(qty,0) > 0 order by total_value desc nulls last""")
csvdump("inv_onhand_flat.csv",
    ["item_number","material_category","material_sub_category","storage_type","width",
     "bolt_size","qty","unit_cost","total_value","location_name","vendor_name"],
    [[clean(r["item_number"]), clean(r["material_category"]), clean(r["material_sub_category"]),
      clean(r["storage_type"]), num(r["width"]), num(r["bolt_size"]), num(r["qty"]),
      num(r["unit_cost"]), num(r["total_value"]), clean(r["location_name"]),
      clean(r["vendor_name"])] for r in rows])

rows = q("""
    select po_number, line_number, vendor_name, material, storage_type, uom,
           ordered_qty, received_qty, open_qty, unit_cost,
           to_char(due_date,'YYYY-MM-DD') due_date, status,
           case when description ilike '%in transit%' then 'Y' else 'N' end in_transit,
           description
    from po_lines where coalesce(open_qty,0) > 0 order by vendor_name, po_number""")
csvdump("po_flat.csv",
    ["po_number","line_number","vendor_name","material","storage_type","uom","ordered_qty",
     "received_qty","open_qty","unit_cost","due_date","status","in_transit","description"],
    [[clean(r["po_number"]), r["line_number"], clean(r["vendor_name"]), clean(r["material"]),
      clean(r["storage_type"]), clean(r["uom"]), num(r["ordered_qty"]), num(r["received_qty"]),
      num(r["open_qty"]), num(r["unit_cost"]), r["due_date"] or "", clean(r["status"]),
      r["in_transit"], clean(r["description"])] for r in rows])

rows = q(f"""
    select to_char(week_start,'YYYY-MM-DD') ws, bny_headcount, bny_total_hrs, bny_reg_hrs,
           bny_ot_hrs, bny_pto_hrs, bny_hol_hrs, bny_total_pay, bny_bonus_total,
           nj_headcount, nj_total_hrs, nj_reg_hrs, nj_ot_hrs, nj_pto_hrs, nj_hol_hrs, nj_total_pay, nj_bonus_total,
           new_hires_bny, new_hires_nj, exits_bny, exits_nj
    from people_weekly
    where week_start >= '{YEAR}-01-01' and week_start < '{YEAR+1}-01-01' order by week_start""")
csvdump("payroll_flat.csv",
    ["week_start","bny_headcount","bny_total_hrs","bny_reg_hrs","bny_ot_hrs","bny_pto_hrs",
     "bny_hol_hrs","bny_total_pay","bny_bonus_total","nj_headcount","nj_total_hrs","nj_reg_hrs",
     "nj_ot_hrs","nj_pto_hrs","nj_hol_hrs","nj_total_pay","nj_bonus_total","new_hires_bny",
     "new_hires_nj","exits_bny","exits_nj"],
    [[r["ws"], num(r["bny_headcount"]), num(r["bny_total_hrs"]), num(r["bny_reg_hrs"]),
      num(r["bny_ot_hrs"]), num(r["bny_pto_hrs"]), num(r["bny_hol_hrs"]), num(r["bny_total_pay"]),
      num(r["bny_bonus_total"]),
      num(r["nj_headcount"]), num(r["nj_total_hrs"]), num(r["nj_reg_hrs"]), num(r["nj_ot_hrs"]),
      num(r["nj_pto_hrs"]), num(r["nj_hol_hrs"]), num(r["nj_total_pay"]), num(r["nj_bonus_total"]),
      num(r["new_hires_bny"]), num(r["new_hires_nj"]), num(r["exits_bny"]), num(r["exits_nj"])] for r in rows])

conn.close()
print("DONE.")
