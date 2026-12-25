"""Synthetic data as Snowflake SQL. Runs once, is frozen to frozen/, and is only re-run when the SQL here changes.
Keep it to the grain the pages need (hundreds to a few thousand rows). Plant the story on purpose and say where it is."""

# Story: margin on Specialty in the West falls over the last 5 months.
ORDERS = """
WITH m AS (SELECT DATEADD('month', -SEQ4(), DATE_TRUNC('month', DATEADD('month', -1, CURRENT_DATE))) AS MONTH, SEQ4() AS AGO FROM TABLE(GENERATOR(ROWCOUNT => 24))),
r AS (SELECT * FROM VALUES ('West', 1.2), ('Central', 0.9), ('East', 1.1), ('South', 0.8) t(REGION, RW)),
l AS (SELECT * FROM VALUES ('Core', 420000, 0.34), ('Specialty', 260000, 0.42), ('Services', 150000, 0.55) t(LINE, BASE, MGN))
SELECT MONTH, REGION, LINE, IFF(AGO < 12, 'This year', 'Last year') AS PERIOD,
  ROUND(BASE * RW * (1.12 - AGO * 0.008) * (1 + 0.08 * SIN(MONTH(MONTH))) * (0.96 + ABS(HASH(MONTH, REGION, LINE)) % 80 / 1000)) AS REVENUE,
  ROUND(REVENUE * (MGN - IFF(LINE = 'Specialty' AND REGION = 'West' AND AGO < 5, 0.035 * (5 - AGO), 0))) AS MARGIN,
  ROUND(REVENUE / 1850) AS ORDERS, AGO AS MONTHS_AGO
FROM m CROSS JOIN r CROSS JOIN l"""
ORDERS_COLS = [("MONTH", "Month", {"kind": "datetime", "formatString": "%b %y"}), ("REGION", "Region"), ("LINE", "Product Line"), ("PERIOD", "Period"),
               ("REVENUE", "Revenue", {"kind": "number", "formatString": "$,.0f"}), ("MARGIN", "Margin", {"kind": "number", "formatString": "$,.0f"}), ("ORDERS", "Orders", {"kind": "number", "formatString": ",d"}), ("MONTHS_AGO", "Months Ago")]

REQUESTS = """
SELECT * FROM VALUES ('REQ-1041', 'Northfield Supply', 'Specialty', 0.18, 412000), ('REQ-1042', 'Harbor & Pine', 'Specialty', 0.22, 365000), ('REQ-1043', 'Lakeshore Group', 'Core', 0.09, 240000),
  ('REQ-1044', 'Summit Partners', 'Services', 0.12, 118000), ('REQ-1045', 'Ridgeway Trading', 'Specialty', 0.25, 529000), ('REQ-1046', 'Bluebird Retail', 'Core', 0.07, 96000)
  t(REQUEST_ID, CUSTOMER, LINE, DISCOUNT, DEAL_VALUE)"""
REQUESTS_COLS = [("REQUEST_ID", "Request ID"), ("CUSTOMER", "Customer"), ("LINE", "Product Line"), ("DISCOUNT", "Discount", {"kind": "number", "formatString": ".0%"}), ("DEAL_VALUE", "Deal Value", {"kind": "number", "formatString": "$,.0f"})]
