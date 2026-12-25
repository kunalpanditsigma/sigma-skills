"""{{CUSTOMER}} demo. Run: python3 build.py [--lint | --dry | --quick | --refreeze | --force]"""
import os, sys
sys.path.insert(0, r"{{SCRIPTS}}")
from demokit import Kit, Brand, F, say
import data as D

HERE = os.path.dirname(os.path.abspath(__file__))
k = Kit("{{CUSTOMER}} — Command Center", Brand(primary="#1F4E79", accent="#C9803E", logo=None), HERE, app="Command Center", tagline="Orders · margin · approvals", roll="month")
k.about = ["Synthetic sample data for a Sigma demo"]

# ---- data (frozen on first run, so pages load fast)
k.source("ord", "Orders", D.ORDERS, D.ORDERS_COLS, tab="Orders", note="One row per month, region and product line.")
k.source("req", "Requests", D.REQUESTS, D.REQUESTS_COLS, tab="Write-back", note="Discount requests waiting for a decision.")

# ---- page 1: the story
p = k.page("p1", "Overview", "Margin is slipping in one place", "Revenue is growing, but Specialty margin in the West has dropped for five months.")
k.pick("f-reg", "Region", "Region", "ord", "Region"); k.pick("f-lin", "Line", "Product line", "ord", "Product Line")
p.filters(("f-reg", 6), ("f-lin", 6))
cur, prv = "[Period] = \"This year\"", "[Period] = \"Last year\""
k.kpi("k1", "ord", "Revenue, last 12 months", f"SumIf([Revenue], {cur})", F.USDK, f"SumIf([Revenue], {prv})", "prior year")
k.kpi("k2", "ord", "Gross margin", f"SumIf([Margin], {cur}) / SumIf([Revenue], {cur})", F.PCT1, f"SumIf([Margin], {prv}) / SumIf([Revenue], {prv})", "prior year")
k.kpi("k3", "ord", "Orders", f"SumIf([Orders], {cur})", F.INT, f"SumIf([Orders], {prv})", "prior year")
p.kpis("k1", "k2", "k3")
west = k.agg("ord", 'SumIf([Margin], [Region] = "West" and [Product Line] = "Specialty" and [Months Ago] = 0) / SumIf([Revenue], [Region] = "West" and [Product Line] = "Specialty" and [Months Ago] = 0)')
p.callout("n1", "What to look at", '"Specialty in the West earned a " & ' + say(west, F.PCT) + ' & " margin last month. Every other region held at 42%."')
k.combo("c1", "ord", "Revenue and margin by month", ("Month", "[Month]", F.MONTH), [("Revenue", "Sum([Revenue])", F.USDK, "bar"), ("Gross margin $", "Sum([Margin])", F.USDK, "line")])
k.line("c2", "ord", "Specialty gross margin by region", ("Month", "[Month]", F.MONTH), [("Gross margin", "Sum([Margin]) / Sum([Revenue])", F.PCT)], by=("Region", "[Region]"), only={"Product Line": ["Specialty"], "Period": ["This year"]})
p.row(15, ("c1", 14), ("c2", 10))

# ---- page 2: the write-back
st, log = k.approvals("disc", "req", "Request ID", "Discount Requests", ["Customer", "Product Line", "Discount", "Deal Value"], item="request")
q = k.page("p2", "Approvals", "Discounts waiting for a decision", "Click a request to review it. The decision is saved to the warehouse with your name.")
k.kpi("a1", st, "Waiting", 'CountIf([Status] = "Pending")'); k.kpi("a2", st, "Value waiting", 'SumIf([Deal Value], [Status] = "Pending")', F.USDK); k.kpi("a3", st, "Decided", 'CountIf([Status] != "Pending")')
q.kpis("a1", "a2", "a3")
k.table("t1", st, "Requests", ["Request ID", "Customer", "Product Line", "Discount", "Deal Value", "Status", "Decision Note"], sort="Deal Value",
        chips={"Status": {"Pending": "warn", "Approved": "good", "Sent back": "bad"}}, on_select=k.review("disc"))
q.row(14, "t1").row(9, log)

k.agent("Ask Analytics", "You help commercial leaders understand revenue and margin.", ["ord", "req"], ["Which product line lost the most margin?", "What is waiting for approval?"])

if __name__ == "__main__": k.main()
